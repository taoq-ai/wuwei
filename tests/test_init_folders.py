import os
import sys

import pytest

from wuwei import __main__, setup, ws


def tree(root):
    return {p.relative_to(root): (p.lstat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
            for p in (root, *root.rglob('*'))}


def link(path, target, folder=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.symlink_to(target, target_is_directory=folder)
    except OSError as exc:
        pytest.skip(str(exc))


@pytest.fixture
def folders(tmp_path, monkeypatch):
    root, other = tmp_path / 'project', tmp_path / 'other'
    root.mkdir()
    other.mkdir()
    (other / 'keep').write_bytes(b'original')
    monkeypatch.setenv('OPENCODE_CONFIG_DIR', str(other / '.config/opencode'))
    monkeypatch.setattr(setup.guards, 'origin', lambda cwd: None)
    return root, other


def refused(root, other, path, capsys, *args):
    before = tree(other), tree(root)
    result = __main__.main(['init', str(root), *args])
    assert (tree(other), tree(root)) == before
    output = capsys.readouterr()
    assert result == 2 and not output.out and len(output.err.splitlines()) == 1
    assert repr(str(path))[1:-1] in output.err and 'Traceback' not in output.err
    return output.err


@pytest.mark.parametrize('name,flags', [
    ('.claude', []), ('.wuwei', []), ('.wuwei/ledger', []), ('.wuwei/cache', ['--rulesets']),
    ('.codex/agents', ['--codex']), ('.codex/rules', ['--codex']),
    ('.claude/skills/wuwei-run', ['--cloud']), ('.claude/agents', ['--cloud']),
    ('.claude/wuwei', ['--cloud']), ('.claude/wuwei/cli', ['--cloud']),
    ('.claude', ['--opencode']), ('.agents/skills', ['--opencode'])])
def test_init_checks_folders_first(folders, capsys, name, flags):
    if '--opencode' in flags and sys.platform != 'linux':
        pytest.skip('Linux only')
    root, other = folders
    link(root / name, other)
    refused(root, other, root / name, capsys, *flags)


@pytest.mark.parametrize('kind', ['file', 'unreadable', 'missing target', 'junction'])
def test_init_names_the_folder(folders, capsys, monkeypatch, kind):
    root, other = folders
    path = root / '.claude'
    if kind == 'file':
        path.touch(mode=0o755)
    elif kind == 'missing target':
        link(path, other / 'missing')
    elif kind == 'junction':
        if os.name != 'nt':
            pytest.skip('Windows only')
        import _winapi
        _winapi.CreateJunction(str(other), str(path))
    else:
        path.mkdir()
        access = os.access
        monkeypatch.setattr(os, 'access', lambda p, mode: p != path and access(p, mode))
    refused(root, other, path, capsys)


@pytest.mark.parametrize('mode', [{}, {'codex': True}, {'cloud': True}])
def test_init_twice(folders, mode):
    root, _ = folders
    setup.init(root, **mode)
    before = tree(root)
    setup.init(root, **mode)
    assert tree(root) == before


def test_local_folders_and_settings(folders):
    root, other = folders
    alias, local = root.parent / 'alias', root / 'local'
    local.mkdir()
    link(alias, root)
    link(root / '.claude', local)
    (other / 'settings').write_bytes(b'{"model":"mine"}')
    link(local / 'settings.json', other / 'settings', False)
    before = tree(other)
    setup.init(alias)
    assert tree(other) == before and (root / '.claude').is_symlink()
    assert not (local / 'settings.json').is_symlink() and 'mine' in (local / 'settings.json').read_text()


@pytest.mark.parametrize('name', ['agents/builder.md', 'skills/wuwei-run/SKILL.md'])
def test_cloud_replaces_files(folders, name):
    root, other = folders
    path = root / '.claude' / name
    link(path, other / 'keep', False)
    before = tree(other)
    setup.vendor(root)
    assert tree(other) == before and not path.is_symlink()


def test_upgrade_backup(folders):
    root, other = folders
    path = root / ws.DIR / 'config.0x.toml'
    link(path, other / 'new', False)
    (path.parent / 'config.toml').write_text('cap = 0')
    before = tree(other)
    setup.init(root)
    assert tree(other) == before and not path.is_symlink()


def test_ledger_file(folders, capsys):
    root, other = folders
    path = root / ws.DIR / 'ledger/abc.jsonl'
    link(path, other / 'keep', False)
    (root / ws.DIR / 'cache').mkdir()
    (root / ws.DIR / 'cache/clone').write_text('abc')
    refused(root, other, path, capsys)


def test_doctor_cache(folders, fake):
    root, other = folders
    ws.write_config(root, {'repos': ['o/r']})
    cache = root / ws.DIR / 'cache'
    link(cache, other)
    before = tree(other)
    setup.doctor(root)
    assert tree(other) == before
    cache.unlink()
    setup.doctor(root)
    assert list(cache.glob('default-*.json'))


def test_vendor_checks_folders_first(folders):
    root, other = folders
    link(root / '.claude', other)
    before = tree(other)
    with pytest.raises(ValueError, match=r"folder .*\.claude'"):
        setup.vendor(root)
    assert tree(other) == before


def test_settings_write_checks_parent(folders, monkeypatch):
    root, other = folders
    write = ws.atomic_write
    def move(path, data, base=None, *args):
        if path.name == 'settings.json':
            link(path.parent, other)
        write(path, data, base, *args)
    monkeypatch.setattr(ws, 'atomic_write', move)
    before = tree(other)
    with pytest.raises((OSError, ValueError)):
        setup.init(root)
    assert tree(other) == before


@pytest.mark.parametrize('kind', ['link', 'folder'])
def test_ledger_write_checks_file(folders, monkeypatch, kind):
    root, other = folders
    record = ws.record
    def move(root, event, data):
        path = root / ws.DIR / 'ledger' / f'{ws.clone(root)}.jsonl'
        if kind == 'folder':
            link(path.parent, other)
        else:
            link(path, other / 'keep', False)
        record(root, event, data)
    monkeypatch.setattr(ws, 'record', move)
    before = tree(other)
    with pytest.raises((ValueError, OSError)):
        setup.init(root)
    assert tree(other) == before


def test_matching_settings_keep_the_link(folders):
    root, other = folders
    path = setup.merge_settings(root)
    target = path.rename(other / 'settings')
    link(path, target, False)
    before = tree(other)
    setup.init(root)
    assert path.is_symlink() and tree(other) == before


def test_clone_file(folders, capsys):
    root, other = folders
    path = root / ws.DIR / 'cache/clone'
    link(path, other / 'keep', False)
    refused(root, other, path, capsys)


def test_gitignore_file(folders):
    root, other = folders
    path = root / ws.DIR / '.gitignore'
    link(path, other / 'missing', False)
    before = tree(other)
    setup.init(root)
    assert tree(other) == before and path.read_text() == setup.IGNORE


@pytest.mark.skipif(not hasattr(os, 'O_NOFOLLOW'), reason='requires O_NOFOLLOW')
def test_ledger_open_checks_file(folders, monkeypatch):
    root, other = folders
    def move(path, mode, **kwargs):
        if mode == 'a+':
            link(path, other / 'keep', False)
        return open(path, mode, **kwargs)
    monkeypatch.setattr(ws, 'open', move, raising=False)
    before = tree(other)
    with pytest.raises(OSError):
        setup.init(root)
    assert tree(other) == before


def test_workspace_writes_start_at_the_root(folders, monkeypatch, fake):
    from test_upgrade import workspace_034
    root, _ = folders
    workspace_034(root)
    with (root / ws.DIR / 'config.toml').open('a') as config:
        config.write('[shepherd]\nreview_channel = "reviews"\n')
    write, names = ws.atomic_write, set()
    def checked(path, data, base=None, *args):
        assert base == root.resolve(), path
        names.add(path.name)
        write(path, data, base, *args)
    monkeypatch.setattr(ws, 'atomic_write', checked)
    setup.init(root, codex=True, cloud=True)
    setup.doctor(root)
    assert {'config.toml', 'config.0x.toml', 'goals.md', 'standards.md', 'plan.json', 'clone', 'canary', '.gitignore',
            'settings.json', 'builder.toml', 'wuwei.rules', 'builder.md', 'SKILL.md', 'wuwei', 'default-acme__app.json'} <= names


@pytest.mark.parametrize('name,folder', [
    ('days/2026-01-01', True), ('days', True), ('memory', True), ('extra', True), ('days/2026-01-01/decisions', True),
    ('memory/goals.md', False), ('days/2026-01-01/goals.md', False), ('days/2026-01-01/state.json', False),
    ('days/2026-01-01/decisions/gate-quality-x.md', False), ('config.toml', False), ('standards.md', False), ('plan.json', False)])
def test_init_reads_only_the_workspace(folders, capsys, name, folder):
    root, other = folders
    (other / 'goals.md').write_text('Outcome: not ours')
    path = root / ws.DIR / name
    link(path, other if folder else other / 'goals.md', folder)
    assert f'{str(path)!r} leads outside' in refused(root, other, path, capsys)


@pytest.mark.parametrize('name', ['.claude/wuwei', '.claude/skills/wuwei'])
def test_cloud_keeps_a_linked_folder(folders, capsys, name):
    root, other = folders
    (root / 'tools').mkdir()
    (root / 'tools/mine').write_text('mine')
    link(root / name, root / 'tools')
    refused(root, other, root / name, capsys, '--cloud')


def test_cloud_works_below_a_linked_skills_folder(folders):
    root, _ = folders
    old = root / 'shared/wuwei/SKILL.md'
    old.parent.mkdir(parents=True)
    old.write_text('name: wuwei\n')
    link(root / '.claude/skills', root / 'shared')
    setup.init(root, cloud=True)
    assert not old.exists() and (root / 'shared/wuwei-run/SKILL.md').is_file()


def test_cloud_removes_a_stray_link(folders):
    root, other = folders
    setup.init(root, cloud=True)
    stray = root / '.claude/wuwei/cli/json'
    link(stray, root / '.claude/wuwei/cli/wuwei')
    before = tree(other)
    setup.init(root, cloud=True)
    assert not stray.is_symlink() and tree(other) == before and (root / '.claude/wuwei/cli/wuwei/ws.py').is_file()


def test_cloud_copies_no_settings_from_outside(folders, capsys):
    root, other = folders
    (other / 'settings').write_text('{"env": {"TOKEN": "mine"}}')
    link(root / '.claude/settings.json', other / 'settings', False)
    refused(root, other, root / '.claude/settings.json', capsys, '--cloud')


@pytest.mark.parametrize('name,data', [
    ('.claude/settings.json', b'[]'), ('.claude/settings.json', b'{"permissions": []}'), ('.claude/settings.json', b'{"a": '),
    ('.claude/settings.json', b'{"permissions": {"allow": "Read"}}'), ('.claude/settings.json', b'\xff'),
    ('.wuwei/config.toml', b'cap = '), ('.wuwei/config.toml', b'repos = 1'), ('.wuwei/config.toml', b'prioritisation = 2026-01-01'), ('.wuwei/config.toml', b'old = 1\nowner_paths = [2026-01-01]'), ('.wuwei/config.0x.toml', b'cap = '),
    ('.wuwei/ledger/abc.jsonl', b'\xff'), ('.wuwei/ledger.jsonl', b'\xff'), ('.wuwei/ledger/abc.jsonl', b'[' * 200000),
    ('.wuwei/plan.json', b'[' * 200000), ('.wuwei/cache/clone', b'\xff'), ('.wuwei/goals.md', b'\xff'), ('.wuwei/standards.md', b'\xff')])
def test_init_names_a_file_it_cannot_read(folders, capsys, name, data):
    root, other = folders
    path = root / name
    path.parent.mkdir(parents=True)
    path.write_bytes(data)
    refused(root, other, path, capsys)


@pytest.mark.parametrize('name,data', [
    ('.claude/settings.json', b'{"hooks": {"Stop": ["x"]}}'), ('.claude/settings.json', b'{"hooks": {"Stop": null}}'),
    ('.claude/skills/wuwei/SKILL.md', b'\xff')])
def test_cloud_names_a_file_it_cannot_read(folders, capsys, name, data):
    root, other = folders
    path = root / name
    path.parent.mkdir(parents=True)
    path.write_bytes(data)
    refused(root, other, path, capsys, '--cloud')


@pytest.mark.parametrize('name,data', [
    ('goals.md', b'\xff'), ('state.json', b'[1]'), ('state.json', b'{"items": [1]}'), ('state.json', b'{"items": {"A": {"approved_as": 1}}}'),
    ('lead.json', b'{"candidates": null}'), ('lead-2.json', b'{"candidates": 1}')])
def test_upgrade_names_a_day_file_it_cannot_use(folders, capsys, name, data):
    root, other = folders
    path = root / ws.DIR / 'days/2026-01-01' / name
    path.parent.mkdir(parents=True)
    path.write_bytes(data)
    before = tree(other)
    assert __main__.main(['init', str(root)]) == 2 and tree(other) == before
    error = capsys.readouterr().err
    assert len(error.splitlines()) == 1 and repr(str(path)) in error


def test_upgrade_names_the_plan_it_cannot_add_to(folders, capsys):
    root, _ = folders
    day = root / ws.DIR / 'days/2026-01-01'
    day.mkdir(parents=True)
    (day / 'state.json').write_text('{"items": {"B": {}}}')
    path = root / ws.DIR / 'plan.json'
    path.write_text('{"items": [{"id": "A", "score": "unset"}]}')
    assert __main__.main(['init', str(root)]) == 2
    error = capsys.readouterr().err
    assert len(error.splitlines()) == 1 and repr(str(path)) in error and 'state.json' not in error


def test_upgrade_skips_an_empty_day_goals_file(folders):
    root, _ = folders
    for day, text in (('2026-01-01', 'Outcome: ours'), ('2026-01-02', ' ')):
        path = root / ws.DIR / 'days' / day / 'goals.md'
        path.parent.mkdir(parents=True)
        path.write_text(text)
    setup.init(root)
    assert (root / ws.DIR / 'goals.md').read_text() == 'Outcome: ours'


def test_unused_files_do_not_stop_init(folders):
    root, _ = folders
    setup.init(root)
    goals = root / ws.DIR / 'goals.md'
    goals.write_text('Outcome: ours')
    (root / ws.DIR / 'draft.toml').write_text('cap = ')
    (root / ws.DIR / 'memory').mkdir()
    (root / ws.DIR / 'memory/goals.md').write_bytes(b'\xff')
    setup.init(root)
    assert goals.read_text() == 'Outcome: ours'


def test_plan_lock_link(folders, capsys):
    root, other = folders
    path = root / ws.DIR / 'cache/plan.lock'
    link(path, other / 'keep', False)
    refused(root, other, path, capsys)


def test_init_names_a_failed_write(folders, capsys, monkeypatch):
    root, _ = folders
    def full(path, *args):
        raise OSError(28, 'No space left on device', str(path))
    monkeypatch.setattr(ws, 'atomic_write', full)
    assert __main__.main(['init', str(root)]) == 2
    error = capsys.readouterr().err
    assert len(error.splitlines()) == 1 and 'config.toml' in error
