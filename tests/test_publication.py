"""Real pushes to a disposable bare origin. Both pauses block until the second writer finishes."""
import signal
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import pytest
from box_rig import EXAMPLE, git, linux, sha
from test_import_bundle import command, run
from test_import_bundle import job as bundle_job  # noqa: F401

pytestmark = linux
REF = 'refs/heads/topic'
ZERO = '0' * 40


@pytest.fixture
def origin(job):
    remote = job.root / 'remote'
    git(job.root, 'init', '--bare', '-b', 'trunk', remote)
    git(remote, 'fetch', job.source, job.base)
    git(remote, 'update-ref', 'refs/heads/trunk', job.base)
    return remote


def push(j, remote, old=ZERO):
    return command(j, '--qualified-local', remote, sha(Path('/usr/bin/git').read_bytes()), '--publish', j.tip, remote, REF, old)


def state(remote):
    return dict(reversed(line.split()) for line in git(remote, 'show-ref').splitlines())


@pytest.mark.parametrize('window', ['before', 'advertised'])
@pytest.mark.parametrize('change', ['create', 'move', 'delete'])
@pytest.mark.parametrize('compete', [False, True])
def test_receive_requires_bound_old_tip(job, origin, window, change, compete):
    old = ZERO if change == 'create' else job.base
    if old != ZERO:
        git(origin, 'update-ref', REF, old)
    with paused_push(job, origin, window, old) as (proc, pause):
        if compete:
            if change == 'move':
                git(origin, 'fetch', job.source, job.middle)
            if change == 'delete':
                git(origin, 'update-ref', '-d', REF, old)
            else:
                git(origin, 'update-ref', REF, job.base if change == 'create' else job.middle, old)
        before = state(origin)
        pause.unlink()
        out, err = proc.communicate(timeout=10)
    assert proc.returncode == int(compete), err
    assert state(origin) == (before if compete else {**before, REF: job.tip})
    assert out.strip() == ('' if compete else job.tip)


@pytest.mark.parametrize('sig', ['SIGTERM', 'SIGHUP'])  # Windows has no SIGHUP, and collection reads this line there
def test_interrupted_push(job, origin, monkeypatch, sig):
    scratch = job.root / 'scratch'
    scratch.mkdir()
    monkeypatch.setenv('TMPDIR', str(scratch))
    with paused_push(job, origin, 'advertised', ZERO) as (proc, _):
        proc.send_signal(getattr(signal, sig))
        out, err = proc.communicate(timeout=10)
        assert proc.returncode == 1 and not out and 'inspect destination' in err
        assert state(origin) == {'refs/heads/trunk': job.base}
        assert not list(scratch.iterdir())


@contextmanager
def paused_push(j, origin, window, old):
    # Instrument the trusted copy only. Stop immediately before Git or inside the real hook.
    pause = j.root / 'paused'
    hook = (EXAMPLE / 'hooks/pre-push').read_bytes()
    code = j.script.read_text()
    block = f"""
import time
from pathlib import Path
Path({str(pause)!r}).touch()
while Path({str(pause)!r}).exists():
    time.sleep(.01)
"""
    if window == 'advertised':
        held = hook + b"assert os.environ['GIT_NO_REPLACE_OBJECTS'] == '1'\n" + block.encode()
        code = code.replace(sha(hook), sha(held))
        hook = held
    args = instrument(j, origin, code, hook, old)
    if window == 'before':
        # The audit event is synchronous and fires before the exec of git push.
        watch = f"""
import sys, runpy
def wait(event, args):
    if event == 'subprocess.Popen' and args[1][1] == 'push':
        exec({block!r})
sys.addaudithook(wait)
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name='__main__')
"""
        args[2:2] = ['-c', watch]
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
        try:
            end = time.monotonic() + 10
            while not pause.exists():
                assert proc.poll() is None, proc.communicate()
                assert time.monotonic() < end
                time.sleep(.01)
            yield proc, pause
        finally:
            pause.unlink(missing_ok=True)
            if proc.poll() is None:
                proc.kill()


def instrument(j, origin, code, hook, old=ZERO):
    folder = j.root / 'examples/box'
    (folder / 'hooks').mkdir(parents=True)
    (j.root / 'cli').symlink_to(EXAMPLE.parents[1] / 'cli')
    j.script = folder / 'import_bundle.py'
    j.script.write_text(code)
    path = folder / 'hooks/pre-push'
    path.write_bytes(hook)
    path.chmod(0o755)
    return push(j, origin, old)


@pytest.mark.parametrize('case', ['missing', 'inactive', 'changed', 'wrong remote', 'unqualified', 'default',
                                  'state', 'stale', 'unchecked', 'unchanged', 'divergent', 'credit',
                                  'git pin', 'symbolic', 'after', 'malformed'])
def test_refuse_publication(job, origin, case):
    j = job
    run(push(j, origin), j.tip)
    git(origin, 'update-ref', '-d', REF)
    hook = EXAMPLE / 'hooks/pre-push'
    args = instrument(j, origin, j.script.read_text(), hook.read_bytes())
    copy = j.script.parent / 'hooks/pre-push'
    if case == 'missing':
        copy.unlink()
    elif case == 'inactive':
        copy.chmod(0o644)
    elif case == 'changed':
        copy.write_bytes(b'#!/bin/sh\nexit 0\n')
    elif case == 'wrong remote':
        args[-7] = j.source
    elif case == 'unqualified':
        del args[-8:-5]
    elif case == 'git pin':
        args[-6] = '0' * 64
    elif case == 'malformed':
        args[-2] = 'topic'
    elif case == 'symbolic':
        git(origin, 'symbolic-ref', REF, 'refs/heads/trunk')
        args[-1] = j.base
    elif case == 'after':
        post = origin / 'hooks/post-receive'
        post.write_text(f'#!/bin/sh\ngit update-ref {REF} {j.middle}\n')
        post.chmod(0o755)
        assert 'inspect' in run(args)
        assert state(origin)[REF] == j.middle
        return
    elif case in ('default', 'state'):
        args[-2] = 'refs/heads/' + ('trunk' if case == 'default' else 'wuwei/state')
        if case == 'default':
            args[-1] = j.base
    elif case == 'unchecked':
        args[-4] = j.middle
    elif case == 'credit':
        git(j.source, 'commit', '--allow-empty', '-qm', 'Generated with ' + 'GPT')
        j.tip = git(j.source, 'rev-parse', 'HEAD')
        git(j.source, 'bundle', 'create', j.bundle, 'work', '^' + j.base)
        args = push(j, origin)
    else:
        old = j.tip if case == 'unchanged' else j.base
        if case == 'divergent':
            old = git(j.source, 'commit-tree', 'HEAD^{tree}', '-p', j.base, '-m', 'other')
            git(origin, 'fetch', j.source, old)
        if case != 'stale':
            git(origin, 'update-ref', REF, old)
        args[-1] = old
    before = state(origin)
    reason = run(args)
    if case in ('credit', 'state'):
        assert 'WUWEI' in reason
    if case == 'divergent':
        assert 'merge-base' in reason
    if case == 'malformed':
        assert 'invalid or default' in reason
    if case == 'unchanged':
        assert 'wrong new or old' in reason
    if case == 'stale':
        assert 'destination moved' in reason
    assert state(origin) == before


def test_hook_requires_one_bound_row(job, origin):
    j = job
    row = f'{j.tip} {j.tip} {REF} {ZERO}\n'
    env = {'NEW': j.tip, 'DEST': REF, 'OLD': ZERO, 'URL': str(origin)}
    for args in (['origin', origin], ['origin', j.source], ['other', origin]):
        result = subprocess.run([EXAMPLE / 'hooks/pre-push', *args], check=False, input=row, text=True, env=env, timeout=5)
        assert (result.returncode == 0) == (args == ['origin', origin])
    for data in (row, '', row * 2, row.replace(REF, REF + 'x'), row.replace(ZERO, j.base),
                 row.replace(j.tip, j.middle), row.rstrip() + ' extra\n'):
        result = subprocess.run([EXAMPLE / 'hooks/pre-push', 'origin', origin], check=False, input=data, text=True, env=env, timeout=5)
        assert (result.returncode == 0) == (data == row)


@pytest.mark.parametrize('operation', ['list-heads', 'get-url', '--git-path', 'push'])
def test_unexpected_git_reply(job, origin, operation):
    """Distinguish a changed answer from a Git failure, including a successful but empty status."""
    j = job
    run(push(j, origin), j.tip)
    git(origin, 'update-ref', '-d', REF)
    args = push(j, origin)
    reply = f"""
import runpy, subprocess, sys
original = subprocess.Popen.communicate
def read(proc, *args, **kwargs):
    data, err = original(proc, *args, **kwargs)
    if {operation!r} in proc.args:
        data = b'{j.middle} refs/heads/work\\n' if 'list-heads' in proc.args else b''
    return data, err
subprocess.Popen.communicate = read
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name='__main__')
"""
    args[2:2] = ['-c', reply]
    reason = run(args)
    assert {'list-heads': 'wrong commit', 'get-url': 'wrong push URL',
            '--git-path': 'inactive hook', 'push': 'inspect'}[operation] in reason
    assert state(origin).get(REF) == (j.tip if operation == 'push' else None)
