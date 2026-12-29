"""Durable state in git. .wuwei/ travels on its own branch, wuwei/state or WUWEI_STATE_BRANCH, never in a working branch,
so a cloud session's fresh clone starts where the last session stopped. Each clone pushes only its own ledger file,
so no session drops another's rows; plan.json merges by item, the newest change to each winning; other files
follow the last writer, and a file changed both here and on the branch keeps the local copy, but an owner file (OWNER)
takes the branch copy and config.toml is never taken over a local one. A file holding a token or the canary, or a link, never leaves the machine."""

import contextlib, contextvars, errno, hashlib, ntpath, os, re, shutil, subprocess, sys, tempfile, tomllib
from pathlib import Path

from wuwei import guards, plan, ws

LOCAL = ('briefs', 'cache', 'traces.jsonl', 'executable', 'plan.html', 'handover.md', 'canary')  # per machine, never synced
OWNER = ('goals.md', 'standards.md')  # changed on the branch, the branch copy wins: an owner edit made on GitHub (config.toml never: #1305)

def remote(host=False):  # host: a machine that set WUWEI_SYNC=1; the vendored hook never asks, so it never runs beside the plugin
    return os.environ.get('CLAUDE_CODE_REMOTE') == 'true' or host and os.environ.get('WUWEI_SYNC') == '1'
OWN = contextvars.ContextVar('own', default=None)  # the folder of a hook's own repository
def _git(cwd, *args, env=None, data=None):
    base = {**os.environ, 'GIT_DIR': cwd, 'GIT_PROTOCOL_FROM_USER': '0'} if cwd == OWN.get() else os.environ
    done = subprocess.run(['git', *args], cwd=cwd, input=data, capture_output=True, timeout=60, env={**base, **(env or {})})
    if done.returncode:
        raise RuntimeError(_show(done.stderr.decode(errors='replace').strip()) or f'git {args[0]} failed')
    return done.stdout
def _text(cwd, *args, **kwargs):
    return _git(cwd, *args, **kwargs).decode().strip()
def _top(path):
    with contextlib.suppress(RuntimeError, OSError):
        return _text(path, 'rev-parse', '--show-toplevel')
def _repo(top):
    """The checkout, or in a hook a new repository that takes only origin's addresses from it, so git follows the user's own settings alone."""
    if own := OWN.get():
        _git(own, 'init', '-q', '--bare', '--object-format=' + _text(top, 'rev-parse', '--show-object-format'))
        for key, way in (('remote.origin.url', ()), ('remote.origin.pushurl', ('--push',))):
            read = 'remote', 'get-url', *way, '--all', 'origin'
            urls = [url if url[:1] in ('', '~', '-') or ':' in url.split('/')[0] else os.path.join(top, url)  # git's own rule: a local path, relative to the checkout
                    for url in os.fsdecode(_git(top, *read)).split('\n')[:-1]]
            for url in urls:
                _git(own, 'config', '--add', '--', key, url)
            if _git(top, 'config', '--default', '', '--get', key, '\n') != b'\n' or _git(own, *read) != os.fsencode('\n'.join((*urls, ''))):
                raise RuntimeError(f'{key} cannot be carried over exactly')  # it holds a newline, or git reads it back changed
        for name in ('file', 'ext'):
            _git(own, 'config', f'protocol.{name}.allow', 'never')
    return own or top
def _fetch(top, branch):
    """The state branch's commit after a fetch, or None when origin has no such branch; a failed read of origin raises."""
    ref = f'refs/heads/{branch}'
    try:
        try:
            _git(top, 'fetch', '-q', *['--depth=1'] * (top == OWN.get()), 'origin', f'+{ref}:refs/remotes/origin/{branch}')
            return _text(top, 'rev-parse', f'refs/remotes/origin/{branch}')
        except RuntimeError:  # ls-remote also matches a suffix after any slash
            if any(line.endswith(b'\t' + ref.encode()) for line in _git(top, 'ls-remote', 'origin', ref).splitlines()):
                raise
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f'cannot read {branch} from origin: {exc}') from exc

def _tree(top, commit):
    for entry in _git(top, 'ls-tree', '-rz', commit).decode(errors='surrogateescape').split('\0')[:-1]:
        info, name = entry.split('\t', 1)
        yield name, None if info.startswith('160000 ') else info.split()[-1]
def _fold(name):
    return guards.windows(name).casefold()
def _plain(name):
    parts = name.split('/')
    return (name.isprintable() and '\\' not in name and (folded := _fold(parts[0])) not in LOCAL
            and (parts[0] == folded or folded not in (*OWNER, 'plan.json', 'config.toml', 'ledger', 'verdicts'))
            and all(_fold(p) not in ('', '.', '..', '.git') and not ntpath.splitdrive(p)[0] for p in parts))
def _show(name):
    return name if len(name) <= 80 and name.isascii() and name.isprintable() else ascii(name)[:80]
def _names(names):
    return ', '.join(map(_show, names))

def files(root):
    """The durable files under .wuwei/, by their path inside it; a verdict masked for secrets and the canary (wuwei/state may be public)."""
    base, canary = Path(root) / ws.DIR, ws.canary(root)
    return {name: guards.mask(path.read_bytes(), canary) if name.startswith('verdicts/') else path.read_bytes() for path in sorted(base.rglob('*'))
            if path.is_file() and not path.is_symlink() and (name := path.relative_to(base).as_posix()).split('/')[0] not in LOCAL and not path.name.endswith('.tmp')}
def _sendable(root):
    """Hold and name files with a refused name, a guards.SECRETS match or the canary."""
    found, canary = files(root), ws.canary(root).encode()
    if 'plan.json' in found:
        plan.parse(found['plan.json'])
    held = [name for name, data in found.items() if not _plain(name) or guards.SECRETS.search(data.decode('utf-8', 'replace')) or canary and canary in data]
    return {name: data for name, data in found.items() if name not in held}, held
def _digests(found):
    return {name: hashlib.sha256(data).hexdigest() for name, data in found.items()}
def _theirs(root, name):
    return name.startswith('ledger/') and name != f'ledger/{ws.clone(root)}.jsonl'
TOML = re.compile(r"""#[^\r\n]*|"{3}(?:[^"\\]++|\\[\s\S]|"(?!""))*+"{3,5}|'{3}[\s\S]*?'{3,5}|"(?:[^"\\\r\n]++|\\.)*+"|'[^'\r\n]*'|[][{},=\r\n]""")
def _spelled(word, more=''):  # its letters, then as a quoted string: every escape of TOML 1.0 and 1.1, whichever this Python reads
    odd = r'\0-\x08\x0b\x0c\x0e-\x1f\x7f\udc80-\udcff'  # no TOML holds these: a repair drops them, wherever they stand in the word or its escapes
    stray = f'[{more}{odd}]*+'
    join = rf'{stray}(?:\\(?!{stray}[xuU])[ \t{odd}]*+(?:\r\n?|\n)[ \t\r\n{odd}]*+)*+'  # a line that ends in a backslash goes on
    text = join.join(rf'(?:{re.escape(c)}|\\{stray}(?:x|u{stray}(?:0{stray}){{2}}|U{stray}(?:0{stray}){{6}}){stray}(?i:{stray.join(f"{ord(c):02x}")}))' for c in word)
    return text, rf"""(?:"{{3}}(?:\r\n?|\n)?{join}{text}{join}"{{3}}|"{text}"|'{{3}}(?:\r\n?|\n)?{word}'{{3}}|'{word}')"""
ENTRY = _spelled('repo-settings')[1]
KEY = rf'[ \t]*(?:allow|{_spelled("allow")[1]})[ \t]*'
ANY = re.compile(rf'(?<![\w\\-]){_spelled("repo-settings", chr(9) + chr(13))[0]}(?![\w-]|\\[xuU])')
def _restore_config(data):
    """The branch's config.toml without repo-settings in its top-level allow list: only this clone's owner can give it.
    In a file this Python cannot read, or over 16 KB, no list is certain, and a later repair would bring the word back: there an underscore replaces it everywhere."""
    text, out, i, line, key, depth, ours, gone = data.decode('utf-8', 'surrogateescape'), [], 0, 0, None, 0, False, False
    try:  # as every other reader takes it: UTF-8, with the newlines of read_text. A long key costs tomllib its square, so a big file is not read
        sure = len(data) <= 16384 and tomllib.loads(re.sub('\r\n?', '\n', data.decode('utf-8'))) is not None
    except (ValueError, RecursionError, MemoryError):
        sure = False
    if not sure:
        kept = ANY.sub('_', text)
        return kept.encode('utf-8', 'surrogateescape'), '; left out repo-settings' * (kept != text)
    for m in TOML.finditer(text):
        t, drop = m[0], False
        if depth == 1 and ours and (re.fullmatch(ENTRY, t) or t == ',' and gone):  # its comma goes too
            drop, gone = True, t != ','
        elif not depth and t in '\r\n':
            line, key = m.end(), None
        elif not depth and t == '=':
            key = text[line:m.start()]
        elif not depth and t in '[{':
            if key is None:  # a table: no top-level key follows
                break
            ours, gone = t == '[' and bool(re.fullmatch(KEY, key)), False
        depth += (t in '[{') - (t in ']}')
        if drop:
            out.append(text[i:m.start()])
            i = m.end()
    return (''.join(out) + text[i:]).encode('utf-8', 'surrogateescape'), '; left out repo-settings' * bool(out)
def pull(root):
    """Bring the state branch into .wuwei/."""
    state = ws.state_branch()
    if not (top := _top(root)):
        return 'not a git repository: the state stays local'
    if not (commit := _fetch(top := _repo(top), state)):
        return f'no {state} branch yet'
    synced = ws.cache_get(root, 'sync', float('inf')) or {}
    here, kept, took, branch, skipped = files(root), [], [], {}, set()
    base, omitted = Path(root) / ws.DIR, ''
    for name, blob in _tree(top, commit):
        if not blob or not _plain(name) or name not in here and not name.endswith('.tmp') and os.path.lexists(base / name):
            old = next((n for n in here if n.lower() == name), None) if blob and name in OWNER else None
            if not old or not os.path.samestat((base / old).lstat(), (base / name).lstat()):
                skipped.add(name)
                continue
            (base / old).rename(base / name)
            here[name] = here.pop(old)
        data = _git(top, 'cat-file', 'blob', blob)
        branch[name] = hashlib.sha256(data).hexdigest()
        local = here.get(name)
        if local == data or name == f'ledger/{ws.clone(root)}.jsonl' or name == 'plan.json' and local is not None and plan.merge(root, data):
            continue
        if name == 'plan.json':
            plan.parse(data)
            ws.require(local is None or not any(r.get('kind') == 'reply' and r.get('item') for r in plan.parse(local)),
                       'cannot merge plan.json, check the plan and its item IDs before pulling')
        mine = local is not None and not _theirs(root, name) and _digests({name: local})[name] != synced.get(name)
        if name == 'config.toml' and local is not None or mine and (name not in OWNER or branch[name] == synced.get(name)):
            kept += [name] * (branch[name] != synced.get(name))  # changed only here: kept and pushed next, no note
            continue
        if name == 'config.toml':
            data, omitted = _restore_config(data)
        try:  # no link a seat planted is followed: the pull stops there and names the file
            ws.atomic_write(base / name, data, base)  # bytes: a binary artifact pulls as it is
        except OSError as exc:
            if local is None and (exc.errno in (errno.ENAMETOOLONG, errno.EINVAL) or getattr(exc, 'winerror', None) in (123, 206)):
                del branch[name]
                skipped.add(name)
                continue
            raise OSError(exc.errno, f'{_show(exc.strerror or str(exc))} at {ws.DIR}/{_show(name)}; a link there is never followed') from exc
        took += [name] * mine
    ws.cache_put(root, 'sync', {**branch, **{name: synced.get(name) for name in kept if name == 'config.toml'}})  # what the branch holds (a kept config: what it held), so push sends what was kept or is new here (#1060)
    note = f'; kept local {_names(sorted(kept, key=lambda n: n != "config.toml"))} (changed here and on the branch; the next push sends it unless it holds a token or the canary)' if kept else ''
    note += f'; took the branch copy of {_names(took)} (an owner file changed on the branch wins)' if took else ''
    note += f'; skipped {_names(sorted(skipped))}' if skipped else ''
    return f'pulled {state} at {commit[:7]}{omitted}{note}'
def push(root):
    """Commit .wuwei/ onto the state branch, beside the working branch, and push it."""
    state = ws.state_branch()
    if not (top := _top(root)):
        return 'not a git repository: the state stays local'
    (here, held), prior = _sendable(root), ws.cache_get(root, 'sync', float('inf')) or {}
    reason = 'invalid name, token or canary' if any(not _plain(n) for n in held) else 'a token or the canary in it'
    note = f'; held {_names(held)} ({reason})' if held else ''
    if prior == (want := {**{name: prior[name] for name in held if name in prior}, **_digests(here)}):  # a held file stays as the branch has it
        return 'state already pushed' + note
    top = _repo(top)
    ident = {} if _text(top, 'config', '--default', '', '--get', 'user.email') else {
        f'GIT_{who}_{what}': value for who in ('AUTHOR', 'COMMITTER') for what, value in (('NAME', 'wuwei'), ('EMAIL', 'wuwei@localhost'))}
    for attempt in (1, 2):
        parent, skipped = _fetch(top, state), set()
        names = {name for name, blob in _tree(top, parent) if blob} if parent else set()
        if 'plan.json' in here and ('plan.json' in names or any(map(plan.numeric_reply, plan.parse(here['plan.json'])))):
            if not plan.merge(root, _git(top, 'cat-file', 'blob', f'{parent}:plan.json') if 'plan.json' in names else b'{"items":[]}'):
                raise ValueError('cannot merge plan.json, check the plan and its item IDs before pushing')
            here = _sendable(root)[0]
        with tempfile.TemporaryDirectory() as temp:
            env = {'GIT_INDEX_FILE': str(Path(temp) / 'index'), **ident}
            _git(top, 'read-tree', *([parent] if parent else ['--empty']), env=env)
            for name, data in here.items():
                if name in names and (_theirs(root, name) or name in (*OWNER, 'config.toml') and _digests({name: _git(top, 'cat-file', 'blob', f'{parent}:{name}')})[name] != prior.get(name)):
                    skipped.add(name)
                    continue  # another clone's rows, or an owner file or config changed on the branch: the next pull takes or names it
                blob = _text(top, 'hash-object', '-w', '--stdin', data=data)
                _git(top, 'update-index', '--add', '--cacheinfo', f'100644,{blob},{name}', env=env)
            tree = _text(top, 'write-tree', env=env)
            if parent and tree == _text(top, 'rev-parse', parent + '^{tree}'):
                break
            commit = _text(top, 'commit-tree', tree, *(['-p', parent] if parent else []), '-m', f'wuwei: state from clone {ws.clone(root)}', env=env)
        try:
            _git(top, 'push', '-q', 'origin', f'{commit}:refs/heads/{state}')
            break
        except RuntimeError:
            if attempt == 2:
                raise
    skipped &= {*OWNER, 'config.toml'}
    ws.cache_put(root, 'sync', {**want, **_digests(here), **{name: prior.get(name) for name in skipped}})  # a skipped file keeps its last synced digest, so the next pull names a local edit
    return f'pushed .wuwei/ to {state}{note}' + (f'; skipped {_names(sorted(skipped))}' if skipped else '')
def restore(cwd):
    """At a cloud session's start: the workspace, rebuilt from the state branch when the clone has none."""
    root = ws.find(cwd)
    if not (top := root or _top(cwd or os.getcwd())):
        return None
    stray = (base := Path(top) / ws.DIR).is_dir()
    base.mkdir(exist_ok=True)
    try:
        if '; ' in (note := pull(top)):
            print(f'wuwei sync: {note}'[:300], file=sys.stderr)
        if root or note.startswith('pulled') and (base / 'config.toml').is_file():
            return Path(top)
    finally:  # a failed read leaves no folder either
        if not stray and not (base / 'config.toml').is_file():
            shutil.rmtree(base)
