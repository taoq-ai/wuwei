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

def _folder(root, name):
    path = root / name
    with contextlib.suppress(FileNotFoundError):
        path.lstat()
        if not path.is_dir() or not path.resolve(strict=True).is_relative_to(root) or not os.access(path, os.R_OK | os.W_OK | os.X_OK):
            raise ValueError(f'Cannot write folder {str(path)!r}')
    return path.resolve()

def _write(root, path, data, mode=0o666):
    path = _folder(root, path.parent) / path.name
    if (path.is_symlink() and path.name != 'settings.json' or not path.is_file() or path.read_bytes() != data
            or mode == 0o777 and not os.access(path, os.X_OK)):
        ws.atomic_write(path, data, root, mode)

def merge_settings(directory, cloud=False, check=False):
    """Add WUWEI's rules, and in the cloud its hooks, to .claude/settings.json without touching anything else in it."""
    path = _folder(root := Path(directory).resolve(), '.claude') / 'settings.json'
    ws.require(not cloud or path.resolve().is_relative_to(root), f'{str(path)!r} leads outside the workspace')  # the owner's own settings would be copied into files to commit
    with ws.reading(path):
        data = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
        permissions = data.setdefault('permissions', {})
        for key, rules in (('allow', ALLOW), ('deny', DENY), ('ask', ASK)):
            current = permissions.setdefault(key, [])
            current.extend(rule for rule in rules if rule not in current)
        for event in EVENTS if cloud else ():
            command = f'"$CLAUDE_PROJECT_DIR"/.claude/wuwei/bin/wuwei hook {event}'
            entries = data.setdefault('hooks', {}).setdefault(event, [])
            if not any(h.get('command') == command for entry in entries for h in entry.get('hooks', [])):
                entries.append({'hooks': [{'type': 'command', 'command': command}]})
    if not check:
        _write(root, path, (json.dumps(data, indent=2) + '\n').encode())
    return path

EVENTS = ('SessionStart', 'PreToolUse', 'PostToolUse', 'SubagentStop', 'Stop')
GUARDED = '; WUWEI keeps guarding: no verified no-bypass PR rule'
IGNORE = '# The state travels on the wuwei/state branch (wuwei sync), never in a working branch.\n*\n'

def vendor(directory, check=False):
    """Install the plugin, skills and agents under .claude for cloud sessions."""
    claude = _folder(root := Path(directory).resolve(), '.claude')
    plugin = claude / 'wuwei'
    files = {plugin / p.relative_to(ws.PLUGIN): p for pattern in ('bin/**/*', 'cli/**/*', 'charters/**/*', '.claude-plugin/**/*', 'agents/allowlist.json')
             for p in ws.PLUGIN.glob(pattern) if '__pycache__' not in p.parts and p.suffix != '.pyc' and p.is_file()}
    files.update((claude / p.relative_to(ws.PLUGIN), p) for pattern in ('skills/**/*', 'agents/*.md') for p in ws.PLUGIN.glob(pattern) if p.is_file())
    for folder in (*dict.fromkeys(d for p in files for d in reversed(p.parents[:p.parents.index(claude)])), claude / 'skills/wuwei'):
        _folder(root, folder)
    for folder in (plugin, claude / 'skills/wuwei'):  # both may be removed below, and a link is not WUWEI's to remove
        ws.require(folder.resolve() == folder.parent.resolve() / folder.name, f'Cannot replace linked folder {str(folder)!r}')
    with ws.reading(old := claude / 'skills/wuwei/SKILL.md'):
        retired = old.is_file() and 'name: wuwei\n' in old.read_text(encoding='utf-8')
    if check:
        return
    if any(p not in files and p.name != '.gitignore' and (p.is_symlink() or not p.is_dir()) for p in plugin.rglob('*')):
        shutil.rmtree(plugin)
    if retired:
        shutil.rmtree(old.parent)  # 2.0 renamed WUWEI's reference skill to wuwei-rules
    for target, source in files.items():
        _write(root, target, source.read_bytes(), 0o777 if source == ws.PLUGIN / 'bin/wuwei' else 0o666)
    _write(root, plugin / '.gitignore', b'__pycache__/\n')
    return claude

def codex_files(directory):
    """Write project role agents and exec-policy rules under .codex."""
    from wuwei import agents
    base = _folder(root := Path(directory).resolve(), '.codex')
    for role in agents.DESCRIPTIONS:
        _write(root, base / 'agents' / f'{role}.toml', agents.render_codex(ws.PLUGIN, role, ws.config(directory)['models']).encode())
    pattern = lambda rule: json.dumps(rule[len('Bash('):-len(':*)')].split())  # noqa: E731
    rules = [f'prefix_rule(pattern = {pattern(r)}, decision = "forbidden")' for r in DENY if r.startswith('Bash(')]
    rules += [f'prefix_rule(pattern = {pattern(r)}, decision = "prompt")' for r in ASK]
    _write(root, base / 'rules/wuwei.rules', ('# WUWEI doors for Codex, written by wuwei init --codex.\n' + '\n'.join(rules) + '\n').encode())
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
    with contextlib.suppress(OSError, ValueError, RecursionError):
        try:
            MANAGED.lstat()
        except FileNotFoundError:
            return 'OpenCode: user folder only.'
        match json.loads(_checked(MANAGED).read_text(encoding='utf-8'), object_pairs_hook=ws.unique):
            case {'plugins': [str(folder)]} if Path(folder).is_absolute():
                index = _checked(Path(folder) / 'index.js').read_bytes()
                exe = json.loads(index[len(left):].partition(right)[0])
                body = left + json.dumps(exe).encode() + right
                if isinstance(exe, str) and exe.startswith('/') and index in (body, _stamped(body, True)):
                    return 'OpenCode: root-owned plugin folder configured. Verify all four parts.'
    return f'OpenCode: cannot tell which install. Check {MANAGED} and its plugin folder.'

def _existing(root, path):
    with contextlib.suppress(FileNotFoundError):
        return _checked(path, root).read_bytes()

def _opencode(directory):
    ws.require(sys.platform == 'linux', 'OpenCode requires Linux')
    xdg = Path(os.getenv('XDG_CONFIG_HOME') or Path.home() / '.config')
    config = Path(os.getenv('OPENCODE_CONFIG_DIR') or xdg / 'opencode').absolute()
    js, command = config / 'plugins/wuwei.js', directory / '.opencode/commands/wuwei-run.md'
    template = ws.PLUGIN / 'hooks/wuwei.js'
    ws.require(template.is_file() and (ws.PLUGIN / 'skills').is_dir(), 'OpenCode needs a full installation of WUWEI.')
    path, hint = js, ' Set OPENCODE_CONFIG_DIR outside Git working trees.'
    try:
        if '..' in config.parts or js.resolve().is_relative_to(directory) or not all(guards.opencode_path(str(p)) for p in (config, js)):
            raise ValueError
        ws.require(not any(os.path.lexists(p / '.git') for p in js.parents))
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
            ws.require(_existing(root, path) == prior)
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

def _diagnostics(root, checked=None):
    host, _ = ws.caller()
    if host == 'opencode':
        from wuwei import seat
        try:
            seat.qualification()
            yield 'seat box', 'ok', 'qualified'
        except ValueError as error:
            yield 'seat box', 'warn', str(error)
        yield 'hooks', 'ok' if checked else 'warn', 'OpenCode doors checked for this call' if checked else 'OpenCode call unchecked'
        return
    session = os.getenv('CODEX_THREAD_ID')
    scope = {'codex': 'this Codex session', 'claude': 'this Claude Code session'}.get(host, 'this session')
    def valid(value):
        return type(value) in (int, float) and abs(value) <= sys.float_info.max
    shared = ws.cache_get(root, 'hook-seen', 120)
    if host == 'cli':
        where, seen, python = '', shared, ws.cache_get(root, 'hook-python', 120)
    else:
        where = f' in {scope}'
        stamp = None if host == 'unknown' else ws.cache_get(root, ws.hook_stamp(), 120)  # the doctor's own Bash call fires PreToolUse
        seen, python = (stamp.get('seen'), stamp.get('python')) if isinstance(stamp, dict) else (None, None)
    if valid(seen):
        under = f' under {python}' if python else ''
        yield 'hooks', 'ok', f'fired {max(0, round(ws.now().timestamp() - seen))}s ago{where}{under}'
    else:
        fix = '. Review and approve the five WUWEI hooks in /hooks' if session else ''
        message = f'no hook fired{where} in the last 2 minutes: inside a session, the doors and attestations are off'
        if valid(shared):
            message = (f'a hook fired in this workspace but none is recorded for {scope}. '
                       'The hooks may not be approved for this session or an older WUWEI may still be running')
        yield 'hooks', 'warn', message + fix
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
    ws.require(directory.is_dir() and os.access(directory, os.W_OK | os.X_OK), f'Cannot write workspace {str(directory)!r}')
    for name in (ws.DIR, '.wuwei/cache', '.wuwei/ledger', '.claude', *(('.codex', '.codex/agents', '.codex/rules') if codex else ())):
        _folder(directory, name)
    base = directory / ws.DIR
    for name in ('clone', 'plan.lock'):
        if ws._cached(directory, name, '') is None:
            raise ValueError(f'Cannot write {str(base / "cache" / name)!r}')
    if cloud:
        vendor(directory, check=True)
    for path in (p for pattern in ('*', 'memory/*', 'days/*', 'days/*/*', 'days/*/decisions/*') for p in base.glob(pattern)):
        ws.require(not path.exists() or path.resolve().is_relative_to(directory), f'{str(path)!r} leads outside the workspace')  # the upgrade copies what it reads here
    for path in (base / 'ledger').glob('*.jsonl'):
        ws.require(not path.is_symlink() and path.is_file(), f'Cannot append to {str(path)!r}')
    from wuwei import plan, upgrade
    text = lambda path: path.is_file() and path.read_text(encoding='utf-8')  # noqa: E731
    for path, read in ((base / 'config.toml', lambda _: (ws.retired(directory), ws.config_text(ws.config(directory)))), (base / 'plan.json', lambda _: plan.items(directory)),
                       (base / 'config.0x.toml', lambda path: tomllib.loads(text(path) or '')), (base / 'goals.md', text), (base / 'standards.md', text),
                       (base / 'cache/clone', text)):
        with ws.reading(path):
            read(path)
    ws.ledger(directory)
    merge_settings(directory, cloud, check=True)
    advice = _opencode(directory) if opencode else None
    base.mkdir(exist_ok=True)
    done = list(upgrade.run(directory))
    if fresh := not (base / 'config.toml').is_file():
        repo = guards.origin(str(directory))
        ws.write_config(directory, {**ws.DEFAULTS, 'repos': [repo] if repo else []})
        done.append(f'config: {base / "config.toml"} (repos: {repo or "none found; wuwei config repos owner/name"})')
    goals = Path(__file__).with_name('goals.md').read_text(encoding='utf-8')
    for name, template in (('goals.md', goals), ('.gitignore', IGNORE), ('canary', None)):
        if not (path := base / name).is_file():
            ws.atomic_write(path, template if template is not None else f'wuwei-canary-{os.urandom(12).hex()}\n', directory)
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
    if fresh or not ws.rows(directory, 'workspace.init'):
        ws.record(directory, 'workspace.init', {'version': ws.version()})
    if advice:
        done.append(advice)
    return done

def doctor(root, checked=None):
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
    rows.extend(_diagnostics(root, checked))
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
