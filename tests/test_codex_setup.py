"""What setup and doctor can observe inside a Codex session."""

import errno
import os
import subprocess
import sys
from pathlib import Path

import pytest
from wuwei import hook, setup, ws

HOOK = '/hooks'
TRUST = 'Project trust'
GIT = 'sandbox_workspace_write.writable_roots'
NET = 'sandbox_workspace_write.network_access'
ALL = (HOOK, TRUST, GIT, NET)
FLAG = 'CODEX_SANDBOX_NETWORK_DISABLED'


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    home, root = tmp_path / 'user', tmp_path / 'work space'
    home.mkdir()
    subprocess.run(['git', 'init', '-q', root], check=True)
    monkeypatch.setenv('CODEX_HOME', str(home))
    monkeypatch.setenv('CODEX_THREAD_ID', 'session')
    monkeypatch.delenv(FLAG, raising=False)
    setup.init(root)
    return home / 'config.toml', root.resolve()


def tree(path):
    return {p.relative_to(path): (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
            for p in (path, *path.rglob('*')) if p.exists()}


def check(root, config, missing, folder=None):
    folder = folder or root / '.git'
    project = root / '.codex/config.toml'
    for init in (False, True):
        before = tree(config.parent), tree(project), tree(folder)
        lines = setup.init(root, codex=True) if init else [line for _, _, line in setup.doctor(root)]
        after = tree(config.parent), tree(project), tree(folder)
        # Creating and unlinking the probe changes the common directory's own mtime.
        if GIT not in missing:
            after[2].pop(Path('.'))
            before[2].pop(Path('.'))
        assert before == after
        for key in ALL:
            matches = [line for line in lines if key in line]
            assert len(matches) == int(key in missing), lines
            if matches:
                line, = matches
                if key == HOOK:
                    assert 'five WUWEI hooks' in line and 'approve' in line
                elif key == TRUST:
                    assert 'not confirmed' in line and 'start Codex' in line and 'review' in line
                    assert '[projects' not in line
                else:
                    assert 'https://taoq-ai.github.io/wuwei/concepts/codex/' in line
                    assert str(folder) in line and 'metadata' in line if key == GIT else 'outbound' in line


def refuse_git(monkeypatch, root, error=errno.EACCES):
    def refuse(*, dir):
        assert os.path.samefile(dir, root / '.git')
        raise OSError(error, os.strerror(error))
    monkeypatch.setattr(setup.tempfile, 'NamedTemporaryFile', refuse)


def fire(root, session, **extra):
    hook.handle(root, 'PreToolUse', dict(session_id=session, tool_name='Bash', cwd=str(root),
                                         tool_input={'command': 'wuwei doctor'}, **extra))


def test_doctor_tracks_each_session(workspace, monkeypatch):
    _, root = workspace

    def hooks():
        return next((status, line) for name, status, line in setup.doctor(root) if name == 'hooks')

    assert 'no hook fired in this Codex session in the last 2 minutes' in hooks()[1]
    with monkeypatch.context() as other:
        other.setattr(sys, 'executable', 'other-python')
        fire(root, 'other')
    status, line = hooks()
    assert status == 'warn' and 'none is recorded for this Codex session' in line and HOOK in line
    fire(root, 'session')
    status, line = hooks()
    assert status == 'ok' and 'this Codex session' in line and sys.executable in line
    monkeypatch.delenv('CODEX_THREAD_ID')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    assert hooks()[0] == 'warn'
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'other')
    status, line = hooks()
    assert status == 'ok' and 'this Claude Code session' in line and 'other-python' in line
    monkeypatch.delenv('CLAUDE_CODE_SESSION_ID')
    status, line = hooks()
    assert status == 'ok' and 'session' not in line and sys.executable in line


def test_ambiguous_caller_cannot_use_the_terminal_stamp(workspace, monkeypatch):
    _, root = workspace
    fire(root, 'other')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'other')
    ws.cache_put(root, 'hook-seen', {'seen': ws.now().timestamp()})
    assert any(name == 'hooks' and status == 'warn' and HOOK in line for name, status, line in setup.doctor(root))


def test_released_stamp_only_confirms_workspace_activity(workspace, monkeypatch):
    _, root = workspace
    ws.cache_put(root, 'hook-seen', ws.now().timestamp())
    ws.cache_put(root, 'hook-python', 'older-python')
    for lines in (setup.init(root, codex=True), [line for name, status, line in setup.doctor(root) if name == 'hooks' and status == 'warn']):
        line, = [line for line in lines if HOOK in line]
        assert 'a hook fired in this workspace' in line and 'none is recorded for this Codex session' in line
        assert 'approved' in line and 'older WUWEI' in line and 'doors and attestations are off' not in line
    monkeypatch.delenv('CODEX_THREAD_ID')
    assert any(name == 'hooks' and status == 'ok' and 'under older-python' in line for name, status, line in setup.doctor(root))


@pytest.mark.parametrize('terminal', [True, False])
@pytest.mark.parametrize('bad', ['bad', True, float('nan'), float('inf'), -float('inf')])
def test_doctor_rejects_a_broken_timestamp(workspace, monkeypatch, terminal, bad):
    _, root = workspace
    if terminal:
        monkeypatch.delenv('CODEX_THREAD_ID')
    ws.cache_put(root, ws.hook_stamp(), bad if terminal else {'seen': bad})
    assert ('hooks', 'warn') in [(name, status) for name, status, _ in setup.doctor(root)]


def test_stamp_without_interpreter(workspace):
    _, root = workspace
    ws.cache_put(root, ws.hook_stamp(), {'seen': ws.now().timestamp()})
    assert any(name == 'hooks' and status == 'ok' and 'under' not in line for name, status, line in setup.doctor(root))


def test_doctor_prunes_expired_session_stamps(workspace):
    _, root = workspace
    fire(root, 'old')
    stamp, = (root / ws.DIR / 'cache').glob('hook-session-*.json')
    now = ws.now().timestamp()
    os.utime(stamp, (now - 180, now - 180))
    fire(root, 'session')
    assert stamp.exists()
    os.utime(stamp, (now - 86401, now - 86401))
    fire(root, 'new')
    assert not stamp.exists()


def test_existing_session_does_not_scan(workspace, monkeypatch):
    _, root = workspace
    fire(root, 'session')
    stamp = root / ws.DIR / 'cache' / (ws.hook_stamp() + '.json')
    os.utime(stamp, (1, 1))
    scans = []
    monkeypatch.setattr(ws, 'cache_prune', lambda *args: scans.append(args))
    fire(root, 'session')
    assert not scans


@pytest.mark.parametrize('missing', [(), (HOOK,), (TRUST,), (GIT,), (NET,), ALL],
                         ids=['ready', 'hooks', 'project', 'git', 'network', 'all'])
def test_session(workspace, monkeypatch, missing):
    config, root = workspace
    fire(root, 'session', transcript_path=str(ws.PROJECTS / 'session.jsonl'))
    if HOOK not in missing:
        fire(root, 'session')
    if TRUST in missing:
        config.write_text(f"[projects.'{root.as_posix()}']\ntrust_level='untrusted'\n", encoding='utf-8')
    else:
        config.write_text(f"[projects.'{root.as_posix()}/.']\ntrust_level='trusted'\n", encoding='utf-8')
    if NET in missing:
        monkeypatch.setenv(FLAG, '1')
    if GIT in missing:
        refuse_git(monkeypatch, root)
    check(root, config, missing)


@pytest.mark.parametrize('text', [None, '', '[', 'a=1\na=2', 'projects=1', '[projects.other]\ntrust_level="trusted"'])
def test_unconfirmed(workspace, text):
    config, root = workspace
    if text is not None:
        config.write_text(text)
    check(root, config, (HOOK, TRUST))


def test_other_projects(workspace, monkeypatch):
    config, root = workspace
    monkeypatch.chdir(root)
    config.write_text("[projects]\nother=1\n'.'={trust_level='trusted'}\n", encoding='utf-8')
    check(root, config, (HOOK, TRUST))
    config.write_text(f"[projects]\nother=1\n'{root.as_posix()}'={{trust_level='trusted'}}\n", encoding='utf-8')
    monkeypatch.setenv(FLAG, '0')
    check(root, config, (HOOK,))


def test_outside(workspace, monkeypatch):
    config, root = workspace
    monkeypatch.delenv('CODEX_THREAD_ID')
    monkeypatch.setenv(FLAG, '1')
    before = tree(config.parent), tree(root / '.git')
    assert all(name != 'codex' and '/hooks' not in line for name, _, line in setup.doctor(root))
    summary, = [line for line in setup.init(root, codex=True) if 'wuwei doctor' in line]
    assert all(word in summary for word in ('hook trust', 'project trust', '.git', 'network', 'inside Codex'))
    assert before == (tree(config.parent), tree(root / '.git'))


def test_linked_worktree(workspace, monkeypatch):
    config, root = workspace
    linked = root.parent / 'linked'
    subprocess.run(['git', '-C', root, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                    'commit', '--allow-empty', '-m', 'base'], check=True)
    subprocess.run(['git', '-C', root, 'worktree', 'add', '--detach', linked], check=True)
    setup.init(linked)
    refuse_git(monkeypatch, root)
    check(linked, config, (HOOK, TRUST, GIT), root / '.git')


@pytest.mark.skipif(os.name == 'nt' or os.getuid() == 0, reason='needs POSIX permission enforcement')
def test_read_only_git(workspace):
    config, root = workspace
    folder = root / '.git'
    mode = folder.stat().st_mode
    folder.chmod(0o555)
    try:
        check(root, config, (HOOK, TRUST, GIT))
    finally:
        folder.chmod(mode)


def test_read_only_file_system(workspace, monkeypatch):
    config, root = workspace
    refuse_git(monkeypatch, root, errno.EROFS)
    check(root, config, (HOOK, TRUST, GIT))


def test_full_disk(workspace, monkeypatch):
    config, root = workspace
    refuse_git(monkeypatch, root, errno.ENOSPC)
    check(root, config, (HOOK, TRUST))
    line, = [line for _, _, line in setup.doctor(root) if 'Git write' in line]
    assert 'check failed' in line and os.strerror(errno.ENOSPC) in line


@pytest.mark.skipif(os.name == 'nt' or os.getuid() == 0, reason='needs POSIX names and permission enforcement')
def test_folder_name_ending_in_a_space(workspace):
    config, root = workspace
    folder = root.parent / 'meta '
    subprocess.run(['git', 'init', '-q', '--separate-git-dir', folder, root], check=True)
    (root.parent / 'meta').mkdir()
    check(root, config, (HOOK, TRUST), folder)
    folder.chmod(0o555)
    try:
        check(root, config, (HOOK, TRUST, GIT), folder)
    finally:
        folder.chmod(0o755)


@pytest.mark.parametrize('bad', [b'\xff', b' ' * (1 << 20)], ids=['encoding', 'size'])
def test_invalid_or_oversized(workspace, bad):
    config, root = workspace
    config.write_bytes(bad + f"[projects.'{root.as_posix()}']\ntrust_level='trusted'".encode())
    check(root, config, (HOOK, TRUST))


@pytest.mark.skipif(not hasattr(os, 'mkfifo'), reason='POSIX pipe')
def test_pipe(workspace, monkeypatch):
    config, root = workspace
    original = os.open

    def swap(path, flags, *args, **kwargs):
        if str(path) == str(config):
            assert flags & os.O_NONBLOCK
            config.unlink()
            os.mkfifo(config)
        return original(path, flags, *args, **kwargs)

    config.touch()
    monkeypatch.setattr(os, 'open', swap)
    assert any(TRUST in detail for _, _, detail in setup.doctor(root))


@pytest.mark.skipif(os.name == 'nt', reason='symlink privilege')
def test_git_symlink(workspace, monkeypatch):
    config, root = workspace
    target = (root / '.git').rename(root.parent / 'elsewhere')
    (root / '.git').symlink_to(target, target_is_directory=True)
    refuse_git(monkeypatch, root)  # no write goes through the link
    check(root, config, (HOOK, TRUST))


def test_project_identity(workspace):
    config, root = workspace
    project = root / '.codex/config.toml'
    project.parent.mkdir()
    project.write_text('sandbox_mode="read-only"\n')
    alias = root.with_name(root.name.upper())
    if not alias.exists():
        alias.mkdir()
    config.write_text(f"[projects.'{alias.as_posix()}']\ntrust_level='trusted'\n", encoding='utf-8')
    check(root, config, (HOOK,) if alias.samefile(root) else (HOOK, TRUST))
