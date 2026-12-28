import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

from test_plan import scores
from wuwei import __main__ as cli, board, hook, plan, ws

pytestmark = pytest.mark.skipif(os.name == 'nt', reason='POSIX session and lock')
LAUNCH = 'wuwei background job.json < brief.md'
LOCK_ERROR = b'job is running or stayed locked, nothing started'
ERROR = 'failed to initialize in-process app-server client: Read-only file system (os error 30)'


def test_background_guard(root):
    def check(command):
        return hook.handle(root, 'PreToolUse', dict(session_id='s', turn_id='t', cwd=str(root), tool_name='Bash',
                                                    tool_input={'command': command}))
    assert not check('wuwei background job.json --item I-1')
    assert not check(LAUNCH)
    assert not ws.rows(root, 'hook.error')
    assert check(LAUNCH + ' && git push --force origin main')['hookSpecificOutput']['permissionDecision'] == 'deny'


@pytest.fixture
def workspace(root, monkeypatch, fake):
    monkeypatch.chdir(root)
    plan.add(root, 'I-1', 'a', 'G-1', 'acme/app', 'light', scores(), promise='Count', acceptance=['returns 2'])
    plan.approve(root, 'Approve')
    monkeypatch.setenv('PATH', f'{root}:{ws.PLUGIN}/bin:' + os.environ['PATH'])
    (root / 'codex').write_text('#!/bin/sh\nexit 1\n')
    (root / 'codex').chmod(0o700)
    return ['wuwei', 'background', 'job.json', '--item', 'I-1']


@pytest.fixture
def prepared(workspace, root):
    subprocess.run(workspace, check=True)
    return root / 'job.json'


def shown(root):
    return board.text(board.compute(root))


def test_background_refused(workspace, root):
    assert subprocess.call(workspace) == 0
    assert plan.find(root, 'I-1')['job'] == str(root / 'job.json')
    assert 'job failed: escalation refused or launch not run' in shown(root)
    assert subprocess.call(['wuwei', 'background', 'job.json', '--bad']) != 0
    assert 'job failed' in shown(root)


def test_background_missing(prepared, root, monkeypatch):
    (root / 'codex').unlink()
    for name in ('dirname', 'python3'):
        (root / name).symlink_to(shutil.which(name))
    monkeypatch.setenv('PATH', f'{root}:{ws.PLUGIN}/bin')
    subprocess.run(['wuwei', 'background', 'job.json'], stdin=subprocess.DEVNULL, check=True)
    finished(prepared)
    assert 'No such file' in shown(root)
    assert 'job failed' in shown(root) and 'codex' in shown(root)


def finished(path):
    with path.open() as handle:
        ws.fcntl.flock(handle, ws.fcntl.LOCK_SH)


LONG = '/' + 'd' * 200 + '/HANDOFF.md'


@pytest.mark.parametrize('action, expected', [
    ("print('/work/HANDOFF.md')", 'completed, handoff /work/HANDOFF.md'),
    (f'sys.exit({ERROR!r})', 'failed: ' + ERROR),
    ("sys.exit('unexpected argument --bad')", 'failed: unexpected argument --bad'),
    ('os.kill(os.getpid(), 9)', 'failed: codex exited -9'),
    ("print('Which branch?')", 'asked a question'),
    ("os.write(1, b'x'*2000000 + b' \\xff?')", 'asked a question'),
    ("os.write(2, b'x'*2000000 + b' bad\\xff\\x1b\\nCANARY ')\nsys.exit(1)", 'failed: bad\ufffd ***'),
    (f"sys.exit('Startup warning. '*45 + {ERROR!r})", ERROR),
    (f"print({LONG!r})", 'completed, handoff ' + LONG),
    ("sys.exit(' '*8189 + 'CANARY')", 'failed: ***'),
    ("sys.exit('CANARY ' + ' '*8186 + 'bad')", 'failed: bad'),
    ("os.write(2, b'warning\\n')\nprint('Last?')", 'asked a question'),
])
def test_background_survives_group(prepared, root, action, expected):
    (root / '.wuwei/canary').write_text('CANARY')
    brief = b"Role: builder\nItem: I-1\n'\" $HOME `touch bad`\n\n"
    (root / 'brief.md').write_bytes(brief)
    for name in ('received', 'go'):
        os.mkfifo(name)
    stub = root / 'codex'
    stub.write_text(f"""#!{sys.executable}
import os, sys
from pathlib import Path
assert sys.argv[1:] == ['exec', '-']
Path('received').write_bytes(sys.stdin.buffer.read())
Path('go').read_bytes()
{action}
""")
    stub.chmod(0o700)
    shell = subprocess.Popen(['sh', '-c', LAUNCH + ' && echo ready && read done'], start_new_session=True,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        assert shell.stdout.readline() == b'ready\n'
        assert Path('received').read_bytes() == brief
        running = shown(root)
    finally:
        os.killpg(shell.pid, signal.SIGKILL)
        shell.wait()
    assert shell.stdout.read(1) == b''
    Path('go').write_bytes(b'go')
    finished(prepared)
    assert 'job running' in running and not (root / 'bad').exists()
    assert expected in shown(root)
    if 'warning' in action and expected == 'asked a question':
        assert 'warning' not in ws.read_json(prepared)['result']['rawOutput']
    if expected == 'asked a question':
        assert ws.read_json(prepared)['result']['rawOutput'].endswith('?')
    assert len(board.job(root, prepared)) <= 212 or LONG in expected


def test_background_lost_lock(prepared, root):
    prepared.write_text(json.dumps(dict(status='running', wuwei=True, pid=os.getpid())))
    assert 'job failed: worker stopped' in shown(root)


def test_background_offline(prepared, root, monkeypatch):
    from wuwei import gh
    def offline(*args):
        raise gh.GhError('offline')
    monkeypatch.setattr(gh, 'open_prs', offline)
    assert 'job failed: escalation refused' in shown(root) and 'unreadable: offline' in shown(root)
    prepared.write_text(json.dumps(dict(status='failed', result=dict(rawOutput='private diagnostic'))))
    assert 'unreadable: offline; job failed [waiting]' in shown(root) and 'private diagnostic' not in shown(root)


def test_background_requires_preparation(prepared, root):
    prepared.write_text('other file')
    assert subprocess.call(['wuwei', 'background', 'job.json'], stdin=subprocess.DEVNULL) != 0
    assert prepared.read_text() == 'other file'


@pytest.mark.parametrize('replacement, expected', [
    (['bad'], 'job state unreadable'),
    (dict(wuwei=True, status='completed'), 'job completed'),
])
def test_background_finished_during_read(root, monkeypatch, replacement, expected):
    reads = iter([dict(status='running', wuwei=True), replacement])
    (root / 'job.json').touch()
    monkeypatch.setattr(ws, 'read_json', lambda path: next(reads))
    assert board.job(root, 'job.json') == expected


def test_background_lock_unreadable(root, monkeypatch):
    (root / 'job.json').write_text(json.dumps(dict(status='running', wuwei=True)))
    def unavailable(*args):
        raise OSError('lock unavailable')
    monkeypatch.setattr(ws.fcntl, 'flock', unavailable)
    assert board.job(root, 'job.json') == 'job state unreadable'


@pytest.mark.parametrize('status, text, expected', [
    ('running', '', 'job running'),
    ('completed', 'See /work/HANDOFF.md', 'job completed, handoff /work/HANDOFF.md'),
    ('failed', 'private diagnostic', 'job failed'),
])
def test_locked_companion_keeps_its_own_status(root, status, text, expected):
    path = root / 'job.json'
    path.write_text(json.dumps(dict(status=status, result=dict(rawOutput=text))))
    with path.open() as handle, ws._locked(handle):
        assert board.job(root, path) == expected


def test_background_existing_path(workspace, root):
    path = root / 'job.json'
    path.write_text('keep')
    result = subprocess.run(workspace, capture_output=True)
    assert result.returncode == 2 and b'Traceback' not in result.stderr
    assert path.read_text() == 'keep' and not plan.find(root, 'I-1').get('job')


def test_companion_never_probes_lock(root, monkeypatch):
    (root / 'job.json').write_text(json.dumps(dict(status='running')))
    monkeypatch.setattr(ws.fcntl, 'flock', lambda *args: pytest.fail('companion lock'))
    assert board.job(root, 'job.json') == 'job running'


def test_held_marker_wins_over_completion(prepared, root):
    with prepared.open('r+') as handle, ws._locked(handle):
        prepared.write_text(json.dumps(dict(status='completed', wuwei=True)))
        assert board.job(root, prepared) == 'job running'


def test_unknown_marker_status(prepared, root):
    (root / '.wuwei/canary').write_text('CANARY')
    prepared.write_text(json.dumps(dict(status='CANARY\n' + 'x'*300, wuwei=True, result=dict(rawOutput='/secret/HANDOFF.md'))))
    assert board.job(root, prepared) == 'job state unreadable'


def test_spawn_failure(prepared, root, monkeypatch):
    def fail(*args, **kwargs):
        assert signal.alarm(0) == 0
        raise OSError(24, 'Too many open files')
    monkeypatch.setattr(subprocess, 'Popen', fail)
    cli.launch(SimpleNamespace(path=prepared, item=None))
    assert 'job failed: [Errno 24] Too many open files' in shown(root)


def test_full_disk(prepared, root):
    size = prepared.stat().st_size
    (root / 'codex').write_text(f'#!{sys.executable}\nimport os\nos.write(1, bytes(8192))\n')
    subprocess.run(['sh', '-c', f'ulimit -f {(size + 511)//512}; wuwei background job.json'], stdin=subprocess.DEVNULL, check=True)
    finished(prepared)
    assert 'job completed' in shown(root)
    assert prepared.stat().st_size == size >= 8192*6
    assert ws.read_json(prepared)['result']['rawOutput'] == '\0'*8192


def test_short_write_rolls_back(prepared, root, monkeypatch):
    initial = prepared.read_bytes()
    write = os.pwrite
    monkeypatch.setattr(os, 'pwrite', lambda fd, data, offset: write(fd, data[:50], offset))
    with pytest.raises(OSError, match='short'):
        cli.launch(SimpleNamespace(path=prepared, item=None))
    assert prepared.read_bytes() == initial


@pytest.mark.skipif(not Path('/proc/self/status').exists(), reason='Linux process counters')
@pytest.mark.parametrize('fd', [1, 2])
def test_continuous_output_is_bounded(prepared, root, fd):
    os.mkfifo('sample')
    (root / 'codex').write_text(f"""#!{sys.executable}
import os, select
from pathlib import Path
for _ in range(1024):
    os.write({fd}, b'x'*8192)
Path('sample').write_text(str(os.getppid()))
while not select.select([0], [], [], 0)[0]:
    os.write({fd}, b'x'*8192)
""")
    with subprocess.Popen(['wuwei', 'background', 'job.json'], stdin=subprocess.PIPE) as launcher:
        launcher.wait()
        pid = Path('sample').read_text()
        try:
            status = Path(f'/proc/{pid}/status').read_text()
            peak = int(status.split('VmHWM:')[1].split()[0])
            print('supervisor peak KiB', peak, file=sys.stderr)
            assert peak < 65536
            assert int(Path(f'/proc/{pid}/io').read_text().split('rchar:')[1].split()[0]) >= 8192*1024
        finally:
            launcher.stdin.close()
            finished(prepared)
    assert board.job(root, prepared) == 'job completed'
    assert ws.read_json(prepared)['result']['rawOutput'] == ''


def test_real_descriptor_limit(prepared, root):
    subprocess.run([sys.executable, '-IS', '-c', f'''
import resource, sys
sys.path.insert(0, {str(ws.PLUGIN / 'cli')!r})
from wuwei import __main__ as cli
resource.setrlimit(resource.RLIMIT_NOFILE, (5, resource.getrlimit(resource.RLIMIT_NOFILE)[1]))
cli.main(['background', 'job.json'])
'''], stdin=subprocess.DEVNULL, check=True)
    assert 'Too many open files' in shown(root)


def test_shared_readers(prepared, root):
    with prepared.open() as handle:
        ws.fcntl.flock(handle, ws.fcntl.LOCK_SH)
        assert 'job failed: escalation refused' in board.job(root, prepared)


def test_failed_final_write_keeps_previous_state(prepared, root, monkeypatch):
    old = prepared.read_bytes()
    write = os.pwrite
    monkeypatch.setattr(os, 'pwrite', lambda fd, data, offset: write(fd, data[:180], offset))
    with prepared.open('r+b') as handle, pytest.raises(OSError, match='short'):
        cli.background.save(handle.fileno(), 'completed', 'result' * 100)
    assert old == prepared.read_bytes()


def test_no_space_keeps_previous_state(prepared, monkeypatch):
    def full(*args):
        raise OSError(28, 'No space left on device')
    initial = prepared.read_bytes()
    monkeypatch.setattr(os, 'pwrite', full)
    with pytest.raises(OSError, match='No space'):
        cli.launch(SimpleNamespace(path=prepared, item=None))
    assert prepared.read_bytes() == initial


def test_lock_probe_never_waits(root, monkeypatch):
    path = root / 'job.json'
    path.write_text(json.dumps(dict(wuwei=True, status='running')))
    def busy(handle, operation):
        assert operation & ws.fcntl.LOCK_NB
        raise BlockingIOError
    monkeypatch.setattr(ws.fcntl, 'flock', busy)
    assert board.job(root, path) == 'job running'


def run_stub(root, action, brief=b'Please write /planned/HANDOFF.md'):
    (root / 'codex').write_text(f'#!{sys.executable}\nimport os, subprocess, sys\n{action}\n')
    subprocess.run(['wuwei', 'background', 'job.json'], input=brief, check=True)


@pytest.mark.parametrize('answer, expected', [
    ('Which branch?', 'asked a question'), ('Done.', 'completed'), ('', 'completed'),
])
@pytest.mark.parametrize('brief', [b'Please write /planned/HANDOFF.md', b'Which branch?'])
def test_only_the_answer_counts(root, prepared, answer, expected, brief):
    run_stub(root, f"os.write(2, sys.stdin.buffer.read())\nos.write(1, {answer.encode()!r})", brief)
    finished(prepared)
    assert board.job(root, prepared) == 'job ' + expected
    assert ws.read_json(prepared)['result']['rawOutput'] == answer


@pytest.mark.parametrize('exit_code, diagnostic, expected', [
    (0, b'progress', 'job asked a question'),
    (1, b'failure', 'job failed: failure'),
    (1, b'', 'job failed: stdout?'),
])
def test_both_pipes_drain(root, prepared, exit_code, diagnostic, expected):
    run_stub(root, f"""import threading
def emit(fd, text):
    if text:
        os.write(fd, b'x'*2000000 + b' ' + text)
other = threading.Thread(target=emit, args=(2, {diagnostic!r}))
other.start()
emit(1, b'stdout?')
other.join()
sys.exit({exit_code})
""")
    finished(prepared)
    assert board.job(root, prepared) == expected
    assert ws.read_json(prepared)['result']['rawOutput'] == (diagnostic.decode() if exit_code and diagnostic else 'stdout?')


def test_final_byte_survives_cut(root, prepared):
    run_stub(root, "os.write(1, b' '*8192 + b'?')")
    finished(prepared)
    assert board.job(root, prepared) == 'job asked a question'


def test_descendant_does_not_hold_job(root, prepared):
    os.mkfifo('pid')
    run_stub(root, """from pathlib import Path
p = subprocess.Popen(['sleep', '8'])
Path('pid').write_text(str(p.pid))
print('/actual/HANDOFF.md')
""")
    pid = int(Path('pid').read_text())
    try:
        start = time.monotonic()
        finished(prepared)
        assert time.monotonic() - start < 6
        assert board.job(root, prepared) == 'job completed, handoff /actual/HANDOFF.md'
    finally:
        if time.monotonic() - start < 7:
            os.kill(pid, signal.SIGTERM)


def test_paused_board_allows_launch(prepared, root, monkeypatch):
    (root / 'codex').write_text('#!/bin/sh\necho Done.\n')
    read = ws.read_json
    calls = []
    def paused(path):
        calls.append(path)
        if len(calls) == 2:
            calls.append(subprocess.Popen(['wuwei', 'background', 'job.json'], stdin=subprocess.DEVNULL))
            with pytest.raises(subprocess.TimeoutExpired):
                calls[-1].wait(.6)
        return read(path)
    monkeypatch.setattr(ws, 'read_json', paused)
    board.job(root, prepared)
    assert calls[-1].wait(timeout=6) == 0
    finished(prepared)
    assert board.job(root, prepared) == 'job completed'


def test_lock_deadline(prepared, root):
    original = prepared.read_bytes()
    start = time.monotonic()
    with prepared.open() as handle, ws._locked(handle, shared=True):
        result = subprocess.run(['wuwei', 'background', 'job.json'], capture_output=True, timeout=6)
    assert result.returncode and LOCK_ERROR in result.stderr
    assert time.monotonic() - start >= 1.9
    assert prepared.read_bytes() == original
    assert 'launch not run' in board.job(root, prepared)


def test_two_launches(prepared, root):
    os.mkfifo('release')
    (root / 'codex').write_text('#!/bin/sh\necho run >> starts\ncat release\n')
    launches = [subprocess.Popen(['wuwei', 'background', 'job.json'], stderr=subprocess.PIPE, stdin=subprocess.DEVNULL) for _ in range(2)]
    try:
        results = sorted((p.wait(timeout=6), p.stderr.read()) for p in launches)
        assert results[0][0] == 0 and results[1][0] != 0
        assert LOCK_ERROR in results[1][1] and b'Traceback' not in results[1][1]
        assert board.job(root, prepared) == 'job running'
    finally:
        Path('release').write_text('Done.')
    finished(prepared)
    assert Path('starts').read_text() == 'run\n'


def test_seed_and_results_use_one_encoder(prepared, root, monkeypatch):
    original = cli.background.encode
    def changed(status, text):
        return original(status, text) + b' '
    monkeypatch.setattr(cli.background, 'encode', changed)
    with pytest.raises(ValueError, match='prepare'):
        cli.launch(SimpleNamespace(path=prepared, item=None))


def test_second_launch_leaves_builder_running(prepared, root):
    os.mkfifo('release')
    run_stub(root, "print(open('release').read())")
    try:
        original = prepared.read_bytes()
        assert original == cli.background.encode('running', '')
        start = time.monotonic()
        result = subprocess.run(['wuwei', 'background', 'job.json'], capture_output=True, timeout=6)
        assert result.returncode and LOCK_ERROR in result.stderr
        assert time.monotonic() - start >= 1.9
        assert prepared.read_bytes() == original
        assert board.job(root, prepared) == 'job running'
    finally:
        Path('release').write_text('/original/HANDOFF.md')
    finished(prepared)
    assert board.job(root, prepared) == 'job completed, handoff /original/HANDOFF.md'


def test_launch_requires_main_thread(prepared, monkeypatch):
    monkeypatch.setattr(subprocess, 'Popen', lambda *args, **kwargs: pytest.fail('started from a worker thread'))
    with ThreadPoolExecutor(1) as pool, pytest.raises(ValueError, match='main thread'):
        pool.submit(cli.launch, SimpleNamespace(path=prepared, item=None)).result()


def test_marked_question_does_not_claim_handoff(prepared, root):
    prepared.write_text(json.dumps(dict(wuwei=True, status='completed', result=dict(rawOutput='Use /planned/HANDOFF.md ?'))))
    assert board.job(root, prepared) == 'job asked a question'


@pytest.mark.parametrize('reader', [1, 2])
@pytest.mark.parametrize('writable', [True, False])
def test_reader_start_failure_stops_group(prepared, root, reader, writable):
    (root / 'codex').write_text(f"""#!{sys.executable}
import os, signal
if not os.fork():
    os.write(0, b'ready')
signal.pause()
""")
    supervisor = f"""
import fcntl, os, runpy, threading
assert os.getsid(0) == os.getpid()
fcntl.flock(1, fcntl.LOCK_EX)
start = threading.Thread.start
def fail(thread):
    if threading.active_count() < {reader}:
        return start(thread)
    assert os.read(0, 1) == b'x'
    raise RuntimeError('reader unavailable')
threading.Thread.start = fail
runpy.run_path({cli.background.__file__!r}, run_name='__main__')
"""
    prepared.write_bytes(cli.background.encode('running', ''))
    parent, child = socket.socketpair()
    with parent:
        parent.settimeout(5)
        with child, prepared.open('r+b' if writable else 'rb') as job:
            proc = subprocess.Popen([sys.executable, '-IS', '-c', supervisor], start_new_session=True,
                                    stdin=child, stdout=job, stderr=subprocess.DEVNULL)
        try:
            assert parent.recv(5) == b'ready'
            parent.sendall(b'x')
            proc.wait(timeout=5)
            expected = 'reader unavailable' if writable else 'worker stopped'
            assert board.job(root, prepared) == 'job failed: ' + expected
            # Both descendants inherited this socket. EOF requires both to be gone.
            assert parent.recv(1) == b''
            assert proc.returncode == -signal.SIGKILL
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):  # macOS can return EPERM when only dying processes remain.
                pass
            proc.wait(timeout=5)
