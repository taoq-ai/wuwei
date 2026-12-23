"""Set up workspace permissions and report the strength of each door."""

import contextlib, hashlib, json, os, re, shlex, shutil, stat, sys, tomllib
from pathlib import Path, PureWindowsPath

from wuwei import gh, guards, ws

ALLOW = ['Bash(git:*)', 'Bash(gh:*)', 'Read', 'Edit', 'Write', 'Glob', 'Grep']
DENY = ['Bash(git push --force:*)', 'Bash(git push -f:*)', 'Bash(git push --mirror:*)', 'Bash(gh pr merge --admin:*)', 'Bash(gh repo delete:*)',
        'Edit(.wuwei/ledger.jsonl)', 'Write(.wuwei/ledger.jsonl)', 'Edit(.wuwei/ledger/**)', 'Write(.wuwei/ledger/**)']
ASK = [f'Bash({tool} {verb}:*)' for tool, verbs in (('terraform', ('apply', 'destroy')), ('tofu', ('apply', 'destroy')),
                                                     ('pulumi', ('up', 'destroy')), ('kubectl', ('apply', 'delete')),
                                                     ('helm', ('install', 'upgrade', 'uninstall'))) for verb in verbs]

def merge_settings(directory, cloud=False):
    """Add WUWEI's rules, and in the cloud its hooks, to .claude/settings.json without touching anything else in it."""
    path = Path(directory) / '.claude' / 'settings.json'
    prior = path.read_bytes() if path.is_file() else None
    data = json.loads(prior.decode('utf-8')) if prior is not None else {}
    permissions = data.setdefault('permissions', {})
    for key, rules in (('allow', ALLOW), ('deny', DENY), ('ask', ASK)):
        current = permissions.setdefault(key, [])
        current.extend(rule for rule in rules if rule not in current)
    for event in EVENTS if cloud else ():
        command = f'"$CLAUDE_PROJECT_DIR"/.claude/wuwei/bin/wuwei hook {event}'
        entries = data.setdefault('hooks', {}).setdefault(event, [])
        if not any(h.get('command') == command for entry in entries for h in entry.get('hooks', [])):
            entries.append({'hooks': [{'type': 'command', 'command': command}]})
    content = json.dumps(data, indent=2) + '\n'
    if prior != content.encode():
        ws.atomic_write(path, content)
    return path

EVENTS = ('SessionStart', 'PreToolUse', 'PostToolUse', 'SubagentStop', 'Stop')
GUARDED = '; WUWEI keeps guarding: no verified no-bypass PR rule'
IGNORE = '# The state travels on the wuwei/state branch (wuwei sync), never in a working branch.\n*\n'

def vendor(directory):
    """Install the plugin, skills and agents under .claude for cloud sessions."""
    claude = Path(directory) / '.claude'
    shutil.rmtree(claude / 'wuwei', ignore_errors=True)
    for name in ('bin', 'cli', 'charters', '.claude-plugin'):
        shutil.copytree(ws.PLUGIN / name, claude / 'wuwei' / name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shutil.copytree(ws.PLUGIN / 'hooks', claude / 'wuwei/hooks', ignore=shutil.ignore_patterns('*.js'))
    (claude / 'wuwei' / 'agents').mkdir()
    shutil.copy2(ws.PLUGIN / 'agents' / 'allowlist.json', claude / 'wuwei' / 'agents')
    ws.atomic_write(claude / 'wuwei' / '.gitignore', '__pycache__/\n')
    if (old := claude / 'skills' / 'wuwei' / 'SKILL.md').is_file() and 'name: wuwei\n' in old.read_text(encoding='utf-8'):
        shutil.rmtree(old.parent)  # 2.0 renamed WUWEI's reference skill to wuwei-rules; a repository's own skills stay
    shutil.copytree(ws.PLUGIN / 'skills', claude / 'skills', dirs_exist_ok=True)
    (claude / 'agents').mkdir(exist_ok=True)
    for agent in (ws.PLUGIN / 'agents').glob('*.md'):
        shutil.copy2(agent, claude / 'agents' / agent.name)
    return claude

def _codex_settings(root, doctor=False):
    def read(folder):
        with contextlib.suppress(FileNotFoundError):
            with open(folder / 'config.toml', 'rb', buffering=0,
                      opener=lambda p, f: os.open(p, f | getattr(os, 'O_NONBLOCK', 0))) as file:
                if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                    raise ValueError
                data = file.read((1 << 20) + 1)
                if len(data) > 1 << 20:
                    raise ValueError
                return tomllib.loads(data.decode())
        return {}

    def quote(path):
        return json.dumps(str(path), ensure_ascii=False).replace('\x7f', r'\u007f')

    try:
        home = Path(os.getenv('CODEX_HOME') or Path.home() / '.codex')
        if doctor and not (home.exists() or os.getenv('CODEX_THREAD_ID') or shutil.which('codex')):
            return
        user = read(home)
        projects = user.get('projects', {})
        windows = isinstance(root, PureWindowsPath)
        fold = str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')
        key = str(root).translate(fold) if windows else str(root)
        if windows and key not in projects:
            key = min((k for k in projects if k.translate(fold) == key), default=key)
        trust = projects.get(key, {}).get('trust_level')
        if trust not in (None, 'trusted', 'untrusted') or 'profile' in user:
            raise ValueError
        local = Path(root) / '.codex'
        overlay = read(local) if trust == 'trusted' else {}
        mode = overlay.get('sandbox_mode', user.get('sandbox_mode', 'workspace-write' if trust else 'read-only'))
        overrides = overlay.get('sandbox_workspace_write', {})
        sandbox = user.get('sandbox_workspace_write', {}) | overrides
        roots, network = sandbox.get('writable_roots', []), sandbox.get('network_access', False)
        if not isinstance(network, bool) or not isinstance(roots, list) or not all(isinstance(p, str) for p in roots):
            raise ValueError
        folder = type(root)(local if 'writable_roots' in overrides else home)
        writable = any(type(root)(os.path.normpath(folder / p)) == root / '.git' for p in roots)
        selector = overlay if 'sandbox_mode' in overlay or 'default_permissions' in overlay else user
        win = (user.get('windows', {}) | overlay.get('windows', {})).get('sandbox')
        if (mode not in ('workspace-write', 'read-only', 'danger-full-access') or win not in (None, 'elevated', 'unelevated', 'mxc')
                or not isinstance(selector.get('default_permissions', ''), str)):
            raise ValueError
        features = user.get('features', {}) | overlay.get('features', {})
        legacy = ('experimental_windows_sandbox', 'elevated_windows_sandbox', 'enable_experimental_windows_sandbox')
        states = {}
        for k, v in user.get('hooks', {}).get('state', {}).items():
            states.setdefault(k.strip(), {}).update(v.items())
        hooks = json.loads((ws.PLUGIN / 'hooks/hooks.json').read_bytes())['hooks']
        # Codex hashes the normalized platform command before expanding CLAUDE_PLUGIN_ROOT.
        hashes, approved = set(), True
        for name in EVENTS:
            event = re.sub(r'(?<!^)[A-Z]', r'_\g<0>', name).lower()
            state = states.get(f'wuwei@wuwei:hooks/hooks.json:{event}:0:0', {})
            if not all(isinstance(state.get(k, t()), t) for k, t in (('enabled', bool), ('trusted_hash', str), ('trusted_content_hash', str))):
                raise ValueError
            command = hooks[name][0]['hooks'][0]['commandWindows' if windows else 'command']
            handler = {'type': 'command', 'command': command, 'timeout': 600, 'async': False}
            data = json.dumps({'event_name': event, 'hooks': [handler]}, sort_keys=True, separators=(',', ':'))
            expected = 'sha256:' + hashlib.sha256(data.encode()).hexdigest()
            approved &= state.get('enabled', True) and state.get('trusted_hash') == expected
            hashes.add(state.get('trusted_content_hash', ''))
        if not approved or len(hashes) != 1 or not re.fullmatch('sha256:[0-9a-f]{64}', hashes.pop()):
            yield 'cannot confirm hook trust in user config.toml. Review, enable and approve the five WUWEI hooks in /hooks'
        if trust != 'trusted':
            yield f'Project trust missing. Trust loads project settings and rules. After review, in user config.toml set [projects.{quote(root)}] then trust_level = "trusted"'
        if 'default_permissions' in selector:
            source = 'project .codex/config.toml' if selector is overlay else 'user config.toml'
            yield f'Git and network access depend on the profile selected by default_permissions in {source}. Check that profile'
            return
        if mode == 'danger-full-access':
            return
        where = 'In project .codex/config.toml, use existing tables for dotted keys if present. At top level above every table set '
        if windows and not win and not any(features.get(k) is True for k in legacy):
            yield f'workspace-write settings have no effect without the Windows sandbox. {where}windows.sandbox = "elevated"'
        prefix = 'sandbox_mode = "workspace-write" then ' if mode == 'read-only' else ''
        if prefix or not writable:
            yield (f'.git read-only. To allow workspace edits and Git metadata writes, keep existing roots and add .git. {where}'
                   f'{prefix}sandbox_workspace_write.writable_roots = [{quote(root / ".git")}]')
        if prefix or not network:
            yield f'Network closed. Enabling it allows all outbound connections. {where}sandbox_workspace_write.network_access = true'
    except (OSError, ValueError, AttributeError, TypeError, RuntimeError, KeyError, IndexError):
        yield 'cannot determine settings in the config file. Check Codex config.toml and trusted .codex/config.toml'

def codex_files(directory):
    """Write project role agents and exec-policy rules under .codex."""
    from wuwei import agents
    base = Path(directory) / '.codex'
    for role in agents.DESCRIPTIONS:
        ws.atomic_write(base / 'agents' / f'{role}.toml', agents.render_codex(ws.PLUGIN, role, ws.config(directory)['models']))
    pattern = lambda rule: json.dumps(rule[len('Bash('):-len(':*)')].split())  # noqa: E731
    rules = [f'prefix_rule(pattern = {pattern(r)}, decision = "forbidden")' for r in DENY if r.startswith('Bash(')]
    rules += [f'prefix_rule(pattern = {pattern(r)}, decision = "prompt")' for r in ASK]
    ws.atomic_write(base / 'rules' / 'wuwei.rules', '# WUWEI doors for Codex, written by wuwei init --codex.\n' + '\n'.join(rules) + '\n')
    return base

def apply_ruleset(root, repo):
    path = f'repos/{repo}/rulesets'
    try:
        if gh.pages(path + '?includes_parents=true'):
            return f'{repo}: existing rulesets kept' + ('' if guards._delegated(root, repo) else GUARDED)
        if gh.empty(repo):
            return f'{repo}: run setup after the first push'
        checks = gh.required_checks(repo, gh.default_branch(repo), details=True)
        rules = [{'type': 'pull_request', 'parameters': {'required_approving_review_count': 0,
                  **dict.fromkeys(('dismiss_stale_reviews_on_push', 'require_code_owner_review', 'require_last_push_approval',
                                   'required_review_thread_resolution'), False)}}]
        if checks:
            rules.append({'type': 'required_status_checks', 'parameters': {'required_status_checks': checks,
                          'strict_required_status_checks_policy': False}})
    except (gh.GhError, AttributeError, KeyError, TypeError):
        return f'{repo}: rules or branch unreadable'
    body = {'name': 'WUWEI default branch', 'target': 'branch', 'enforcement': 'active', 'bypass_actors': [],
            'conditions': {'ref_name': {'include': ['~DEFAULT_BRANCH'], 'exclude': []}}, 'rules': rules}
    try:
        gh.run(['api', path, '-X', 'POST', '--input', '-'], input=json.dumps(body))
    except gh.GhError:
        return f'{repo}: could not write ruleset with this token'
    return f'{repo}: default-branch ruleset created' + ('' if guards._delegated(root, repo) else GUARDED)

MANAGED = Path('/etc/opencode/opencode.json')

def _checked(path, root=None):  # without a workspace boundary, require root control all the way to /
    parents = path.parents if root is None else path.parents[:path.parents.index(root)]
    for p in (*reversed(parents), path):
        info = p.lstat()
        kind = stat.S_ISREG if p == path else stat.S_ISDIR
        if not kind(info.st_mode) or root is None and (info.st_uid or info.st_mode & 0o022):
            raise ValueError
    return path

def _stamped(body, js):
    if not body.endswith(b'\n'):
        body += b'\n'
    marker = b'// wuwei sha256 %s\n' if js else b'<!-- wuwei sha256 %s -->\n'
    return body + marker % hashlib.sha256(body).hexdigest().encode()

def _install(left, right):
    try:
        try:
            MANAGED.lstat()
        except FileNotFoundError:
            return 'OpenCode: user folder only.'
        match json.loads(_checked(MANAGED).read_text(encoding='utf-8'), object_pairs_hook=guards._unique):
            case {'plugins': [str(folder)]} if Path(folder).is_absolute():
                index = _checked(Path(folder) / 'index.js').read_bytes()
                exe = json.loads(index[len(left):].partition(right)[0])
                body = left + json.dumps(exe).encode() + right
                if isinstance(exe, str) and exe.startswith('/') and index in (body, _stamped(body, True)):
                    return 'OpenCode: root-owned plugin folder configured. Verify all four parts.'
    except (OSError, ValueError, RecursionError):
        pass
    return f'OpenCode: cannot tell which install. Check {MANAGED} and its plugin folder.'

def _existing(root, path):
    with contextlib.suppress(FileNotFoundError):
        return _checked(path, root).read_bytes()

def _opencode(directory):
    if sys.platform != 'linux':
        raise ValueError('OpenCode requires Linux')
    xdg = Path(os.getenv('XDG_CONFIG_HOME') or Path.home() / '.config')
    config = Path(os.getenv('OPENCODE_CONFIG_DIR') or xdg / 'opencode').absolute()
    js, command = config / 'plugins/wuwei.js', directory / '.opencode/commands/wuwei-run.md'
    if not directory.is_dir() or not os.access(directory, os.W_OK | os.X_OK):
        raise ValueError(f'Cannot write workspace {str(directory)!r}')
    template = ws.PLUGIN / 'hooks/wuwei.js'
    if not template.is_file() or not (ws.PLUGIN / 'skills').is_dir():
        raise ValueError('OpenCode needs a full installation of WUWEI.')
    path, hint = js, ' Set OPENCODE_CONFIG_DIR outside Git working trees.'
    try:
        if '..' in config.parts or js.resolve().is_relative_to(directory) or not all(guards.opencode_path(str(p)) for p in (config, js)):
            raise ValueError
        if any(os.path.lexists(p / '.git') for p in js.parents):
            raise ValueError
        hint = ''
        prompt, advice = Path(__file__).with_name('opencode.md').read_text(encoding='utf-8').split('\n\n', 1)
        left, right = template.read_bytes().split(b'"WUWEI_BIN"')
        exe = str(ws.PLUGIN / 'bin/wuwei')
        targets = {js: left + json.dumps(exe).encode() + right,
                   command: (prompt.replace('<executable>', shlex.quote(exe)) + '\n').encode()}
        targets.update((directory / '.agents' / p.relative_to(ws.PLUGIN), p.read_bytes())
                       for p in (ws.PLUGIN / 'skills').glob('*/SKILL.md'))
        pending = {}
        for path, body in targets.items():
            root = Path(config.anchor) if path == js else directory
            current = _existing(root, path)
            data = _stamped(body, path == js)
            if current == data:
                continue
            if current is not None and current != _stamped(current[:current.rfind(b'\n', 0, -1) + 1], path == js):
                raise ValueError
            pending[path] = root, current, data
        for path, (root, prior, data) in pending.items():
            if _existing(root, path) != prior:
                raise ValueError
            ws.atomic_write(path, data, root)
    except (OSError, RuntimeError, ValueError) as exc:
        raise ValueError(f'Cannot install {str(path)!r}.{hint} Check the path and move conflicting files aside before retrying.') from exc
    return advice.replace('<install>', _install(left, right)).rstrip()

def init(directory, cloud=False, codex=False, rulesets=False, opencode=False):
    directory = Path(directory).resolve()
    advice = _opencode(directory) if opencode else None
    (base := directory / ws.DIR).mkdir(exist_ok=True)
    from wuwei import upgrade
    done = list(upgrade.run(directory))
    if fresh := not (base / 'config.toml').is_file():
        repo = guards.origin(str(directory))
        ws.write_config(directory, {**ws.DEFAULTS, 'repos': [repo] if repo else []})
        done.append(f'config: {base / "config.toml"} (repos: {repo or "none found; wuwei config repos owner/name"})')
    goals = Path(__file__).with_name('goals.md').read_text(encoding='utf-8')
    for name, template in (('goals.md', goals), ('.gitignore', IGNORE), ('canary', None)):
        if not (path := base / name).is_file():
            ws.atomic_write(path, template if template is not None else f'wuwei-canary-{os.urandom(12).hex()}\n')
            if name == 'goals.md':
                done.append('goals: .wuwei/goals.md (fill G-1, or let the first plan pass propose goals)')
    done.append(f'permissions: {merge_settings(directory, cloud)} (allow everyday work, deny the doors, ask for infrastructure)')
    if codex:
        done.append(f'codex: role agents and door rules in {codex_files(directory)}')
        done.extend(f'codex: {line}' for line in _codex_settings(directory))
    if cloud:
        done.append(f'cloud: the plugin copied into {vendor(directory)}; commit .claude/ so cloud sessions load it')
    if rulesets:
        done.extend(apply_ruleset(directory, repo) for repo in ws.config(directory)['repos'])
    if fresh or not opencode:
        ws.record(directory, 'workspace.init', {'version': ws.version()})
    if advice:
        done.append(advice)
    return done

def doctor(root):
    rows = [('python', 'ok' if sys.version_info >= (3, 11) else 'fail', f'{sys.version.split()[0]} at {sys.executable}')]
    repos = (config := ws.config(root) if root else ws.DEFAULTS)['repos']
    try:  # a REST read, as WUWEI reads: in a cloud session the proxy's token fails auth status (#1062)
        gh.default_branch(repos[0]) if repos else gh.run(['auth', 'status'])
        rows.append(('gh', 'ok', f'reads {repos[0]}' if repos else 'authenticated'))
    except gh.GhError as exc:
        rows.append(('gh', 'fail', str(exc)))
    if root is None:
        return rows + [('workspace', 'fail', 'no .wuwei/config.toml here or above: run wuwei init')]
    broken = ws.verify(root)
    rows += [('workspace', 'ok', str(root)), ('repos', 'ok' if config['repos'] else 'warn', ', '.join(config['repos']) or 'none configured'),
             ('ledger', 'ok' if not broken else 'fail', 'intact' if not broken else f'broken at {", ".join(broken)}'),
             ('canary', 'ok' if (Path(root) / ws.DIR / 'canary').is_file() else 'warn', '.wuwei/canary')]
    rows.extend(('codex', 'warn', line) for line in _codex_settings(Path(root), doctor=True))
    if (roles := Path(root) / '.codex' / 'agents').is_dir():
        from wuwei import agents
        stale = [r for r in agents.DESCRIPTIONS if not (roles / f'{r}.toml').is_file()
                 or (roles / f'{r}.toml').read_text(encoding='utf-8') != agents.render_codex(ws.PLUGIN, r, config['models'])]
        rows.append(('codex roles', 'warn' if stale else 'ok', f'stale: {", ".join(stale)}: run wuwei init --codex' if stale else 'match the charters'))
    rows += [(var, 'note', f'set to {os.environ[var]}: {half} advice is off') for var, half in (  # a note: the exit code ignores it
        ('CLAUDE_CODE_EFFORT_LEVEL', 'effort'), ('CLAUDE_CODE_SUBAGENT_MODEL', 'model')) if os.environ.get(var)]
    if gone := ws.retired(root):
        rows.append(('retired config', 'warn', ', '.join(gone) + ': run wuwei init to upgrade the workspace'))
    settings = Path(root) / '.claude' / 'settings.json'
    have = json.loads(settings.read_text(encoding='utf-8')).get('permissions', {}) if settings.is_file() else {}
    missing = [r for r in DENY if r not in have.get('deny', [])]
    rows.append(('harness rules', 'ok' if not missing else 'warn', 'present' if not missing else 'run wuwei init'))
    seen = ws.cache_get(root, 'hook-seen', 120)  # PreToolUse writes it, and the doctor's own Bash call fires PreToolUse
    under = f' under {python}' if (python := ws.cache_get(root, 'hook-python', 120)) else ''
    rows.append(('hooks', 'ok', f'fired {max(0, round(ws.now().timestamp() - seen))}s ago{under}') if isinstance(seen, (int, float))
                else ('hooks', 'warn', 'no hook fired in the last 2 minutes: inside a session, the doors and attestations are off'))
    for repo in repos:
        delegated = guards._delegated(root, repo)
        try:
            types = {rule.get('type') for rule in gh.rules(repo, delegated or guards._branch(root, repo))}
        except gh.GhError as exc:
            rows.append((repo, 'warn', f'guarded, rules unreadable ({exc}): every door is refused + detected only'))
            continue
        rows.extend([(repo, 'ok', 'delegated' if delegated else 'guarded'),
                     (f'{repo} merge with gaps', 'ok' if delegated else 'warn', 'delegated' if delegated else 'refused + detected')])
        for door, rule in (('force push', 'non_fast_forward'), ('default branch deletion', 'deletion')):
            wall = rule in types
            rows.append((f'{repo} {door}', 'ok' if wall else 'warn', 'wall + refused' if wall else 'refused'))
    return rows
