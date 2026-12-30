"""The workspace: config, the hash-chained ledger, traces and small caches under .wuwei/."""

import contextlib, datetime, hashlib, json, os, re, stat, threading, time, tomllib
from pathlib import Path
from contextvars import ContextVar

if os.name == 'nt':
    import ctypes
    import msvcrt
    import winreg
else:
    import fcntl
    import pwd

DIR = '.wuwei'
DEFAULTS = {'repos': [], 'owner_paths': [], 'prioritisation': 'wsjf', 'tracker': 'github', 'telemetry': True, 'models': {}, 'allow': []}
GENESIS = '0' * 64
FORMAT = 1  # the ledger and verdict format; a later version still reads rows without 'v'
PLUGIN = Path(__file__).resolve().parents[2]
try:  # the harness's transcripts; never HOME or USERPROFILE, which a caller sets
    if os.name == 'nt':  # the profile Windows set at logon
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Volatile Environment') as key:
            PROJECTS = Path(winreg.QueryValueEx(key, 'USERPROFILE')[0]) / '.claude' / 'projects'
    else:
        PROJECTS = Path(pwd.getpwuid(os.getuid()).pw_dir) / '.claude' / 'projects'
except (KeyError, OSError):  # no account entry: nothing lies under /dev/null, so answers and stops record as unconfirmed
    PROJECTS = Path('/dev/null/.claude/projects')
SESSIONS = PROJECTS.parent.parent / '.codex' / 'sessions'

def require(ok, *reason):
    if not ok:
        raise ValueError(*reason)

def unique(pairs):  # a decoder callback: a call more in here lowers the nesting Python 3.11 can read
    if len(obj := dict(pairs)) != len(pairs):
        raise ValueError('duplicate JSON key')
    return obj

def find(start=None):
    """Find the enclosing workspace by config.toml. Linked worktrees defer to the main checkout."""
    path, read = Path(start or os.getcwd()).resolve(), lambda f: f.read_text(encoding='utf-8') if f.is_file() else ''  # never a FIFO
    # a .wuwei/ it cannot search (mode 000) still counts, so the hooks fail closed there
    real = lambda c: os.path.isfile(c / DIR / 'config.toml') or os.path.isdir(c / DIR) and not os.access(c / DIR, os.X_OK)  # noqa: E731
    for candidate in (path, *path.parents):  # one pass, no recursion; with no workspace above the main checkout, the search goes on above the worktree
        with contextlib.suppress(OSError, ValueError):  # only a .git file names a worktree's gitdir; its commondir is the main .git
            gitdir = candidate / (text := read(candidate / '.git')).removeprefix('gitdir:').strip()
            path = next(filter(real, common.parents), candidate.parent) if text and not real(candidate) and (common := (gitdir / read(gitdir / 'commondir').strip()).resolve()).name == '.git' else path
        if os.path.lexists(candidate / '.git') or real(candidate):
            break  # the nearest worktree, repository or set-up workspace ends the look-ahead, even after a raise: nothing above it redirects it
    return next(filter(real, (path, *path.parents)), None)
def version():
    return json.loads((PLUGIN / '.claude-plugin' / 'plugin.json').read_text(encoding='utf-8'))['version']
def now():
    return datetime.datetime.now(datetime.timezone.utc)
def today():
    return now().date().isoformat()
def local_day():  # the day-end calendar day: the end is local time, so is its day
    return now().astimezone().date().isoformat()
def day_of(ts):  # the local day of an ISO time: the day key of a report, a checkpoint and the day end ('' when it is no time)
    with contextlib.suppress(ValueError, OverflowError):  # a time at the calendar edge has no local day
        return datetime.datetime.fromisoformat(str(ts).replace('Z', '+00:00')).astimezone().date().isoformat()
    return ''

def day_end(root, default=''):
    """Today's local day end (day-end): WUWEI_DAY_END=HH:MM, else default, moved once by today's day.extended row; None when neither reads."""
    if not (hm := next(filter(None, (re.fullmatch(r'([01][0-9]|2[0-3]):([0-5][0-9])', t) for t in (os.environ.get('WUWEI_DAY_END', '').strip(), default))), None)):
        return None
    at = now().astimezone()
    moved = [d['hours'] for r in rows(root, 'day.extended') if (d := r['data']).get('date') == local_day() and type(d.get('hours')) is int]
    return at.replace(hour=int(hm[1]), minute=int(hm[2]), second=0, microsecond=0) + datetime.timedelta(hours=(moved or [0])[0])
def retro_due(root):  # no retro this local day (the report and its retro are named by it): the first close past the end runs it (day-end)
    return not (Path(root) / DIR / 'retro' / f'{local_day()}.md').is_file()
def retro_days(root, book=None, today=None):
    """Finished local days with unread landings, oldest first."""
    today = today or local_day()
    first = (datetime.date.fromisoformat(today) - datetime.timedelta(days=7)).isoformat()
    book = ledger(root) if book is None else book
    replies = {i for r in book if r.get('kind') == 'reply.owed' and isinstance(i := r.get('data', {}).get('id'), str)}
    done, days, read = set(), set(), {}
    for row in book:
        kind, item, ts = row.get('kind'), row.get('data', {}).get('id'), row.get('ts', '')
        if kind not in ('item.done', 'item.open', 'item.updated') or not isinstance(item, str) or not item.strip():
            continue
        if 'T' not in ts or not (day := day_of(ts)):  # a date alone cannot establish a transition
            continue
        if kind != 'item.done':  # restore or plan add on a completed item
            done.discard(item)
        elif item not in done and item not in replies:
            done.add(item)
            if first <= day < today:
                if day not in read:
                    read[day] = 0
                    with contextlib.suppress(OSError):
                        info = (Path(root) / DIR / 'retro' / f'{day}.md').stat()
                        if stat.S_ISREG(info.st_mode):
                            read[day] = info.st_mtime
                if datetime.datetime.fromisoformat(ts).timestamp() > read[day]:
                    days.add(day)
    return sorted(days)

def atomic_write(path, text, root=None, mode=0o666):  # every folder below root and the file are reached by descriptor: no link is followed
    path = Path(path)
    require('..' not in (path if root is None else path.relative_to(root)).parts, 'parent step in write path')
    if root is None:  # by default the file's own folder, made first
        root, _ = path.parent, path.parent.mkdir(parents=True, exist_ok=True)
    if os.mkdir not in os.supports_dir_fd:
        return _write_by_name(path, text, Path(root))
    temp = f'.{path.name}.{os.getpid()}.{threading.get_ident()}.tmp'  # threads share a pid (#1121)
    with _parent(root, path) as fd:
        with contextlib.suppress(FileNotFoundError):  # a link planted at the temporary name is removed, never written through
            os.unlink(temp, dir_fd=fd)
        with open(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode, dir_fd=fd), 'wb') as out:
            out.write(text if isinstance(text, bytes) else text.encode('utf-8'))
        os.replace(temp, path.name, src_dir_fd=fd, dst_dir_fd=fd)
@contextlib.contextmanager
def _parent(root, path, exclusive=False):
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | (os.O_NOFOLLOW if exclusive else 0))
    try:
        for part in path.parent.relative_to(root).parts:
            with contextlib.suppress(FileExistsError):
                os.mkdir(part, dir_fd=fd)
            fd, up = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd), fd
            os.close(up)
        yield fd
    finally:
        os.close(fd)

def publish(root, path, body, prior):
    if os.mkdir not in os.supports_dir_fd or '..' in path.relative_to(root).parts:
        raise OSError('descriptor walk unavailable')
    with _parent(root, path, True) as fd:
        require(not prior or prior.issubset(os.listdir(fd)), 'skipped verdict suffix')
        with open(os.open(path.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd), 'wb') as out:
            created = os.fstat(out.fileno())
            if os.write(out.fileno(), body) != len(body):
                raise OSError('short write')
    with _parent(root, path, True) as fd:
        with open(os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd), 'rb') as saved:
            if not os.path.samestat(created, os.fstat(saved.fileno())) or saved.read(len(body) + 1) != body:
                raise OSError('changed verdict')

def _write_by_name(path, text, root):  # Windows has no dir_fd: each folder below root is held, then checked for a link
    folder, temp, held = root, f'.{path.name}.{os.getpid()}.{threading.get_ident()}.tmp', []
    try:
        for part in path.parent.relative_to(root).parts:
            folder = folder / part
            with contextlib.suppress(FileExistsError):
                folder.mkdir()
            held.append(_hold(folder))
            if folder.is_symlink() or getattr(os.lstat(folder), 'st_file_attributes', 0) & 0x400:  # a reparse point: a junction
                raise OSError(f'{folder} is a link; WUWEI writes only into real folders')
        with contextlib.suppress(FileNotFoundError):  # a link planted at the temporary name is removed, never written through
            os.unlink(folder / temp)
        with open(os.open(folder / temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o666), 'wb') as out:
            out.write(text if isinstance(text, bytes) else text.encode('utf-8'))
        for wait in (0.01, 0.05, 0.2, 1, None):  # Windows refuses a replace while another writer replaces the same name
            try:
                os.replace(folder / temp, folder / path.name)
                break
            except PermissionError:
                if wait is None:
                    raise
                time.sleep(wait)
    finally:
        for handle in filter(None, held):
            _kernel().CloseHandle(ctypes.c_void_p(handle))
def _kernel():
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.restype = ctypes.c_void_p
    return kernel
def _hold(folder):  # Windows: a handle that shares no delete, so the folder is never renamed or swapped for a link while held
    if os.name != 'nt':
        return None
    handle = _kernel().CreateFileW(str(folder), 0x81, 3, None, 3, 0x02200000, None)  # list access, so its share mode binds; the link itself
    if handle in (None, ctypes.c_void_p(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    return handle
def canary(root):  # the workspace canary, or '' when the file is missing or not readable text: a record never waits on it
    with contextlib.suppress(OSError, UnicodeError):
        return path.read_text(encoding='utf-8').strip() if (path := Path(root) / DIR / 'canary').is_file() else ''
    return ''
SETTINGS = 'Only the owner can enable this. Add repo-settings to the allow = [...] line in .wuwei/config.toml by hand.'
def owner_set(text):  # repo-settings counts only when an allow line spells it out, the one form the edit guard has to know (+: a patch's added line)
    return any(re.match(r'[+\s]*allow\s*=.*repo-settings', line) for line in re.split(r'[\r\n]', text))
def raw_config(root):
    path = Path(root) / DIR / 'config.toml'
    return tomllib.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
def config(root):
    """Read the seven keys from current or 0.34 config tables."""
    data = raw_config(root)
    out = {**DEFAULTS, **{key: value for key, value in data.items() if key in DEFAULTS}}
    out['repos'] = [r['name'] if isinstance(r, dict) else r for r in out['repos'] if isinstance(r, (str, dict))
                    and (isinstance(r, str) or isinstance(r.get('name'), str))]
    if isinstance(out['prioritisation'], dict):
        out['prioritisation'] = out['prioritisation'].get('framework', DEFAULTS['prioritisation'])
    if isinstance(out['tracker'], dict):
        out['tracker'] = DEFAULTS['tracker']
    if isinstance(out['telemetry'], dict):
        out['telemetry'] = out['telemetry'].get('mode', 'on') not in ('off', 'false')
    out['models'] = {k: v for k, v in out['models'].items() if isinstance(v, str) and len(v.split()) > 1} if isinstance(out['models'], dict) else {}
    out['allow'] = [name for name in out['allow'] if isinstance(name, str)] if isinstance(out['allow'], list) else []
    if 'repo-settings' in out['allow'] and not owner_set((Path(root) / DIR / 'config.toml').read_text(encoding='utf-8')):
        out['allow'] = [name for name in out['allow'] if name != 'repo-settings']
    merge = data.get('merge') if isinstance(data.get('merge'), dict) else {}
    if not data.get('owner_paths'):
        out['owner_paths'] = [p for key in ('owner_paths', 'never_auto_paths') for p in merge.get(key, []) if isinstance(p, str)]
    return out

def retired(root):
    """Top-level keys and tables 1.0 does not read, and the 0.34 table shapes it rewrites."""
    data = raw_config(root)
    shapes = [key for key in DEFAULTS if isinstance(data.get(key), dict) and key != 'models'
              or key == 'repos' and any(isinstance(r, dict) for r in data.get('repos', []))]
    return sorted(set(data) - set(DEFAULTS)) + sorted(f'{key} (0.34 shape)' for key in shapes)

def _toml(value):  # a bool, string or number is the same in JSON
    if isinstance(value, list):
        return '[' + ', '.join(_toml(item) for item in value) + ']'
    if isinstance(value, dict):
        return '{' + ', '.join(f'{json.dumps(k)} = {_toml(v)}' for k, v in value.items()) + '}'
    return json.dumps(value)
def config_text(data):
    return ''.join(f'{key} = {_toml(data.get(key, DEFAULTS[key]))}\n' for key in DEFAULTS if key not in ('models', 'allow') or data.get(key))
def write_config(root, data):
    atomic_write(Path(root) / DIR / 'config.toml', config_text(data), root)
def set_config(root, key, value):
    if key not in DEFAULTS:
        raise ValueError(f'unknown key {key}; the keys are {", ".join(DEFAULTS)}')
    data = config(root)
    if isinstance(DEFAULTS[key], list):
        value = [item.strip() for item in value.split(',') if item.strip()]
    elif isinstance(DEFAULTS[key], bool):
        value = value.lower() in ('1', 'true', 'on', 'yes')
    elif isinstance(DEFAULTS[key], dict):  # models: "<role>[ <tier>]=<model> <effort>, ..."
        value = {k.strip(): v.strip() for k, _, v in (part.partition('=') for part in value.split(',')) if k.strip() and len(v.split()) > 1}
    require(key != 'allow' or 'repo-settings' not in value or 'repo-settings' in data[key], SETTINGS)
    require(key != 'allow' or 'require-approval' not in data[key] or 'require-approval' in value, 'Remove require-approval by hand in .wuwei/config.toml.')
    data[key] = value
    write_config(root, data)
    return data
def _digest(row):
    body = {key: value for key, value in row.items() if key != 'hash'}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
def state_branch():
    """The state branch: WUWEI_STATE_BRANCH, or wuwei/state."""
    if not re.fullmatch(r'wuwei/state(-(?!-)(?!.*\.\.)[A-Za-z0-9._-]+)?', name := os.environ.get('WUWEI_STATE_BRANCH') or 'wuwei/state'):
        raise RuntimeError(f'WUWEI_STATE_BRANCH={name!r} refused: only wuwei/state or wuwei/state-<name> (letters, digits, . _ -, no leading dash, '
                           'no ..), and git cannot hold wuwei/state and wuwei/state/<x> together')
    return name

def clone(root):
    """Each clone appends to a separate ledger file so concurrent syncs preserve both histories."""
    if (path := _cached(root, 'clone', '')) is None:  # the id names the ledger file: never read through a link
        raise OSError(f'{Path(root) / DIR / "cache"} or its clone entry is a link; remove the link so WUWEI can record')
    if not path.is_file() or not path.read_text(encoding='utf-8').strip().isalnum():  # a planted ../ is replaced, never followed
        atomic_write(path, os.urandom(4).hex() + '\n', root)
    return path.read_text(encoding='utf-8').strip()
def _ledgers(root):
    """The 0.34-era single file, then one file per clone."""
    base = Path(root) / DIR
    return [path for path in (base / 'ledger.jsonl', *sorted((base / 'ledger').glob('*.jsonl'))) if path.is_file()]
def _parse(text):
    """The well-formed rows: JSON objects whose ts and kind, where present, are strings and data an object."""
    rows, decode, malformed = [], json.JSONDecoder().decode, contextlib.suppress(ValueError)
    for line in text.splitlines():
        with malformed:
            row = decode(line)
            if isinstance(row, dict) and isinstance(row.get('ts', ''), str) and isinstance(row.get('kind', ''), str) and (
                    isinstance(row.get('data', {}), dict) and isinstance(row.get('host', ''), str)):
                rows.append(row)
    return rows
def ledger(root):
    """Every ledger row from every file, oldest first. A malformed row is skipped; verify() reports it."""
    rows = []
    for path in _ledgers(root):
        with reading(path):
            rows += _parse(path.read_text(encoding='utf-8'))
    return sorted(rows, key=lambda row: row.get('ts', ''))

@contextlib.contextmanager
def _locked(handle, wait=True, shared=False):
    if os.name != 'nt':
        fcntl.flock(handle, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | (0 if wait else fcntl.LOCK_NB))  # released when the handle closes
        yield
        return
    for _ in range(3 if wait else 1):  # one byte far past the rows, so readers never block; each try waits up to 10 seconds
        os.lseek(handle.fileno(), 1 << 40, os.SEEK_SET)
        with contextlib.suppress(OSError):
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK if wait else msvcrt.LK_NBLCK, 1)
            break
    else:
        raise OSError(f'{handle.name} stayed locked; retry once the other WUWEI process ends')
    try:
        yield
    finally:
        handle.flush()
        os.lseek(handle.fileno(), 1 << 40, os.SEEK_SET)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)

def take(root, path, to=None):
    """Remove or move path as one caller's claim, under the ledger lock: racing Windows handles can both succeed."""
    ledger = Path(root) / DIR / 'ledger' / f'{clone(root)}.jsonl'
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with open(ledger, 'a+', encoding='utf-8', newline='') as handle, _locked(handle):
        os.replace(path, to) if to is not None else Path(path).unlink()

CALLER = ContextVar('caller', default=None)
def caller():
    if current := CALLER.get():
        return current
    if 'OPENCODE_SESSION_ID' in os.environ or os.getenv('OPENCODE') == '1':
        session = os.getenv('OPENCODE_SESSION_ID', '')
        return 'opencode', session if re.fullmatch(r'[\w-]+', session, re.A) else None
    native = [(host, os.environ[key]) for host, key in (('claude', 'CLAUDE_CODE_SESSION_ID'), ('codex', 'CODEX_THREAD_ID')) if os.getenv(key)]
    return ('unknown', None) if len(native) > 1 else native[0] if native else ('cli', None)
@contextlib.contextmanager
def calling(identity):
    token = CALLER.set(identity)
    try:
        yield
    finally:
        CALLER.reset(token)
NATIVE = ('claude', 'codex')
def event_caller(payload, event=None):
    session = payload.get('session_id')
    if not isinstance(session, str) or not session.strip():
        return 'unknown', None
    path = Path(str(payload.get('transcript_path')))
    turn, agent = payload.get('turn_id'), payload.get('agent_id')
    codex = isinstance(turn, str) and turn.strip() or isinstance(agent, str) and agent.startswith('/root/') or path.is_relative_to(SESSIONS)
    if not path.is_relative_to(PROJECTS):
        codex = codex or session == os.getenv('CODEX_THREAD_ID') or event == 'SessionStart' and (
            payload.get('transcript_path', '') is None or os.getenv('CODEX_HOME') and path.is_relative_to(Path(os.environ['CODEX_HOME']) / 'sessions'))
    codex = codex or payload.get('tool_name') in ('apply_patch', 'spawn_agent', 'collaborationspawn_agent', 'request_user_input')
    return ('codex' if codex else 'claude'), session
def session_key(payload=None):
    host, session = CALLER.get() or (event_caller(payload) if payload else caller())
    return f'{host}-{session}' if session else None
def hook_stamp():
    return 'hook-session-' + _digest({'session': key}) if (key := session_key()) else 'hook-seen'
def identity(row):
    host, session = row.get('host'), row.get('session')
    if 'host' not in row or host == 'cli':
        session = row.get('data', {}).get('session')
    return host, session if isinstance(session, str) else None
def masked(root):
    host, session = caller()
    return host, session.replace(c, '***') if session and (c := canary(root)) else session
def compatible(host):
    return NATIVE if host is None else (host,)
def owns(root, row):
    host, session = identity(row)
    current, key = masked(root)
    return bool(key) and session == key and current in compatible(host)
def delivery_key():
    host, session = caller()
    return host + '.' + re.sub(r'[^\w-]', '', session)
def native_hosts(root, session):
    """Only a sole native claimant can take an untagged delivery."""
    hosts = {r['host'] for r in ledger(root) if r.get('host') in NATIVE and r.get('session') == session}
    host, current = caller()
    if current == session and host in NATIVE:
        hosts.add(host)
    if any(p.is_file() for p in PROJECTS.glob(f'*/{session}.jsonl')):
        hosts.add('claude')
    if any(p.is_file() for p in SESSIONS.glob(f'*/*/*/rollout-*-{session}.jsonl')):
        hosts.add('codex')
    return hosts

def tag_approvals(rows):
    approved = set()
    for row in rows:
        d = row.get('data', {})
        if row.get('kind') == 'tag.used':
            approved.difference_update(d.get('questions', [d.get('question')]))
        elif row.get('kind') == 'ruling' and d.get('kind') == 'tag':
            if d.get('interactive') is True and d.get('approved') is True:
                approved.add(d['question'])
            else:
                approved.discard(d['question'])
    return approved

def record(root, kind, data, wait=True):
    """Append one row to this clone's file; each row carries the hash of the one before it there."""
    path = Path(root) / DIR / 'ledger' / f'{clone(root)}.jsonl'
    require(not path.is_symlink() and path.parent.resolve().is_relative_to(Path(root).resolve()), f'Cannot append to {str(path)!r}')
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a+', encoding='utf-8', newline='', opener=lambda p, f: os.open(p, f | getattr(os, 'O_NOFOLLOW', 0))) as handle, _locked(handle, wait=wait):
        handle.seek(0)
        mine = _parse(text := handle.read())
        if kind == 'tag.used' and not set(data['questions']) <= tag_approvals(mine):  # all or none under this clone's append lock
            return None
        if text and not text.endswith('\n'):
            handle.write('\n')
        row = {'v': FORMAT, 'ts': now().isoformat(timespec='seconds'), 'kind': kind, 'data': data,
               'prev': next((r['hash'] for r in reversed(mine) if isinstance(r.get('hash'), str)), GENESIS)}
        row['host'], row['session'] = masked(root)
        if isinstance(data, dict) and isinstance(data.get('session'), str) and (secret := canary(root)):
            row['data'] = dict(data, session=data['session'].replace(secret, '***'))
        row['hash'] = _digest(row)
        handle.write(json.dumps(row, sort_keys=True) + '\n')
    return row

def verify(root):
    """Where a hash chain breaks, as file:line; empty means every ledger file is intact."""
    broken = []
    for path in _ledgers(root):
        prev = GENESIS
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            try:
                row = json.loads(line)
                ok = row['prev'] == prev and row['hash'] == _digest(row)
                prev = row['hash']
            except (ValueError, KeyError, TypeError):
                ok = False
            if not ok:
                broken.append(f'{path.relative_to(Path(root) / DIR).as_posix()}:{number}')
    return broken
def rows(root, kind, day=None):
    return [row for row in ledger(root) if row.get('kind') == kind and (day is None or day_of(row.get('ts')) == day)]
def _batch(tid):  # rows whose tool ID is missing, blank or not text belong to no batch
    return tid if isinstance(tid, str) and tid.strip() else None
def settler(book):
    """Read the ledger once; the result says whether an answer is recorded, or a newer one is. A question of a batch dates from the
    batch's first receipt that holds it or holds none, or from its prompt: two hosts may give unrelated questions one tool ID. Rows
    without a tool ID have no date, and an empty answer replaces none."""
    first, newest, told = {}, {}, {}
    def key(q):
        return tuple(q.casefold().split())
    def date(tid, q, other):
        return min(first.get((tid, q), other), first.get((tid, None), other))
    for i, row in enumerate(book):
        kind, d = row.get('kind'), row.get('data') or {}
        tid = _batch(kind == 'prompt' and d.get('url') or d.get('id'))
        said = d['answers'] if isinstance(d.get('answers'), dict) else {}
        if kind in ('answer.pending', 'answer.unconfirmed') and tid:
            asked = d['questions'] if isinstance(d.get('questions'), list) else []
            for q in {key(q) for q in (*asked, *said) if isinstance(q, str)} or {None}:
                first.setdefault((tid, q), i)
        elif kind == 'prompt':
            given = {q: a for q, a in said.items() if str(a)}  # as a ruling reads it
            told.setdefault(tid, []).append((identity(row), given))
            newest |= {q: max(newest.get(q, 0), date(tid, q, i)) for q in map(key, given)}
    return lambda who, tid, q, a: date(tid, key(q), len(book)) < newest.get(key(q), 0) or any(
        by == who or q in given and given[q] == a for by, given in tid and told.get(tid) or ())
def active(book):  # Any ledger entry renews a session for a day, including overnight.
    since = (now() - datetime.timedelta(hours=24)).isoformat(timespec='seconds')
    return {who for r in book if r.get('ts', '') >= since and (who := identity(r))[1]}

def answers(root, days=7, personal=False, book=None):
    """Return recent answers by normalized question and context lines with pending and unconfirmed answers first."""
    found, left, done, refused, book = {}, [], set(), [], ledger(root) if book is None else book
    settled, private = settler(book), active(book) if personal else set()
    since = (now() - datetime.timedelta(days=days)).isoformat(timespec='seconds')
    for row in reversed(book):
        kind, d, ts = row.get('kind'), row.get('data') or {}, row.get('ts', '')
        if ts < since or kind not in ('answer.pending', 'answer.unconfirmed', 'prompt') or private and identity(row) in private and not owns(root, row):
            continue
        who, tid, given = identity(row), _batch(d.get('id')), d['answers'] if isinstance(d.get('answers'), dict) else {}
        found = {' '.join(q.casefold().split()): (ts, q, str(a)) for q, a in given.items() if a and kind == 'prompt'} | found  # a ruling repeats its prompt row
        questions = [q for q in d['questions'] if isinstance(q, str)] if isinstance(d.get('questions'), list) else []
        if kind == 'answer.unconfirmed':
            refused += [(tid, q, given.get(q)) for q in questions]
            asked, who = questions, None  # a partial prompt from this session leaves its refused questions open
        else:
            if tid and (*who, tid) in done:
                continue
            done.add((*who, tid))
            if kind == 'prompt':
                continue
            asked = ([q for q, a in given.items() if (tid, q, a) not in refused] if given else
                     [q for q in questions if not any(t == tid and name == q for t, name, _ in refused)])
            if not asked and (given or questions):
                continue
        still = [q for q in asked if not settled(who, tid, q, given.get(q))]
        if asked and not still:
            continue
        left.append(f'{ts[:10]} unrecorded, ask again: {still or d.get("questions")!s:.100} ({d.get("reason", "pending")!s:.100})')
    said = left + [f'{ts:.10} {q:.120} -> {a:.120}' for ts, q, a in sorted(found.values(), reverse=True)]
    return found, [' '.join(n.split()) for n in said]  # a line break in a question or answer adds no line

def trace(root, row):
    path = Path(root) / DIR / 'traces.jsonl'
    with contextlib.suppress(OSError, RuntimeError), (_parent(root, path) if os.mkdir in os.supports_dir_fd else contextlib.nullcontext()) as folder:
        if folder is None:
            path.parent.mkdir(exist_ok=True)
            if path.parent.resolve() != Path(root).resolve() / DIR or path.is_symlink():
                return
        opener = None if folder is None else lambda p, f: os.open(path.name, f | os.O_NOFOLLOW | os.O_NONBLOCK, 0o666, dir_fd=folder)
        with open(path, 'a', encoding='utf-8', opener=opener) as handle:
            if stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                handle.write(json.dumps({'ts': now().isoformat(timespec='seconds'), **row}, sort_keys=True) + '\n')
def traces(root, day=None):
    path = Path(root) / DIR / 'traces.jsonl'
    return [row for row in _parse(path.read_text(encoding='utf-8') if path.is_file() else '') if day is None or day_of(row.get('ts')) == day]
def _cached(root, name, suffix='.json'):
    """The entry for name, or None when the name or a link would leave the workspace's own .wuwei/cache."""
    folder = Path(root) / DIR / 'cache'
    path = folder / f'{name}{suffix}'
    with contextlib.suppress(OSError, RuntimeError):  # a link loop: RuntimeError before Python 3.13, unresolved after
        same = folder.resolve() == Path(root).resolve() / DIR / 'cache' and not folder.is_symlink()  # resolve sees a junction
        if same and path.parent == folder and not path.is_symlink():
            return path
def cache_get(root, name, max_age):
    with contextlib.suppress(OSError, ValueError):
        if (path := _cached(root, name)) and path.is_file() and now().timestamp() - path.stat().st_mtime <= max_age:
            return read_json(path)
@contextlib.contextmanager
def reading(path):  # names the file whose content the block cannot use
    try:
        yield
    except (ValueError, AttributeError, TypeError, RecursionError) as exc:
        raise ValueError(f'Cannot read {str(path)!r}: {exc}') from exc
def read_json(path):  # None for a file that is missing or not JSON, including one nested past the parser's depth
    with contextlib.suppress(OSError, ValueError, RecursionError):
        return json.loads(Path(path).read_text(encoding='utf-8'))

def cache_prune(root, max_age, *patterns):
    for path in (p for pattern in patterns for p in (Path(root) / DIR / 'cache').glob(f'{pattern}.json')):
        with contextlib.suppress(OSError):  # only a regular file that is itself the entry for its name: never a link or a path out
            if path.stem.startswith('checkpoint-') and path.stem == f'checkpoint-{local_day()}':
                continue  # a local day can last longer than 24 hours
            if _cached(root, path.stem) == path and path.is_file() and now().timestamp() - path.stat().st_mtime > max_age:
                path.unlink()
def cache_put(root, name, value):
    if path := _cached(root, name):  # a name or link leaving the cache is never written
        atomic_write(path, json.dumps(value), root)
    return value
