import json
import os
import shutil
import signal
import subprocess
import sys
import time

import pytest

from test_plan import scores
from wuwei import board, hook, plan, ws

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
    wait(lambda: 'No such file' in board.job(root, prepared))
    assert 'job failed' in shown(root) and 'codex' in shown(root)


def wait(done):
    for _ in range(250):
        if done():
            return
        time.sleep(.02)
    pytest.fail('builder did not reach expected state')


@pytest.mark.parametrize('action, expected', [
    ("print('/work/HANDOFF.md')", 'completed, handoff /work/HANDOFF.md'),
    (f'sys.exit({ERROR!r})', 'failed: ' + ERROR),
    ("sys.exit('unexpected argument --bad')", 'failed: unexpected argument --bad'),
    ('os.kill(os.getpid(), 9)', 'failed: codex exited -9'),
    ("print('Which branch?')", 'asked a question'),
    ("os.write(1, b'x'*2000000 + b'\\xff?')", 'asked a question'),
    ("os.write(2, b'bad\\xff\\x1b\\nCANARY ' + b'x'*2000000)\nsys.exit(1)", 'failed: bad\ufffd ***'),
])
def test_background_survives_group(prepared, root, action, expected):
    (root / '.wuwei/canary').write_text('CANARY')
    brief = b"Role: builder\nItem: I-1\n'\" $HOME `touch bad`\n\n"
    (root / 'brief.md').write_bytes(brief)
    stub = root / 'codex'
    stub.write_text(f"""#!{sys.executable}
import os, sys, time
from pathlib import Path
assert sys.argv[1:] == ['exec', '-']
Path('received').write_bytes(sys.stdin.buffer.read())
for _ in range(500):
    if Path('go').exists():
        break
    time.sleep(.02)
{action}
""")
    stub.chmod(0o700)
    shell = subprocess.Popen(['sh', '-c', LAUNCH + ' && echo ready && sleep 15'], start_new_session=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        assert shell.stdout.readline() == b'ready\n'
        wait((root / 'received').exists)
        assert 'job running' in shown(root)
    finally:
        os.killpg(shell.pid, signal.SIGKILL)
        shell.wait()
    assert shell.stdout.read(1) == b''
    (root / 'go').touch()
    wait(lambda: json.loads(prepared.read_text())['status'] != 'running')
    assert (root / 'received').read_bytes() == brief and not (root / 'bad').exists()
    assert 'job ' + expected in shown(root)
    assert len(board.job(root, prepared)) <= 212 and prepared.stat().st_size < 100000


def test_background_lost_lock(prepared, root):
    prepared.write_text(json.dumps(dict(status='running', wuwei=True, pid=os.getpid())))
    assert 'job failed: worker stopped' in shown(root)


def test_background_offline(prepared, root, monkeypatch):
    from wuwei import gh
    def offline(*args):
        raise gh.GhError('offline')
    monkeypatch.setattr(gh, 'open_prs', offline)
    assert 'job failed: escalation refused' in shown(root) and 'unreadable: offline' in shown(root)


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
