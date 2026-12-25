"""A hook reads a checkout's settings as data: real repositories, and a marker program that writes one file when it starts."""
import http.server
import os
import subprocess
import threading
from pathlib import Path

import pytest

from conftest import stdin
from test_sync import clone, git, remote, workspace  # noqa: F401
from wuwei import guards, hook, sync, ws

BUNDLE = {'fetch.bundleURI': '{http}', 'credential.helper': '{p}'}  # an address a lazy fetch would read first
SSH, STEPS = 'ssh://git@127.0.0.1/o/r.git', ('SessionStart', 'Stop')
PARTIAL = {'core.repositoryFormatVersion': '1', 'extensions.partialClone': 'origin', 'remote.origin.promisor': 'true'}
# name: (events, checkout settings, the user's GIT_ALLOW_PROTOCOL). {p} is the marker program, {hooks} a folder that
# holds it as each git hook, {local} a bare repository whose hooks folder does, {include} a file that sets core.sshCommand to it
CASES = {
    'signature': (['PreToolUse'], {'log.showSignature': 'true', 'gpg.program': '{p}'}, None),
    'lazy-ssh': (['PreToolUse'], {**PARTIAL, 'remote.origin.url': SSH, 'core.sshCommand': '{p}'}, None),
    'lazy-uploadpack': (['PreToolUse'], {**PARTIAL, 'remote.origin.uploadpack': '{p}'}, None),
    'lazy-ext': (['PreToolUse'], {**PARTIAL, 'remote.origin.url': 'ext::{p}', 'protocol.ext.allow': 'always'}, None),
    'lazy-bundle': (['PreToolUse'], {**PARTIAL, **BUNDLE}, None),
    'lazy-bundle-cert': (['PreToolUse'], {**PARTIAL, **BUNDLE, 'http.sslCert': '{include}', 'http.sslCertPasswordProtected': 'true'}, None),
    'lazy-bundle-proxy': (['PreToolUse'], {**PARTIAL, **BUNDLE, 'http.proxy': 'http://user@127.0.0.1:1', 'http.proxyAuthMethod': 'basic'}, None),
    'lazy-bundle-auth': (['PreToolUse'], {**PARTIAL, **BUNDLE, 'http.proactiveAuth': 'basic'}, None),
    'hooks-path': (STEPS, {'core.hooksPath': '{hooks}'}, 'file'),
    'uploadpack': (STEPS, {'remote.origin.uploadpack': '{p}'}, 'file'),
    'receivepack': (['Stop'], {'remote.origin.receivepack': '{p}'}, 'file'),
    'gc': (STEPS, {'gc.autoPackLimit': '1', 'gc.autoDetach': 'false', 'gc.recentObjectsHook': '{p}'}, 'file'),
    'fsmonitor': (STEPS, {'core.fsmonitor': '{p}'}, 'file'),
    'ssh': (STEPS, {'remote.origin.url': SSH, 'core.sshCommand': '{p}'}, None),
    'include': (STEPS, {'remote.origin.url': SSH, 'include.path': '{include}'}, None),
    'git-proxy': (STEPS, {'remote.origin.url': 'git://127.0.0.1/o/r.git', 'core.gitProxy': '{p}'}, None),
    'credential': (STEPS, {'remote.origin.url': '{http}', 'credential.helper': '{p}'}, None),
    'askpass': (STEPS, {'remote.origin.url': '{http}', 'core.askPass': '{p}'}, None),
    'ext': (STEPS, {'remote.origin.url': 'ext::{p}', 'protocol.ext.allow': 'always'}, None),
    'rewrite': (STEPS, {'remote.origin.url': 'https://127.0.0.1/o/r.git', 'url.ext::{p} .insteadOf': 'https://', 'protocol.ext.allow': 'always'}, None),
    'helper': (STEPS, {'remote.origin.url': '{p}', 'remote.origin.vcs': 'ext', 'protocol.ext.allow': 'always'}, None),
    'installed-helper': (STEPS, {'remote.origin.url': 'mark::x'}, None),
    'local-hooks': (['Stop'], {'remote.origin.url': '{local}'}, None),
}


def program(path, marker):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'#!/bin/sh\necho ran >>"{marker.as_posix()}"\nexit 1\n', encoding='utf-8', newline='\n')
    path.chmod(0o755)
    return path.as_posix()


@pytest.fixture
def locked():
    """An HTTP server that asks every caller for a password."""
    class Ask(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.server.asked += 1
            self.send_response(401)
            self.send_header('WWW-Authenticate', 'Basic realm="r"')
            self.send_header('Content-Length', '0')
            self.end_headers()

        def log_message(self, *args):
            pass
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Ask)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    server.asked = 0
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def checkout(remote, tmp_path, monkeypatch, locked):  # noqa: F811
    """A workspace with a change to send, and a run of one hook event in it that says whether the marker program started."""
    marker, own = tmp_path / 'marker', tmp_path / 'global'
    own.write_text('[user]\nname = Global\nemail = global@example.org\n', encoding='utf-8')
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', str(own))
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    monkeypatch.setenv('GIT_TERMINAL_PROMPT', '0')
    monkeypatch.setenv('WUWEI_SYNC', '1')
    for name in ('CLAUDE_CODE_REMOTE', 'GIT_ALLOW_PROTOCOL', 'GIT_ASKPASS', 'SSH_ASKPASS', 'GIT_SSH', 'GIT_SSH_COMMAND'):
        monkeypatch.delenv(name, raising=False)
    here = workspace(clone(remote, tmp_path / 'here'))
    sync.push(here)
    git(tmp_path, 'clone', '-q', '--bare', str(remote), str(tmp_path / 'local.git'))
    (here / ws.DIR / 'notes.md').write_text('second\n', encoding='utf-8')
    sync.push(here)  # one state ahead of what the checkout knows
    (here / ws.DIR / 'notes.md').write_text('third\n', encoding='utf-8')
    git(here, 'repack', '-dq')
    git(here, 'commit', '-q', '--allow-empty', '-m', 'work')
    git(here, 'repack', '-dq')  # two packs and a loose object no ref holds: gc has work
    loose = git(here, 'hash-object', '-w', str(own))
    os.chmod(old := here / '.git' / 'objects' / loose[:2] / loose[2:], 0o644)
    os.utime(old, (1e9, 1e9))
    git(here, 'update-ref', '-d', 'refs/remotes/origin/wuwei/state')
    for folder in (tmp_path / 'hooks', tmp_path / 'local.git' / 'hooks'):
        for name in ('pre-push', 'reference-transaction', 'pre-receive', 'update', 'post-receive', 'post-update', 'pre-auto-gc'):
            program(folder / name, marker)
    names = {'p': program(tmp_path / 'program', marker), 'hooks': (tmp_path / 'hooks').as_posix(), 'http': f'http://127.0.0.1:{locked.server_port}/o/r.git',
             'local': (tmp_path / 'local.git').as_posix(), 'include': (tmp_path / 'include').as_posix()}
    git(tmp_path, 'config', '--file', names['include'], 'core.sshCommand', names['p'])
    program(tmp_path / 'bin' / 'git-remote-mark', marker)  # a remote helper the user installed
    monkeypatch.setenv('PATH', f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")

    def run(event, settings, user=(), allow=None):
        for where, pairs in ((['--local'], settings), (['--file', str(own)], user)):
            for key, value in dict(pairs).items():
                git(here, 'config', *where, key.format(**names), value.format(**names))
        if allow:
            monkeypatch.setenv('GIT_ALLOW_PROTOCOL', allow)
        monkeypatch.setattr('sys.stdin', stdin({'cwd': str(here), 'session_id': 's1', 'tool_name': 'Bash',
                                                'tool_input': {'command': 'git push origin feature'}}))
        assert hook.main(event) == 0
        return marker.exists()
    run.here, run.remote = here, remote
    return run


@pytest.mark.parametrize('name, event', [(name, event) for name, (events, *_) in CASES.items() for event in events])
def test_a_hook_starts_no_program_the_checkout_names(checkout, name, event):
    _, settings, allow = CASES[name]
    if name == 'signature':
        raw, text = checkout.here.parent / 'raw', git(checkout.here, 'cat-file', 'commit', 'HEAD')
        raw.write_text(text.replace('\n\n', '\ngpgsig -----BEGIN PGP SIGNATURE-----\n \n AAAA\n -----END PGP SIGNATURE-----\n\n', 1) + '\n',
                       encoding='utf-8', newline='\n')
        git(checkout.here, 'update-ref', 'HEAD', git(checkout.here, 'hash-object', '-t', 'commit', '-w', str(raw)))
    elif name.startswith('lazy'):  # a partial clone whose HEAD commit is not here
        (checkout.here / '.git' / 'refs' / 'heads' / 'main').write_text('b' * 40 + '\n', encoding='utf-8', newline='\n')
    assert not checkout(event, settings, allow=allow)
    if allow and event == 'Stop':  # the sync itself went through
        assert git(checkout.remote, 'show', 'wuwei/state:notes.md') == 'third'


@pytest.mark.parametrize('event, settings, user, allow', [
    ('SessionStart', {'remote.origin.url': SSH}, {'core.sshCommand': '{p}'}, None),
    ('Stop', {'remote.origin.url': SSH}, {'core.sshCommand': '{p}'}, None),
    ('SessionStart', {'remote.origin.url': '{http}'}, {'credential.helper': '{p}'}, None),
    ('Stop', {}, {'core.hooksPath': '{hooks}'}, 'file'),
], ids=['ssh-start', 'ssh-stop', 'credential', 'hooks-path'])
def test_a_hook_follows_the_users_own_settings(checkout, event, settings, user, allow):
    assert checkout(event, settings, user, allow)


@pytest.mark.parametrize('event', STEPS)
@pytest.mark.parametrize('user, asked', [
    ({}, True), ({'protocol.http.allow': 'never'}, False), ({'protocol.allow': 'never', 'protocol.https.allow': 'always'}, False)], ids=['none', 'http', 'all'])
def test_a_hook_sync_keeps_the_users_protocol_policy(checkout, locked, event, user, asked):
    checkout(event, {'remote.origin.url': '{http}'}, user)
    assert bool(locked.asked) == asked


@pytest.mark.parametrize('url, user', [('ext::{p}', {'protocol.ext.allow': 'always'}), ('{local}', {'protocol.file.allow': 'always'})], ids=['ext', 'file'])
def test_a_hook_sync_needs_the_environment_to_allow_a_program_or_folder(checkout, url, user):
    assert not checkout('Stop', {'remote.origin.url': url}, user)


@pytest.mark.parametrize('url, user', [
    (None, {'core.hooksPath': '.tools'}), (SSH, {'core.sshCommand': './.tools/pre-push'}), ('git://127.0.0.1/o/r.git', {'core.gitProxy': './.tools/pre-push'}),
], ids=['hooks', 'ssh', 'proxy'])
def test_a_hook_sync_never_finds_a_relative_program_of_the_user_in_the_checkout(checkout, tmp_path, url, user):
    for name in ('pre-push', 'reference-transaction'):
        program(checkout.here / '.tools' / name, tmp_path / 'marker')
    assert not checkout('Stop', {'remote.origin.url': url} if url else {}, user, None if url else 'file')


def test_a_door_read_reaches_no_remote(monkeypatch):
    monkeypatch.setattr(guards.subprocess, 'run', lambda argv, env, **kw: seen.update(env) or subprocess.CompletedProcess(argv, 0, b''))
    seen = {}
    guards._git('.', 'rev-parse', 'HEAD')
    assert (seen['GIT_NO_LAZY_FETCH'], seen['GIT_ALLOW_PROTOCOL']) == ('1', 'none')  # each stands in for the other where a Git lacks one


@pytest.mark.parametrize('name', ['origin', 'team/upstream', "it's;x"])
def test_a_push_whose_history_only_a_remote_holds_says_how_to_get_it(remote, tmp_path, name):  # noqa: F811
    git(remote, 'config', 'uploadpack.allowFilter', 'true')
    git(remote, 'config', 'uploadpack.allowAnySHA1InWant', 'true')
    git(tmp_path, 'clone', '-q', '--filter=blob:none', remote.as_uri(), 'partial')
    git(tmp_path / 'partial', 'config', '--rename-section', 'remote.origin', f'remote.{name}')
    git(tmp_path / 'partial', 'update-ref', '-d', 'refs/remotes/origin/HEAD')
    if git(tmp_path / 'partial', 'config', '--default', '', '--get', 'extensions.partialClone'):
        git(tmp_path / 'partial', 'config', 'extensions.partialClone', name)
    work, here = clone(remote, tmp_path / 'work'), tmp_path / 'partial'
    git(work, 'commit', '-q', '--allow-empty', '-m', 'two')
    git(work, 'push', '-q', 'origin', 'HEAD:topic')
    (here / '.git' / 'refs' / 'heads' / 'main').write_text(git(work, 'rev-parse', 'HEAD') + '\n', encoding='utf-8', newline='\n')
    reason = guards.push_credit(str(here), 'origin')['reason']
    advice = reason.split('not on this machine, run ')[1].split(' first. ')[0]
    subprocess.run(['sh', '-c', advice], cwd=here, check=True, capture_output=True)
    assert guards.push_credit(str(here), 'origin') is None
    assert 'fetch' not in guards.push_credit(str(tmp_path / 'none'), 'origin')['reason']  # no repository: nothing to fetch into


@pytest.mark.parametrize('promisor', [None, 'false'])
def test_a_whole_clone_that_lacks_history_gets_no_fetch_advice(remote, tmp_path, promisor):  # noqa: F811
    here = clone(remote, tmp_path / 'here')
    if promisor:
        git(here, 'config', 'remote.origin.promisor', promisor)
    (here / '.git' / 'refs' / 'heads' / 'main').write_text('b' * 40 + '\n', encoding='utf-8', newline='\n')
    assert guards.push_credit(str(here), 'origin')['reason'] == 'push refused: git could not read HEAD history. Check the repository and retry the push.'
    git(here, 'config', 'extensions.partialClone', 'up')  # the older way to name the remote
    assert 'run git fetch -- up ' in guards.push_credit(str(here), 'origin')['reason']


def test_a_hook_syncs_a_sha256_checkout(tmp_path, monkeypatch):
    monkeypatch.setenv('WUWEI_SYNC', '1')
    monkeypatch.setenv('GIT_ALLOW_PROTOCOL', 'file')
    monkeypatch.setattr(ws, 'PROJECTS', tmp_path / '.claude' / 'projects')
    git(tmp_path, 'init', '-q', '--bare', '--object-format=sha256', 'remote.git')
    git(tmp_path, 'init', '-q', '--object-format=sha256', 'here')
    git(tmp_path / 'here', 'remote', 'add', 'origin', (tmp_path / 'remote.git').as_posix())
    assert hook._sync(sync.push, workspace(tmp_path / 'here')).startswith('pushed')
    assert len(git(tmp_path / 'remote.git', 'rev-parse', 'wuwei/state')) == 64
    assert os.name == 'nt' or (tmp_path / '.wuwei-sync').stat().st_mode & 0o777 == 0o700


def test_a_relative_origin_means_the_same_as_in_the_checkout(checkout, tmp_path):
    home, notes = ws.PROJECTS.parents[1] / '.wuwei-sync', checkout.here / ws.DIR / 'notes.md'
    for folder in (tmp_path / 'other.git', home / 'remote.git', home / 'other.git'):  # the last two stand where the hook's repository would find them
        git(tmp_path, 'clone', '-q', '--bare', str(checkout.remote), str(folder))
    state = git(checkout.remote, 'rev-parse', 'wuwei/state')
    for folder in (tmp_path / 'other.git', home / 'remote.git', home / 'other.git'):
        git(folder, 'update-ref', '-d', 'refs/heads/wuwei/state')
    addresses = {'remote.origin.url': '../remote.git', 'remote.origin.pushurl': '../other.git'}
    notes.unlink()
    checkout('SessionStart', addresses, allow='file')
    assert notes.read_text(encoding='utf-8') == 'second\n'  # read at the fetch address: the other one has no state yet
    git(tmp_path / 'other.git', 'update-ref', 'refs/heads/wuwei/state', state)
    notes.write_text('third\n', encoding='utf-8')
    checkout('Stop', addresses, allow='file')
    assert git(tmp_path / 'other.git', 'show', 'wuwei/state:notes.md') == 'third'
    assert git(checkout.remote, 'rev-parse', 'wuwei/state') == state
    assert not any(git(home / name, 'for-each-ref', 'refs/heads/wuwei') for name in ('remote.git', 'other.git'))


FOLDERS = ['o.git', 'x.git', '\u2028.git', 'user/x.git', 'here/~/x.git', 'here/~x.git', 'here/-x.git', 'x/x/o.git',
           *['x.git ', 'here/a:b.git', 'here/a/b:c.git'] * (os.name != 'nt')]  # Windows has no such names


@pytest.fixture
def landed(checkout, tmp_path, monkeypatch):
    """Empty repositories at every place an address could mean, and which of them, or the checkout, got the state since the last look."""
    for name in FOLDERS:
        (tmp_path / name).mkdir(parents=True)
        git(tmp_path / name, 'init', '-q', '--bare')
    monkeypatch.setenv('HOME', str(tmp_path / 'user'))
    monkeypatch.setenv('GIT_ALLOW_PROTOCOL', 'file')

    def look():
        found = [name for name in ('here', *FOLDERS) if git(tmp_path / name, 'for-each-ref', 'refs/heads/wuwei')]
        for name in found:
            git(tmp_path / name, 'update-ref', '-d', 'refs/heads/wuwei/state')
        return found
    return look


@pytest.mark.parametrize('key', ['remote.origin.url', 'remote.origin.pushurl'])
@pytest.mark.parametrize('url, there', [
    ('', None), ('~/x.git', 'user/x.git'), ('~x.git', None), ('-x.git', None), ('./-x.git', 'here/-x.git'), ('../x.git', 'x.git'), ('../x.git ', 'x.git '),
    (' ../x.git', None), ('../\u2028.git', '\u2028.git'), ('a:b.git', None), ('a/b:c.git', 'here/a/b:c.git'),
], ids=['empty', 'home', 'tilde', 'dash', 'dash-folder', 'relative', 'space-after', 'space-before', 'separator', 'colon', 'colon-in-folder'])
def test_a_hook_sync_sends_where_a_push_in_the_checkout_does(checkout, tmp_path, landed, key, url, there):
    if there and there not in FOLDERS:
        pytest.skip('Windows has no such names')
    git(checkout.here, 'config', 'remote.origin.url', '../o.git')
    git(checkout.here, 'config', '--replace-all', '--', key, url)
    subprocess.run(['git', 'push', '-q', 'origin', 'HEAD:refs/heads/wuwei/state'], cwd=checkout.here, capture_output=True)
    plain = landed()  # an empty push address: some Git versions refuse, newer ones take the fetch address
    assert plain == [there] if there else not plain or not url
    checkout('Stop', {})
    assert landed() == plain


@pytest.mark.parametrize('url, user', [('../x.git\n../o.git', {}), ('{base}/o.git', {'url.{base}/x/.insteadOf': '{base}/'})], ids=['newline', 'rewritten-twice'])
@pytest.mark.parametrize('key', ['remote.origin.url', 'remote.origin.pushurl'])
def test_a_hook_sync_stops_at_an_address_it_cannot_carry_over(checkout, tmp_path, landed, capsys, key, url, user):
    base = tmp_path.as_posix()
    git(checkout.here, 'config', 'remote.origin.url', '../o.git')
    checkout('Stop', {key: url.replace('{base}', base)}, {k.replace('{base}', base): v.replace('{base}', base) for k, v in user.items()})
    assert not landed() and 'cannot be carried over exactly' in capsys.readouterr().err


def test_a_hook_syncs_through_a_repository_of_its_own(checkout, tmp_path, monkeypatch):
    for name in ('other.git', 'third.git'):
        git(tmp_path, 'clone', '-q', '--bare', str(checkout.remote), str(tmp_path / name))
    home = ws.PROJECTS.parents[1]
    for name in ('.wuwei-sync/killed', '.wuwei-sync/running', '.wuwei-sync/gone', '.wuwei-sync-personal'):
        (home / name / 'objects').mkdir(parents=True)
        if name != '.wuwei-sync/running':
            os.utime(home / name, (1e9, 1e9))
    lstat = Path.lstat
    monkeypatch.setattr(Path, 'lstat', lambda p: (p.name == 'gone' and hook.shutil.rmtree(p)) or lstat(p))  # another hook is faster
    calls, real = [], sync._git
    monkeypatch.setattr(sync, '_git', lambda cwd, *args, **kw: calls.append((Path(cwd), args)) or real(cwd, *args, **kw))
    monkeypatch.setenv('GIT_DIR', str(checkout.here / '.git'))  # as inside a git hook
    base = tmp_path.as_posix() + '/'
    git(checkout.here, 'config', '--add', 'remote.origin.pushurl', 'short:third.git')
    git(checkout.here, 'config', '--add', 'remote.origin.pushurl', 'short:other.git')
    checkout('Stop', {'remote.origin.url': 'short:remote.git', f'url.{base}.insteadOf': 'short:'}, allow='file')
    monkeypatch.delenv('GIT_DIR')
    assert [git(tmp_path / name, 'show', 'wuwei/state:notes.md') for name in ('other.git', 'third.git')] == ['third'] * 2  # as the checkout spells them
    assert git(checkout.remote, 'show', 'wuwei/state:notes.md') == 'second'
    assert git(tmp_path / 'other.git', 'log', '-1', '--format=%ae %ce', 'wuwei/state') == 'global@example.org global@example.org'
    [(own, fetch)] = [call for call in calls if call[1][0] == 'fetch']
    assert {'killed', 'running', 'gone'} & {p.name for p in (home / '.wuwei-sync').iterdir()} == {'running'} and (home / '.wuwei-sync-personal' / 'objects').is_dir()
    assert own.parent == home / '.wuwei-sync' and not own.exists() and '--depth=1' in fetch
    assert git(checkout.here, 'config', 'core.bare') == 'false' and not git(checkout.here, 'for-each-ref', 'refs/remotes/origin/wuwei')
    sync.pull(checkout.here)  # a sync the user runs stays in the checkout, whole history and all
    assert git(checkout.here, 'rev-list', '--count', 'origin/wuwei/state') == '2'
