"""Set up workspace permissions and report the strength of each door."""

import contextlib, errno, hashlib, json, os, shlex, shutil, stat, sys, tempfile, tomllib
from pathlib import Path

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

EVENTS = ('SessionStart', 'SessionEnd', 'PreToolUse', 'PostToolUse', 'SubagentStop', 'Stop')
GUARDED = '; WUWEI keeps guarding: no verified no-bypass PR rule'
IGNORE = '# The state travels on the wuwei/state branch (wuwei sync), never in a working branch.\n*\n'

def vendor(directory):
    """Install the plugin, skills and agents under .claude for cloud sessions."""
    claude = Path(directory) / '.claude'
    shutil.rmtree(claude / 'wuwei', ignore_errors=True)
    for name in ('bin', 'cli', 'charters', '.claude-plugin'):
        shutil.copytree(ws.PLUGIN / name, claude / 'wuwei' / name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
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

def _trusted(root):
    with contextlib.suppress(OSError, ValueError, AttributeError, RuntimeError):
        path = Path(os.getenv('CODEX_HOME') or Path.home() / '.codex') / 'config.toml'
        with open(path, 'rb', buffering=0, opener=lambda p, f: os.open(p, f | getattr(os, 'O_NONBLOCK', 0))) as file:
            if not stat.S_ISREG(os.fstat(file.fileno()).st_mode) or len(data := file.read((1 << 20) + 1)) > 1 << 20:
                return False
        for name, entry in tomllib.loads(data.decode()).get('projects', {}).items():
            with contextlib.suppress(OSError, ValueError):
                if (isinstance(entry, dict) and entry.get('trust_level') == 'trusted'
                        and Path(name).is_absolute() and root.samefile(name)):
                    return True
    return False

def _diagnostics(root):
    session = os.getenv('CODEX_THREAD_ID')
    seen = ws.cache_get(root, 'hook-seen', 120)  # PreToolUse writes it, and the doctor's own Bash call fires PreToolUse
    under = f' under {python}' if (python := ws.cache_get(root, 'hook-python', 120)) else ''
    if isinstance(seen, (int, float)):
        yield 'hooks', 'ok', f'fired {max(0, round(ws.now().timestamp() - seen))}s ago{under}'
    else:
        fix = '. Review and approve the five WUWEI hooks in /hooks' if session else ''
        yield 'hooks', 'warn', 'no hook fired in the last 2 minutes: inside a session, the doors and attestations are off' + fix
    if not session:
        return
    if not _trusted(Path(root)):
        yield 'codex', 'warn', 'Project trust not confirmed. After review, start Codex in this folder and accept the trust prompt'
    guide = 'See https://taoq-ai.github.io/wuwei/concepts/codex/'
    # _git strips its output: a second answer keeps the spaces a folder name ends with
    if common := guards._git(root, 'rev-parse', '--git-common-dir', '--is-inside-work-tree').rpartition('\n')[0]:
        folder = Path(root) / common
        try:
            info = folder.lstat()
            if stat.S_ISDIR(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:  # no write through a link
                with tempfile.NamedTemporaryFile(dir=folder):
                    pass
        except OSError as exc:
            yield 'codex', 'warn', f'Git write check failed in {folder}: {exc.strerror}' if not isinstance(
                exc, PermissionError) and exc.errno != errno.EROFS else f'Git write refused. To write Git metadata, add {folder} to sandbox_workspace_write.writable_roots. {guide}'
    if os.getenv('CODEX_SANDBOX_NETWORK_DISABLED') == '1':
        yield 'codex', 'warn', f'Network closed. To allow all outbound connections, set sandbox_workspace_write.network_access = true. {guide}'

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
        if os.getenv('CODEX_THREAD_ID'):
            done.extend(f'codex: {line}' for _, status, line in _diagnostics(directory) if status == 'warn')
        else:
            done.append('Run wuwei doctor inside Codex to check hook trust, project trust, .git writes and network access')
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
    rows.extend(_diagnostics(root))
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
