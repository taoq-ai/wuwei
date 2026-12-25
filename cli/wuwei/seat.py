"""OpenCode seat profile, completion and planner publication."""
import contextlib
import hashlib
import io
import json
import os
import re
import secrets
import select
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

from wuwei import agents, board, gh, guards, hook, plan, verdict, ws
from wuwei.ws import require

ROLES = ('builder', *('sentinel-' + gate for gate in verdict.GATES))
TOOLS = {'Read': 'read', 'Glob': 'glob', 'Grep': 'grep', 'Bash': 'shell'}


def profile(plugin, role, model=None, effort=None):
    """Render the primary and its permissions for the box launcher."""
    builder = role == 'builder'
    require(role in ROLES, 'unknown seat role')
    grants = agents.grants(plugin).get(role)
    expected = [*TOOLS, 'Write'] + (['Edit'] if builder else [])
    require(isinstance(grants, list) and len(grants) == len(expected) and all(tool in grants for tool in expected), 'unsupported seat grants')

    allow = [(tool, '*') for tool in TOOLS.values()]
    if not builder:
        allow += [('external_directory', '/tmp/work'), ('external_directory', '/tmp/work/*')]
    rules = [{'action': '*', 'resource': '*', 'effect': 'deny'}] + [
        {'action': action, 'resource': resource, 'effect': 'allow'} for action, resource in allow]

    body = agents.charter(plugin, role)

    def replace(start, end, instruction):
        nonlocal body
        first = body.index(start)
        body = body[:first] + instruction + body[body.index(end, first) + len(end):]

    replace('## Report', '\n\n# ', 'Use the supplied plan extract, standards and review data. Write via shell.\n\n# ')
    body = body.replace('`wuwei plan show <id>`', 'the supplied plan extract')
    if builder:
        replace('7. Commit and push', '\n\n', '7. Commit locally after each green step. Never push or publish.\n\n')
        replace('Push the branch,', '\n`_common.md` Report.', 'Report the local head, checks and residual risk.')
    else:
        replace('This is the one verdict path', 'its `Verdict file:` line.', 'Return one final text verdict in this format. Do not write a verdict file.')
    agent = {'mode': 'primary', 'description': role, 'permissions': rules, 'system': body}
    config = {'default_agent': role, 'permissions': rules, 'agents': {role: agent}}
    if model is not None:
        limits = {'capabilities': {'tools': True}, 'limit': {'context': 100000, 'output': 8000},
                  'variants': [{'id': effort, 'body': {'reasoning_effort': effort}}]}
        provider = {'package': '@opencode/ai/providers/openai-compatible', 'models': {model: limits},
                    'settings': {'baseURL': 'http://127.0.0.1:8123/v1', 'apiKey': 'the-relay-holds-the-key'}}
        config.update(model='box/' + model, providers={'box': provider}, update='disable', share='disabled', snapshots=False,
                      formatter=False, lsp=False, plugins=['-opencode.provider.ollama', '-opencode.provider.lmstudio', '-opencode.provider.vllm'],
                      policies=[{'action': 'plugin.use', 'resource': '*', 'effect': 'deny'}])
    return config


def result(stdout: bytes, digest: str, exit_code: int) -> str:
    """Verify bounded live stdout against the host's final answer before masking."""
    def name(value):
        require(str.strip(value) and value.encode())
        return value

    session = message = None
    messages, parts, calls = set(), set(), set()
    stopped = False
    try:
        require(type(exit_code) is int and exit_code == 0 and isinstance(stdout, bytes))
        for line in io.BytesIO(stdout):
            require(len(line) <= 1024 * 1024 and line.endswith(b'\n'))
            event = json.loads(line.decode(), object_pairs_hook=lambda pairs: ws.unique(pairs), parse_constant=lambda _: require(False))
            kind, sid = event['type'], event['sessionID']
            require(name(sid) and session in (None, sid) and 'error' not in event)
            session = sid
            if kind == 'background_wait':
                jobs = event['jobs']
                require('part' not in event and all(job['kind'] == 'shell' for job in jobs))
                require(len({name(job['id']) for job in jobs}) == len(jobs) > 0)
                stopped = False
                continue
            part = event['part']
            mid, pid = part['messageID'], part['partID' if kind == 'tool_use' else 'id']
            require(part['sessionID'] == sid and 'error' not in part)
            require(name(pid) and pid not in parts)
            parts.add(pid)
            require(part['type'] == ('tool' if kind == 'tool_use' else kind.replace('_', '-')))
            if kind == 'step_start':
                require(message is None and name(mid) and mid not in messages)
                messages.add(mid)
                message, text, tools, stopped = mid, [], False, False
                continue
            require(message is not None and mid == message)
            if kind in ('text', 'reasoning'):
                chunk = part['text'].encode()
                if kind == 'text':
                    text.append(chunk)
            elif kind == 'tool_use':
                tool, state = part['tool'], part['state']
                require(tool in ('shell', 'read', 'glob', 'grep') and state['status'] == 'completed' and 'error' not in state)
                call = part['id']
                require(name(call) and (mid, call) not in calls)
                calls.add((mid, call))
                state['output'].encode()
                meta = state.get('metadata', {}).get('metadata', {})
                require(type(meta.get('truncated', False)) is bool)
                tools = True
                if tool == 'shell':
                    if meta['status'] == 'running':
                        require(name(meta['shellID']) and meta.get('exit') is None)
                    else:
                        require(meta['status'] == 'completed' and type(meta['exit']) is int and 0 <= meta['exit'] <= 255)
            else:
                require(kind == 'step_finish' and part['reason'] == ('tool-calls' if tools else 'stop'))
                stopped, message = not tools, None
        require(stopped)
        content = b''.join(text)
        answer = content.decode()
        # Waits only report changes in pending jobs, and can print inside the turn they follow.
        # The host digest rules out an earlier stop.
        require(answer.strip() and hashlib.sha256(content).hexdigest() == digest)
        return answer
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise ValueError('invalid seat result') from None


def paths(item, role, head):
    stem = f'{ws.DIR}/verdicts/{item}/{role.removeprefix("sentinel-")}-{head[:7]}'
    for n in range(1, 999):
        yield stem + (f'-{n}' if n > 1 else '') + '.md'


def publish(root, admitted, text):
    """Return one masked problem or None after attesting the admitted job."""
    try:
        role, item, rel = admitted['role'], admitted['item'], admitted['path']
        gate = role.removeprefix('sentinel-')
        if role != 'sentinel-' + gate or gate not in verdict.GATES or not admitted['agent']:
            return 'expected a primary gate job'
        if not re.fullmatch(r'[\w.-]+', item) or item in ('.', '..') or not admitted['acceptance']:
            return 'invalid item or missing acceptance'
        headers = re.findall(r'^(Verdict|Gate|Item|PR|Head|Confidence|Breaking|Trust|Supersedes):', text, re.MULTILINE)
        if again := next((h for h in headers if headers.count(h) > 1), None):
            return f'duplicate {again}: line'
        if re.search(r'^[ \t]*Verdict file:', text, re.MULTILINE | re.IGNORECASE):
            return 'verdict file directive'
        if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]|\r(?!\n)', text):
            return 'control character in verdict'  # evidence prints header values to a terminal
        canary = ws.canary(root)
        if guards.mask(text, canary) != text:
            return 'unmasked verdict'
        body = text.encode()

        def save(parsed, probes):
            if any(parsed[k] != admitted[k] for k in ('repo', 'pr', 'head')):
                return 'repository, PR or head differs from admission'
            if hook.missing_quotes(root, item, probes, admitted['acceptance']):
                return 'missing acceptance quote under Probes'
            prior = set()
            for path in paths(item, role, admitted['head']):
                if rel == path:
                    break
                prior.add(Path(path).name)
            else:
                return 'unexpected verdict path'
            if any(r['data'].get('path') == rel for r in ws.rows(root, 'attest')):
                return 'path already attested'
            ws.publish(root, Path(root) / rel, body, prior)

        problem = hook._finish(root, {'agent_id': admitted['agent']}, role, item, 'opencode', rel, body, lambda: 'a fresh job', save, canary=canary)
        if problem:
            return ' '.join(guards.mask(problem, canary).splitlines()[:2])[:300]
    except FileExistsError:
        return 'verdict path already occupied'
    except OSError:
        return 'cannot safely write or read back verdict'
    except (KeyError, TypeError, ValueError, AttributeError):
        return 'verdict target, acceptance or path differs from admission'


def branch(root, ref):
    return guards._git(root, 'check-ref-format', '--branch', ref, failed=None) == ref


def target(root, repo, role, item, ref, head):
    if role == 'builder':
        require(ref == item.lower() and branch(root, ref), 'wrong builder branch')
        default = gh.default_branch(repo)
        require(default != 'null' and branch(root, default) and ref != default, 'invalid or default destination')
        refs = gh.run(['api', f'repos/{repo}/git/matching-refs/heads/{quote(ref, safe="/")}'])
        dest = 'refs/heads/' + ref
        require(isinstance(refs, list) and all(r['ref'].startswith(dest) for r in refs), 'unreadable target')
        require(not any(r['ref'].startswith(dest + '/') for r in refs), 'branch has a child ref')
        tips = [r['object']['sha'] for r in refs if r['ref'] == dest]
        base = tips[0] if tips else gh.run(['api', f'repos/{repo}/git/ref/heads/{quote(default, safe="/")}'])['object']['sha']
        require(len(tips) <= 1 and base == head, 'wrong builder head')
        return {'base': base, 'tip': base if tips else None, 'pr': None}
    prs = [p for p in gh.open_prs(repo) if p['headRefName'] == ref and item.lower() in board.names(root, p, repo)]
    require(len(prs) == 1, 'expected one item pull request on this branch')
    pr = prs[0]
    require(pr['state'] == 'OPEN' and type(pr['number']) is int and pr['number'] > 0, 'unreadable target pull request')
    require(pr['headRefOid'] == head and re.fullmatch('[a-f0-9]{40}', pr['baseRefOid']), 'wrong pull request head or base')
    require(pr['headRepository'] == repo, 'wrong head repository')
    base = gh.compare(repo, pr['baseRefOid'], head)['merge_base_commit']['sha']
    require(re.fullmatch('[a-f0-9]{40}', base), 'unreadable target base')
    return {'base': base, 'tip': head, 'pr': pr['number']}


def admit(root, stamp, role, item, repo, ref, head, model, effort, brief):
    require(root == Path.cwd(), 'start at the workspace root')
    body = hook.read_brief(root, brief)
    require(hashlib.sha256(body).hexdigest() == stamp.get('brief'), 'seat brief changed')
    text = body.decode()
    lines = [line.strip() for line in text.splitlines()]
    require(role in ROLES and [s for s in lines if s.startswith('Role:')] == ['Role: ' + role], 'wrong seat role')
    require(role == 'builder' or re.fullmatch(r'[\w.-]+', item) and item not in ('.', '..') and len(item.encode()) <= 255, 'invalid gate item')
    require([s for s in lines if s.startswith('Item:')] == ['Item: ' + item], 'wrong brief item')

    def check():
        if problem := hook.launch_problem(root, {}, {'subagent_type': role, 'prompt': text}):
            raise ValueError(problem['reason'])

    for held in board.running(root):
        if held.get('item') == item and re.fullmatch('[a-f0-9]{32}', held['agent']) and (folder(root, held['agent']) / 'lock').is_file():
            with ws.calling(ws.identity(held)), plan.lock(root), contextlib.suppress(ValueError):
                state(root, held['agent'])
    check()
    assigned = plan.find(root, item, strict=True)
    require(assigned and assigned['id'] == item and assigned.get('status') == 'open', 'expected an open plan item')
    repository(root, repo, assigned)
    require(re.fullmatch('[a-f0-9]{40}', head), 'expected a full head')
    try:
        resolved = target(root, repo, role, item, ref, head)
    except (gh.GhError, KeyError, TypeError, AttributeError):
        raise ValueError('unreadable GitHub target') from None
    with plan.lock(root) as rows:
        require(assigned in rows, 'plan item changed')
        check()
        if role != 'builder':
            require(plan.acceptance(assigned), 'missing gate acceptance')
            resolved['path'] = next((p for p in paths(item, role, head) if not os.path.lexists(root / p)), None)
            require(resolved['path'], 'no free verdict path')
        data = dict(workspace=str(root), call=stamp['id'], argv=stamp['argv'], brief=stamp['brief'], agent=secrets.token_hex(16),
                    deadline=ws.now().timestamp() + board.STALE_HOURS * 3600, role=role, item=item, repo=repo, ref=ref, head=head, model=model,
                    effort=effort, acceptance=plan.acceptance(assigned), plan=ws._digest(assigned), **resolved)
        data['box'], models = qualification()
        raw = json.dumps([ws.caller(), data, assigned, text], ensure_ascii=False)
        require(guards.mask(raw, ws.canary(root)) == raw, 'secret in admission')
        require([model, effort] in models, 'unsupported seat model or effort')
        data['inputs'] = ws._digest(inputs(root, data, assigned))
        return ws.record(root, 'seat.admitted', data), body


def bounded(path, limit=1_000_000):
    require(path.is_file() and path.resolve() == path and not path.stat().st_mode & 0o022)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), 'rb') as stream:
        require(len(raw := stream.read(limit + 1)) <= limit and os.path.samestat(path.lstat(), os.fstat(stream.fileno())))
        return raw


def qualification():
    folder = Path(os.getenv('WUWEI_BOX', ''))
    part = 'WUWEI_BOX'
    try:
        require(sys.platform == 'linux' and folder.resolve() == folder and not folder.stat().st_mode & 0o022)
        part = 'qualified.json'
        pins = json.loads(bounded(folder / part, 4096).decode(), object_pairs_hook=ws.unique)
        require(isinstance(pins, dict) and set(pins) == {'box', 'profile'})
        for part in ('box', 'profile.json'):
            path = folder / part
            require(part != 'box' or os.access(path, os.X_OK))
            raw = bounded(path)
            require(hashlib.sha256(raw).hexdigest() == pins[part.split('.')[0]])
        models = json.loads(raw.decode(), object_pairs_hook=ws.unique)['models']
        require(isinstance(models, dict) and models and all(re.fullmatch(r'box/[a-zA-Z0-9._/-]{1,200}#[a-zA-Z0-9_-]{1,40}', key)
                and key[4:].split('#') == value for key, value in models.items()))
        return dict(pins, folder=str(folder)), models.values()
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        state = 'missing' if not folder.is_absolute() or not os.path.lexists(folder if part == 'WUWEI_BOX' else folder / part) else 'stale'
        raise ValueError(f'seat box {state} {part}, rerun qualify.py on the installation') from None


def repository(root, repo, assigned):
    require(assigned and repo == assigned.get('repo') and repo in ws.config(root)['repos']
            and re.fullmatch(r'[\w.-]+/[\w.-]+', repo, re.ASCII) and not {'.', '..'}.intersection(repo.split('/')), 'wrong item repository')


def inputs(root, data, assigned):
    repository(root, data['repo'], assigned)
    return {'config/opencode/opencode.json': profile(ws.PLUGIN, data['role'], data['model'], data['effort']),
            'input/data/assignment.json': dict(plan=assigned, base=data['base'], head=data['head'], ref=data['ref'])}


LIMIT = 1800


def run(root, jobs, admission, brief):
    """In one dedicated Linux worker, return verified, unmasked text to join or raise. Never publish."""
    import ctypes
    data = admission['data']
    book = ws.ledger(root)
    job, role, head = data.get('agent'), data.get('role'), data.get('head')
    require(sys.platform == 'linux' and isinstance(job, str) and re.fullmatch('[a-f0-9]{32}', job)
            and admission.get('host') == 'opencode' and data.get('workspace') == str(root)
            and type(data.get('deadline')) is float and 0 <= data['deadline'] < 1e11
            and admission.get('kind') == 'seat.admitted' and admission in book and admission.get('hash') == ws._digest(admission), 'invalid seat admission')
    require(not any(r['data'].get('agent') == job for r in book if r.get('kind') in
                    ('seat.started', 'seat.stopped', 'seat.unconfirmed')), 'used seat')
    terminal = {'agent': job, 'role': role}
    try:
        (jobs / ('.' + job)).mkdir(mode=0o700)
    except FileExistsError:
        raise ValueError('used seat') from None
    except OSError:
        with ws.calling(ws.identity(admission)):
            ws.record(root, 'seat.unconfirmed', terminal)
        raise ValueError('seat failed to claim job') from None
    end = time.monotonic() + min(LIMIT, data['deadline'] - time.time())
    remaining = 16 << 20
    stopped = interrupted = False

    def stop(*_):
        nonlocal interrupted
        interrupted = True

    def check():
        require(not interrupted and time.monotonic() < end)

    def call(args, ready=b''):
        nonlocal remaining
        pins, models = qualification()
        require(pins == data['box'] and [data['model'], data['effort']] in models)
        check()
        pending = memoryview(brief) if ready else None
        output = bytearray()
        line = 0
        env = {'PATH': '/usr/bin:/bin', 'HOME': str(ws.PROJECTS.parents[1]), 'XDG_RUNTIME_DIR': f'/run/user/{os.getuid()}'}
        with subprocess.Popen([Path(pins['folder']) / 'box', *args], cwd=jobs, env=env, start_new_session=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0) as child:
            readers = [child.stdout, child.stderr]
            try:
                if not ready:
                    child.stdin.close()
                while readers or not os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT):
                    check()
                    if ready and output == ready:
                        with contextlib.suppress(BlockingIOError):
                            ws.record(root, 'seat.started', event, wait=False)
                            output.clear()
                            ready = b''
                    read, write, _ = select.select(readers, [child.stdin] if pending and not ready else [], [], .02)
                    check()
                    for pipe in read:
                        chunk = pipe.read(65536)
                        if not chunk:
                            require(pipe != child.stdout or not (ready or pending))
                            readers.remove(pipe)
                            continue
                        remaining -= len(chunk)
                        require(remaining >= 0)
                        if pipe == child.stdout:
                            require(ready or not pending)
                            first, separator, last = chunk.partition(b'\n')
                            require(line + len(first) + len(separator) <= 1 << 20)
                            line = len(last.rsplit(b'\n', 1)[-1]) if separator else line + len(chunk)
                            output.extend(chunk)
                            if ready:
                                require(ready.startswith(output))
                    if write:
                        pending = pending[child.stdin.write(pending[:select.PIPE_BUF]):]
                        if not pending:
                            child.stdin.close()
            finally:
                # WNOWAIT keeps the group ID ours until the last signal, even after early exit.
                os.killpg(child.pid, signal.SIGTERM)
                until = time.monotonic() + .2
                while time.monotonic() < until and not os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT):
                    time.sleep(.01)
                os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
                with contextlib.suppress(ChildProcessError):
                    while True:
                        os.waitpid(-child.pid, 0)
            require(code == 0)
            return bytes(output)

    previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)}
    mask = os.umask(0o077)
    with ws.calling(ws.identity(admission)):
        try:
            require(signal.getsignal(signal.SIGCHLD) != signal.SIG_IGN)
            require(ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) == 0)  # PR_SET_CHILD_SUBREAPER
            require(0 < len(brief) <= hook.BRIEF_LIMIT and hashlib.sha256(brief).hexdigest() == data['brief'])
            require(all(isinstance(data[k], str) and re.fullmatch('[a-f0-9]{40}', data[k]) for k in ('base', 'head')))
            event = dict(agent=job, role=role, item=data['item'], head=head, model=data['model'], effort=data['effort'], box='seat-' + job)
            files = inputs(root, data, plan.find(root, data['item'], strict=True))
            require(ws._digest(files) == data['inputs'])
            path = jobs / job
            require(not os.path.lexists(path))
            with tempfile.TemporaryDirectory(dir=jobs) as folder:
                for name, value in files.items():
                    target = Path(folder, name)
                    target.parent.mkdir(parents=True)
                    target.write_text(json.dumps(value), encoding='utf-8')
                call(['prepare', job, role, 'https://github.com/' + data['repo'] + '.git', data['base'], head, data['brief'],
                      Path(folder, 'config'), Path(folder, 'input/data')])
                for name in files:
                    require(os.listdir((path / name).parent) == [Path(name).name])
                    require(bounded(path / name) == json.dumps(files[name]).encode())
            require(os.listdir(path / 'config') == ['opencode'])
            require(json.loads(bounded(path / 'meta.json').decode(), object_pairs_hook=ws.unique)
                    == {k: data[k] for k in ('role', 'base', 'head', 'brief')})
            pin = data['box']['profile']
            stdout = call([job, pin, role, head, 'box/' + data['model'] + '#' + data['effort']], f'READY {job} {pin} seat-{job}\n'.encode())
            answer = result(stdout, bounded(path / 'final', 64).decode(), 0)
            check()
            stopped = True
        except (OSError, ValueError, TypeError, KeyError, RuntimeError):
            raise ValueError('seat interrupted' if interrupted else 'seat failed, check the box and retry with a fresh job') from None
        finally:
            try:
                ws.record(root, 'seat.stopped' if stopped else 'seat.unconfirmed', terminal)
            finally:
                os.umask(mask)
                for sig, handler in previous.items():
                    signal.signal(sig, handler)
    require(not interrupted, 'seat interrupted')
    require(time.monotonic() < end, 'seat expired')
    return answer


def folder(root, job):
    require(re.fullmatch('[a-f0-9]{32}', job), 'unknown job')
    path = ws._cached(root, 'seat-' + job, '')
    require(path, 'unsafe seat directory')
    return path


def launch(root, admission, brief):
    job = admission['data']['agent']
    path = folder(root, job)
    path.mkdir(mode=0o700)
    with (path / 'lock').open('x+b') as handle, ws._locked(handle):
        handle.write(brief)
        handle.seek(0)
        fd = handle.fileno()
        script = f'''import sys
sys.path.insert(0, {str(ws.PLUGIN / "cli")!r})
from wuwei import seat
seat.work({job!r}, {fd})'''
        subprocess.Popen([sys.executable, '-I', '-S', '-c', script], env={'WUWEI_BOX': admission['data']['box']['folder']},
                         pass_fds=(fd,), start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return job


def work(job, fd):
    os.umask(0o077)
    root = Path.cwd()
    with os.fdopen(fd, 'r+b') as handle:
        brief = handle.read(hook.BRIEF_LIMIT + 1)
        handle.truncate(0)
        row, = [r for r in ws.rows(root, 'seat.admitted') if r['data'].get('agent') == job]
        path = folder(root, job)
        with ws.calling(ws.identity(row)):
            try:
                stage(root, path, row['data'], run(root, path, row, brief))
            except Exception:
                if not any(r['data'].get('agent') == job for r in ws.rows(root, 'seat.unconfirmed')):
                    ws.record(root, 'seat.unconfirmed', dict(agent=job, role=row['data']['role'], reason='worker failed'))


def stage(root, path, data, answer):
    job = data['agent']
    report = guards.mask(answer, ws.canary(root)).encode()
    body = report
    if data['role'] == 'builder':
        out = path / job / 'out'
        bundle = out / 'work.bundle'
        require(out.resolve() == out and os.listdir(out) == [bundle.name] and bundle.lstat().st_nlink == 1)
        require(body := bounded(bundle, 64 << 20))
        ws.publish(root, path / 'report', report, set())
    candidate = path / 'candidate'
    ws.publish(root, candidate, body, set())
    candidate.chmod(0o400)
    ws.record(root, 'seat.ready', dict(agent=job, admission=ws._digest(data), sha256=hashlib.sha256(body).hexdigest(),
                                        report=hashlib.sha256(report).hexdigest()))


def history(root, job):
    rows = [r for r in ws.ledger(root) if r.get('data', {}).get('agent') == job and r['kind'].startswith('seat.')
            and r['kind'] != 'seat.before' and ws.owns(root, r)]
    require(all(r['hash'] == ws._digest(r) for r in rows), 'invalid job records')
    return {r['kind']: r['data'] for r in rows}


def discard(path):
    for name in ('candidate', 'report'):
        (path / name).unlink(missing_ok=True)


def state(root, job):
    path = folder(root, job)
    book = history(root, job)
    data = book.get('seat.admitted')
    require(data and data['workspace'] == str(root) and root == Path.cwd(), 'unknown job')
    note = dict(agent=job, role=data['role'])
    if 'seat.receipt' in book:
        return book, note
    if not {'seat.ready', 'seat.unconfirmed'}.intersection(book) and ws.now().timestamp() < data['deadline']:
        try:
            with os.fdopen(os.open(path / 'lock', os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), 'rb') as handle, ws._locked(handle, wait=False):
                book = history(root, job)
        except FileNotFoundError:
            pass
        except BlockingIOError:
            raise ValueError('seat running') from None
    require('seat.unconfirmed' not in book, 'failed job')
    if 'seat.ready' not in book or ws.now().timestamp() >= data['deadline']:
        why = 'expired' if ws.now().timestamp() >= data['deadline'] else 'dead'
        if 'seat.started' in book and 'seat.stopped' not in book:
            ws.record(root, 'seat.stopped', note, wait=False)
        ws.record(root, 'seat.unconfirmed', dict(note, reason=why), wait=False)
        discard(path)
        raise ValueError(why)
    require('seat.started' in book and 'seat.stopped' in book, 'failed job')
    return book, note


def join(root, job, stamp):
    path = folder(root, job)
    with plan.lock(root, wait=False):
        require(any(r['hash'] == stamp['before'] and ws.owns(root, r) and r['data']['agent'] == job
                    for r in ws.rows(root, 'seat.before')), 'missing join record')
        book, note = state(root, job)
        if 'seat.receipt' in book:
            if (path / 'pending').exists() and stamp['issued'] > book['seat.receipt']['read']:
                (path / 'pending').unlink()
                discard(path)
                ws.record(root, 'seat.unconfirmed', dict(note, reason='missing callback'), wait=False)
            raise ValueError('used job')
        digest = book['seat.ready']['sha256']
        (path / 'lock').rename(path / 'pending')
        ws.record(root, 'seat.receipt', dict(note, before=stamp['before'], sha256=digest, read=ws.now().timestamp()), wait=False)
        return job + ' ' + digest


def release(root, event):
    slot = ws._digest(dict(token=event.get('token')))
    call = ws._digest(dict(id=event.get('id')))
    before = next((r for r in reversed(ws.rows(root, 'seat.before')) if r['data']['slot'] == slot or
                   r['data']['id'] == call and r['session'] == event.get('sessionID')), None)
    if before:
        with ws.calling(ws.identity(before)):
            confirm(root, event, before)


def confirm(root, event, before):
    proof = before['data']
    job = proof['agent']
    path = folder(root, job)
    with plan.lock(root):
        book = history(root, job)
        receipt = book.get('seat.receipt')
        if not receipt or receipt['before'] != before['hash'] or 'seat.after' in book or not (path / 'pending').exists():
            return
        # Burn this receipt even if the ledger cannot record the callback. Only seat.after authorizes release.
        (path / 'pending').unlink()
    try:
        data = book['seat.admitted']
        require(ws._digest(data) == book['seat.ready']['admission'])
        result = event['result']
        output, meta = result['output'], result['metadata']
        require(before['hash'] == ws._digest(before) and data['workspace'] == str(root) and 'seat.started' in book and 'seat.stopped' in book)
        require(event['kind'] == 'after' and proof['proof'] == hook.join_proof(event, event['token']) and 'seat.unconfirmed' not in book)
        require(event['status'] == meta['status'] == 'completed' and meta['truncated'] is False)
        require(all(type(code) is int and code == 0 for code in (output['exitCode'], meta['exit'])))
        digest = receipt['sha256']
        require(output['output'] in (job + ' ' + digest, job + ' ' + digest + '\n') and digest == book['seat.ready']['sha256'])
        current = target(root, *(data[k] for k in ('repo', 'role', 'item', 'ref', 'head')))
        with plan.lock(root):
            require(proof['issued'] <= receipt['read'] <= ws.now().timestamp() < data['deadline'])
            require(current.items() <= data.items() and qualification()[0] == data['box'])
            require(ws._digest(inputs(root, data, plan.find(root, data['item'], strict=True))) == data['inputs'])
            candidate = path / 'candidate'
            require(candidate.lstat().st_nlink == 1 and not candidate.stat().st_mode & 0o222)
            body = bounded(candidate, 64 << 20)
            require(hashlib.sha256(body).hexdigest() == digest)
            builder = data['role'] == 'builder'
            report = bounded(path / 'report', 16 << 20) if builder else body
            require(hashlib.sha256(report).hexdigest() == book['seat.ready']['report'])
            require(before in ws.rows(root, 'seat.before') and book == history(root, job))
            require(ws.record(root, 'seat.after', receipt, wait=False) in ws.rows(root, 'seat.after'))
            if builder:
                ws.publish(root, path / 'released/work.bundle', body, set())
                ws.record(root, 'seat.released', receipt, wait=False)
            else:
                require(not publish(root, data, body.decode()))
    except Exception:
        with contextlib.suppress(OSError):
            ws.record(root, 'seat.unconfirmed', dict(agent=job, role=receipt['role'], reason='join proof failed'), wait=False)
            discard(path)
    else:
        hook._keep_report(root, dict(agent_id=job), data['role'], report.decode())
