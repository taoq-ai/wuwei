"""Real pushes to a disposable bare origin. Both pauses block until the second writer finishes."""
import base64
import signal
import ssl
import subprocess
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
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
    if hasattr(j, 'url'):
        return command(j, '--github', 'lab/project', sha(Path('/usr/bin/git').read_bytes()), j.helper,
                       '--publish', j.tip, j.url, REF, old)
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


@pytest.mark.parametrize('sig', ['SIGTERM', 'SIGHUP', 'SIGINT'])  # Windows has no SIGHUP, and collection reads this line there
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
        if hasattr(j, 'trace'):
            held += f"with open({str(j.trace)!r}, 'a') as log: print('hook', sys.argv, dict(os.environ), file=log)\n".encode()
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


@pytest.fixture
def github(job, origin, monkeypatch):
    j = job
    cert, key = j.root / 'cert', j.root / 'key'
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1',
                    '-nodes', '-subj', '/CN=localhost', '-addext', 'subjectAltName=IP:127.0.0.1',
                    '-out', cert, '-keyout', key], check=True)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    tls.load_cert_chain(cert, key)
    tls.set_alpn_protocols(['h2', 'http/1.1'])
    j.helper = j.root / 'helper'
    j.helper.write_text('#!/bin/sh\nif [ "$1" = get ]; then echo username=test; echo password=invented-pass; fi\n')
    j.helper.chmod(0o700)
    j.requests, j.failure = [], ''
    done = threading.Event()

    class Backend(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def do_GET(self):
            path, _, query = self.path.partition('?')
            j.requests.append(self.path)
            if j.failure == 'redirect':
                self.send_response(302)
                self.send_header('Location', '/elsewhere/info/refs')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            if self.headers.get('Authorization') != 'Basic ' + base64.b64encode(b'test:invented-pass').decode():
                self.send_response(401)
                self.send_header('WWW-Authenticate', 'Basic realm="test"')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            assert path.startswith('/lab/project.git/') and 'X-Stray' not in self.headers
            size = int(self.headers.get('Content-Length', 0))
            env = dict(PATH='/usr/bin:/bin', GIT_PROJECT_ROOT=str(j.root), GIT_HTTP_EXPORT_ALL='1',
                       PATH_INFO='/remote/' + path.split('/')[-1] if self.command == 'POST' else '/remote/info/refs',
                       QUERY_STRING=query, REQUEST_METHOD=self.command, REMOTE_USER='test',
                       CONTENT_TYPE=self.headers.get('Content-Type', ''), CONTENT_LENGTH=str(size))
            reply = subprocess.check_output(['git', 'http-backend'], env=env, input=self.rfile.read(size))
            if path.endswith('/git-receive-pack'):
                if j.failure == 'drop':
                    git(origin, 'update-ref', '-d', REF, j.tip)
                    j.failure = ''
                    self.close_connection = True
                    return
                if j.failure == 'hang':
                    done.wait(10)
                    return
                if j.failure == 'lost':
                    return self.send_error(500)
                if j.failure == 'moved':
                    git(origin, 'update-ref', REF, j.middle)
            self.send_response(200)
            self.send_header('Content-Length', str(len(reply.split(b'\r\n\r\n', 1)[1])))
            self.flush_headers()
            self.wfile.write(reply)

        do_POST = do_GET

    with HTTPServer(('127.0.0.1', 0), Backend) as server:
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        host = f'127.0.0.1:{server.server_port}'
        j.url = f'https://{host}/lab/project.git'
        j.scratch = j.root / 'scratch'
        j.scratch.mkdir()
        monkeypatch.setenv('TMPDIR', str(j.scratch))
        code = j.script.read_text().replace("HOST = 'github.com'", f"HOST = '{host}'")
        assert f"HOST = '{host}'" in code
        code = code.replace('os.environ.clear()', f"os.environ.clear(); os.environ['GIT_SSL_CAINFO'] = {str(cert)!r}")
        j.script = j.root / 'copy'
        j.script.write_text(code)
        thread = threading.Thread(target=server.serve_forever, args=(.02,))
        thread.start()
        try:
            yield j
        finally:
            done.set()
            server.shutdown()
            thread.join()


def github_args(j, origin):
    return instrument(j, origin, j.script.read_text(), (EXAMPLE / 'hooks/pre-push').read_bytes())


@pytest.mark.parametrize('window', ['before', 'advertised'])
@pytest.mark.parametrize('old_exists', [False, True])
@pytest.mark.parametrize('compete', [False, True])
def test_https_receive(github, origin, window, old_exists, compete):
    j = github
    old = j.base if old_exists else ZERO
    if old_exists:
        git(origin, 'update-ref', REF, old)
    with paused_push(j, origin, window, old) as (proc, pause):
        if compete:
            git(origin, 'fetch', j.source, j.middle)
            git(origin, 'update-ref', REF, j.middle, old)
        pause.unlink()
        out, err = proc.communicate(timeout=10)
    assert proc.returncode == int(compete), err
    assert state(origin)[REF] == (j.middle if compete else j.tip)
    assert out.strip() == ('' if compete else j.tip)
    if compete:
        assert 'inspect destination before retry' in err
    else:
        assert j.requests[-1].endswith('git-upload-pack')


@pytest.mark.parametrize('failure', ['lost', 'hang', 'moved'])
def test_https_uncertain(github, origin, failure):
    j = github
    j.failure = failure
    if failure == 'hang':
        j.script.write_text(j.script.read_text().replace('signal.alarm(45)', 'signal.alarm(4)'))
    assert 'inspect destination before retry' in run(github_args(j, origin))
    assert state(origin)[REF] == (j.middle if failure == 'moved' else j.tip)
    assert sum(r.endswith('/git-receive-pack') for r in j.requests) == 1


def test_no_replay_after_disconnect(github, origin):
    j = github
    j.failure = 'drop'
    result = subprocess.run(github_args(j, origin), capture_output=True, text=True, timeout=15)
    assert sum(r.endswith('/git-receive-pack') for r in j.requests) == 1
    assert not j.failure and REF not in state(origin)
    assert result.returncode == 1 and not result.stdout and 'inspect destination before retry' in result.stderr


def test_https_refusals(github, origin):
    j = github
    args = github_args(j, origin)
    unsafe = j.root / 'helper;extra'
    unsafe.symlink_to(j.helper)
    for index, values, reason in [
        (-8, ['', 'lab/..', 'lab/a/b', 'lab/x?', 'a@b/c', 'lab:9/x', 'lab/a..b'], 'repository'),
        (-7, ['0' * 64], 'unqualified'),
        (-6, ['relative', j.bundle, unsafe], 'helper'),
        (-4, ['', '+' + j.tip], 'wrong new'),
        (-3, [j.url + '/other', j.url.replace('https:', 'http:')], 'unqualified'),
        (-2, ['refs/tags/tag', ':' + REF, '+' + REF, REF + '*'], 'invalid'),
    ]:
        for value in values:
            attempt = args.copy()
            attempt[index] = value
            assert reason in run(attempt)
    for extra in [args[-9:-5], args[-5:], ['--qualified-local', origin, args[-7]]]:
        assert subprocess.run(args + extra, capture_output=True).returncode != 0
    assert not j.requests
    j.failure = 'redirect'
    assert 'ls-remote' in run(args)
    assert len(j.requests) == 1
    j.failure = ''
    args[-2:] = ['refs/heads/trunk', j.base]
    assert 'default' in run(args)
    git(origin, 'symbolic-ref', 'HEAD', 'refs/heads/absent')
    assert 'default' in run(args)
    assert j.requests and all('receive-pack' not in r for r in j.requests)
    assert state(origin) == {'refs/heads/trunk': j.base}


def test_https_credentials(github, origin, monkeypatch):
    j = github
    outside = j.root / 'outside-home'
    outside.mkdir()
    (outside / '.gitconfig').write_text('[http]\nextraHeader = X-Stray: yes\n')
    monkeypatch.setenv('HOME', str(outside))
    for i, (key, value) in enumerate([('http.extraHeader', 'X-Stray: yes'), ('remote.origin.pushurl', str(origin)),
                                      ('url.file:///unused.insteadOf', j.url)]):
        monkeypatch.setenv(f'GIT_CONFIG_KEY_{i}', key)
        monkeypatch.setenv(f'GIT_CONFIG_VALUE_{i}', value)
    monkeypatch.setenv('GIT_CONFIG_COUNT', '3')
    j.trace = j.root / 'trace'
    audit = f"""
def record(event, args):
    if event == 'subprocess.Popen':
        with open({str(j.trace)!r}, 'a') as log:
            print(args[1], dict(os.environ), file=log)
sys.addaudithook(record)
"""
    children = j.root / 'git-events'
    code = j.script.read_text().replace('def main():', audit + '\ndef main():')
    j.script.write_text(code.replace('os.environ.clear()', f"os.environ.clear(); os.environ['GIT_TRACE2_EVENT'] = {str(children)!r}"))
    with paused_push(j, origin, 'advertised', ZERO) as (proc, pause):
        files = [p.read_bytes() for p in j.scratch.rglob('*') if p.is_file()]
        assert files and all(b'invented-pass' not in data for data in files)
        pause.unlink()
        out, err = proc.communicate(timeout=10)
    events = children.read_text()
    assert 'remote-https' in events and str(j.helper) in events and 'invented-pass' not in events
    log = j.trace.read_text()
    assert proc.returncode == 0 and out.strip() == j.tip and not err
    assert 'cat-file' in log and 'hook [' in log and 'push' in log and 'invented-pass' not in log + out + err
    assert str(outside) not in log and f"'HOME': '{j.scratch}/" in log
    assert 'GIT_CONFIG_COUNT' not in log and 'GIT_TERMINAL_PROMPT' in log
