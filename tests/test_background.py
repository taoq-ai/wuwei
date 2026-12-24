import json
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from test_plan import scores
from wuwei import __main__ as cli, board, hook, plan, ws

pytestmark = pytest.mark.skipif(os.name == 'nt', reason='POSIX session and lock')
LAUNCH = 'wuwei background job.json < brief.md'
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
        assert 'warning' in ws.read_json(prepared)['result']['rawOutput']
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
    assert subprocess.call(workspace) != 0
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
def test_continuous_output_is_bounded(prepared, root):
    os.mkfifo('sample')
    (root / 'codex').write_text(f"""#!{sys.executable}
import os, select
from pathlib import Path
for _ in range(1024):
    os.write(1, b'x'*8192)
Path('sample').write_text(str(os.getppid()))
while not select.select([0], [], [], 0)[0]:
    os.write(1, b'x'*8192)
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
