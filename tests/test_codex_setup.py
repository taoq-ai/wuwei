"""Saved settings for the wuwei@wuwei plugin in Codex 0.179.0."""

import hashlib
import json
import os
from pathlib import PureWindowsPath

import pytest
from wuwei import setup


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    home, root = tmp_path / 'user', tmp_path / 'work space'
    home.mkdir()
    root.mkdir()
    monkeypatch.setenv('CODEX_HOME', str(home))
    monkeypatch.setattr(setup.guards, 'origin', lambda cwd: None)
    return home, root.resolve()


def approvals():
    records = ''
    hooks = json.loads((setup.ws.PLUGIN / 'hooks/hooks.json').read_bytes())['hooks']
    for event in ('session_start', 'pre_tool_use', 'post_tool_use', 'subagent_stop', 'stop'):
        name = event.title().replace('_', '')
        declaration = hooks[name][0]['hooks'][0]
        command = declaration['commandWindows' if os.name == 'nt' else 'command']
        handler = {'type': 'command', 'command': command, 'timeout': 600, 'async': False}
        identity = json.dumps({'event_name': event, 'hooks': [handler]}, sort_keys=True, separators=(',', ':'))
        records += (f'[hooks.state."wuwei@wuwei:hooks/hooks.json:{event}:0:0"]\n'
                    f'trusted_hash = "sha256:{hashlib.sha256(identity.encode()).hexdigest()}"\n'
                    f'trusted_content_hash = "sha256:{"a" * 64}"\n')
    return records


def tree(home):
    return {p.relative_to(home): (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
            for p in (home, *home.rglob('*')) if p.exists()}


def check(workspace):
    home, root = workspace
    before = tree(home)
    lines = setup.init(root, codex=True)
    assert tree(home) == before
    rows = [(status, detail) for name, status, detail in setup.doctor(root) if name == 'codex']
    assert tree(home) == before
    assert all(status == 'warn' and 'in the config file' in detail and '\n' not in detail for status, detail in rows)
    assert [f'codex: {detail}' for _, detail in rows] == [line for line in lines if 'in the config file' in line]
    return [detail for _, detail in rows]


FIXES = {'hooks': '/hooks', 'project': 'trust_level = "trusted"', 'git': 'writable_roots', 'network': 'network_access = true'}


@pytest.mark.parametrize('missing', ['all', *FIXES, 'none'])
def test_saved_settings(workspace, missing):
    home, root = workspace
    if missing != 'all':
        config = 'sandbox_mode = "workspace-write"\n[sandbox_workspace_write]\n'
        if missing != 'network':
            config += 'network_access = true\n'
        if missing != 'git':
            config += f'writable_roots = [{json.dumps(str(root / ".git"))}]\n'
        level = 'untrusted' if missing == 'project' else 'trusted'
        config += f'[projects.{json.dumps(str(root))}]\ntrust_level = "{level}"\n'
        (home / 'config.toml').write_text(config + ('' if missing == 'hooks' else approvals()))
    expected = [v for k, v in FIXES.items() if missing in ('all', k)]
    lines = check(workspace)
    assert len(lines) == len(expected)
    assert all(any(value in line for line in lines) for value in expected)
    if missing in ('all', 'git'):
        assert any('.git' in line and 'sandbox_workspace_write' in line for line in lines)


@pytest.mark.parametrize('bad', ['[', 'a=1\na=2', 'hooks=[]', 'hooks.state."wuwei@wuwei:hooks/hooks.json:stop:0:0".enabled=1',
                                 'hooks.state."wuwei@wuwei:hooks/hooks.json:stop:0:0".trusted_hash=1', 'projects=false', 'sandbox_mode="other"',
                                 'sandbox_workspace_write.network_access=1', 'sandbox_workspace_write.writable_roots="bad"',
                                 'profile="work"\n[profiles.work]', None])
def test_unknown_config(workspace, bad):
    path = workspace[0] / 'config.toml'
    if bad is None:
        path.mkdir()
    else:
        path.write_text(bad)
    line, = check(workspace)
    assert 'cannot' in line and 'config.toml' in line


def test_trusted_workspace_overlay_and_session_profile(workspace):
    home, root = workspace
    base = f'[projects.{json.dumps(str(root))}]\ntrust_level="trusted"\n[sandbox_workspace_write]\nnetwork_access=true\n'
    (home / 'config.toml').write_text(base + approvals())
    (root / '.codex').mkdir()
    project = root / '.codex/config.toml'
    project.write_text('sandbox_workspace_write.writable_roots=["../.git"]')
    # Only --profile work would apply this override. Neither caller sees that flag.
    (home / 'work.config.toml').write_text('sandbox_mode="read-only"')
    assert check(workspace) == []
    project.write_text('sandbox_mode="read-only"')
    lines = check(workspace)
    assert len(lines) == 2 and all('sandbox_mode = "workspace-write"' in line for line in lines)
    project.write_text('sandbox_workspace_write.network_access=false')
    assert len(check(workspace)) == 2
    project.write_text('[')
    assert 'cannot' in check(workspace)[0]


def test_untrusted_project_cannot_approve_itself(workspace):
    home, root = workspace
    (home / 'config.toml').write_text('')
    (root / '.codex').mkdir()
    (root / '.codex/config.toml').write_text(f'sandbox_mode="danger-full-access"\n[projects.{json.dumps(str(root))}]\n'
                                            'trust_level="trusted"\n' + approvals())
    assert len(check(workspace)) == 4


@pytest.mark.parametrize('change', ['disabled', 'stale', 'partial', 'different content', 'other plugin'])
def test_hook_records(workspace, change):
    home, _ = workspace
    records = approvals()
    records = {'disabled': records + 'enabled=false', 'stale': records.replace(records.split('"')[3], 'sha256:' + 'f' * 64, 1),
               'partial': records.rsplit('[hooks', 1)[0], 'different content': records.replace('a'*64, 'b'*64, 1),
               'other plugin': records.replace('wuwei@wuwei', 'other@wuwei')}[change]
    (home / 'config.toml').write_text('sandbox_mode="danger-full-access"\n' + records)
    lines = check(workspace)
    assert len(lines) == 2 and any('/hooks' in line for line in lines)


def test_windows_project_paths(workspace):
    home, _ = workspace
    root = PureWindowsPath(r'C:\My Work')
    (home / 'config.toml').write_text(r"""[projects.'c:\my work']
trust_level='trusted'
[sandbox_workspace_write]
writable_roots=['C:\My Work\.git']
network_access=true
""" + approvals())
    assert not list(setup._codex_settings(root))


def test_no_codex(workspace, monkeypatch):
    home, root = workspace
    monkeypatch.delenv('CODEX_HOME')
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setenv('USERPROFILE', str(home))
    monkeypatch.setattr(setup.shutil, 'which', lambda name: None)
    setup.init(root)
    assert not any(name.startswith('codex') for name, *_ in setup.doctor(root))
    monkeypatch.setenv('CODEX_THREAD_ID', 'session')
    assert sum(name == 'codex' for name, *_ in setup.doctor(root)) == 4
    assert not (home / '.codex').exists()
    (home / '.codex').mkdir()
    (home / '.codex/config.toml').write_text('sandbox_mode="danger-full-access"')
    assert sum(name == 'codex' for name, *_ in setup.doctor(root)) == 2


@pytest.mark.skipif(not hasattr(os, 'mkfifo'), reason='POSIX pipe')
def test_doctor_does_not_wait_on_a_config_pipe(workspace, monkeypatch):
    home, root = workspace
    setup.init(root)
    pipe = home / 'config.toml'
    os.mkfifo(pipe)
    read = type(pipe).read_text

    def checked(path, *args, **kwargs):
        assert path != pipe
        return read(path, *args, **kwargs)

    monkeypatch.setattr(type(pipe), 'read_text', checked)
    assert any(name == 'codex' and 'cannot' in detail for name, _, detail in setup.doctor(root))
