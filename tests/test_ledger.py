import contextlib
import json
import os
from pathlib import Path
import subprocess
import threading

import pytest

from conftest import stdin
from wuwei import ws


def test_ledger_chains_and_detects_a_rewrite(root):
    ws.record(root, 'ruling', {'text': 'always squash'})
    ws.record(root, 'attest', {'gate': 'quality'})
    assert ws.verify(root) == []
    path = root / ws.DIR / 'ledger' / f'{ws.clone(root)}.jsonl'
    path.write_text(path.read_text().replace('always squash', 'never squash'))
    assert ws.verify(root) == [f'ledger/{ws.clone(root)}.jsonl:1']


def test_config_keeps_only_the_seven_keys(root):
    (root / ws.DIR / 'config.toml').write_text('repos = ["a/b"]\nretired_key = 3\n')
    assert ws.config(root) == {**ws.DEFAULTS, 'repos': ['a/b']}
    ws.write_config(root, ws.raw_config(root))
    assert ws.config(root) == {**ws.DEFAULTS, 'repos': ['a/b']}


def test_config_set_parses_lists_and_switches(root):
    ws.set_config(root, 'owner_paths', 'infra/**, .github/**')
    ws.set_config(root, 'telemetry', 'off')
    data = ws.config(root)
    assert data['owner_paths'] == ['infra/**', '.github/**'] and data['telemetry'] is False


def test_config_reads_allow_as_a_list_of_names(root):
    assert ws.config(root)['allow'] == []
    assert ws.set_config(root, 'allow', 'admin-merge, auto-approve')['allow'] == ['admin-merge', 'auto-approve']
    (root / ws.DIR / 'config.toml').write_text('allow = "admin-merge"\n')
    assert ws.config(root)['allow'] == []  # only a list of names counts, never a bare string read by its letters
    ws.set_config(root, 'allow', '')
    assert 'allow' not in (root / ws.DIR / 'config.toml').read_text()  # an empty allow is never written


def test_ledger_rows_end_with_lf_on_every_platform(root):
    ws.record(root, 'note', {})
    ws.record(root, 'note', {})
    assert (root / ws.DIR / 'ledger' / f'{ws.clone(root)}.jsonl').read_bytes().count(b'\n') == 2 and ws.verify(root) == []
    assert b'\r' not in (root / ws.DIR / 'ledger' / f'{ws.clone(root)}.jsonl').read_bytes()


def test_ledger_rows_carry_their_format_version(root):
    assert ws.record(root, 'note', {})['v'] == ws.FORMAT


def _row(kind, ts):
    row = {'v': 1, 'ts': ts, 'kind': kind, 'data': {}, 'prev': ws.GENESIS}
    return json.dumps({**row, 'hash': ws._digest(row)}) + '\n'


def test_each_clone_chains_its_own_ledger_file_and_reads_every_file(root):
    (root / ws.DIR / 'ledger.jsonl').write_text(_row('old', '2020-01-01T00:00:00+00:00'))
    (root / ws.DIR / 'ledger').mkdir()
    (root / ws.DIR / 'ledger' / 'feedbeef.jsonl').write_text(_row('theirs', '2030-01-01T00:00:00+00:00'))
    first = ws.record(root, 'mine', {})
    second = ws.record(root, 'mine', {})
    assert first['prev'] == ws.GENESIS and second['prev'] == first['hash']
    assert [r['kind'] for r in ws.ledger(root)] == ['old', 'mine', 'mine', 'theirs']
    assert ws.verify(root) == []


def _append(root, n):
    for i in range(n):
        ws.record(root, 'seat.started', {'n': i})


def test_seats_starting_at_once_keep_one_chain(root):
    import multiprocessing
    ws.clone(root)
    procs = [multiprocessing.get_context('spawn').Process(target=_append, args=(root, 25)) for _ in range(8)]
    for proc in procs:
        proc.start()
    for proc in procs:
        proc.join()
    assert len(ws.ledger(root)) == 200
    assert ws.verify(root) == []


def test_the_projects_folder_follows_the_account_never_the_home_variables(tmp_path):
    import subprocess
    import sys
    env = {**os.environ, 'HOME': str(tmp_path), 'USERPROFILE': str(tmp_path), 'PYTHONPATH': str(Path(ws.__file__).parents[1])}
    said = subprocess.run([sys.executable, '-c', 'from wuwei import ws; print(ws.PROJECTS)'], env=env, capture_output=True, text=True, timeout=60)
    assert said.returncode == 0, said.stderr
    assert said.stdout.strip().endswith(os.path.join('.claude', 'projects')) and str(tmp_path) not in said.stdout


@pytest.fixture(params=['descriptors', 'names'])
def writes(request, monkeypatch):
    """atomic_write as each platform runs it: by folder descriptor (POSIX) or by checked name (Windows has no dir_fd)."""
    if request.param == 'names':
        monkeypatch.setattr(os, 'supports_dir_fd', set())
    elif os.mkdir not in os.supports_dir_fd:
        pytest.skip('this platform has no dir_fd: Windows writes by name')
    return request.param


def test_atomic_write_makes_its_folders_and_replaces_the_file(tmp_path, writes):
    ws.atomic_write(tmp_path / 'a' / 'b' / 'f.txt', 'one')
    ws.atomic_write(tmp_path / 'a' / 'b' / 'f.txt', b'two', tmp_path)
    ws.atomic_write(tmp_path / 'c' / 'd' / 'g.txt', 'three', tmp_path)
    assert (tmp_path / 'a' / 'b' / 'f.txt').read_bytes() == b'two' and (tmp_path / 'c' / 'd' / 'g.txt').read_text() == 'three'
    assert sorted(p.name for p in tmp_path.rglob('*') if p.is_file()) == ['f.txt', 'g.txt']


def test_atomic_write_never_writes_through_a_linked_folder_or_temporary_name(tmp_path, writes):
    outside = tmp_path / 'outside'
    outside.mkdir()
    (tmp_path / 'root').mkdir()
    (tmp_path / 'root' / 'linked').symlink_to(outside, target_is_directory=True)
    with pytest.raises(OSError):
        ws.atomic_write(tmp_path / 'root' / 'linked' / 'f.txt', 'x', tmp_path / 'root')
    (tmp_path / 'root' / '.f.txt.{}.{}.tmp'.format(os.getpid(), threading.get_ident())).symlink_to(outside / 'kept')
    (outside / 'kept').write_text('kept')
    ws.atomic_write(tmp_path / 'root' / 'f.txt', 'x', tmp_path / 'root')
    assert sorted(p.name for p in outside.iterdir()) == ['kept'] and (outside / 'kept').read_text() == 'kept'
    assert (tmp_path / 'root' / 'f.txt').read_text() == 'x'


@pytest.mark.skipif(os.name != 'nt', reason='Windows only: a held folder refuses a rename there; POSIX walks by descriptor instead')
def test_a_folder_a_windows_write_walks_is_never_renamed_mid_write(tmp_path, monkeypatch):
    folder, refused, real_open = tmp_path / 'a', [], os.open
    folder.mkdir()

    def at_temp(name, *args, **kwargs):  # the folder would be swapped for a link here
        try:
            folder.rename(tmp_path / 'moved')
        except OSError as exc:
            refused.append(exc)
        return real_open(name, *args, **kwargs)
    monkeypatch.setattr(ws.os, 'open', at_temp)
    ws.atomic_write(folder / 'f.txt', 'x', tmp_path)
    monkeypatch.undo()
    assert refused and (folder / 'f.txt').read_text() == 'x' and not (tmp_path / 'moved').exists()


def test_a_write_by_name_retries_a_replace_another_writer_holds_then_gives_up(tmp_path, monkeypatch):
    monkeypatch.setattr(os, 'supports_dir_fd', set())
    monkeypatch.setattr(ws.time, 'sleep', lambda seconds: None)
    real, calls = os.replace, []

    def busy(*args):  # Windows answers Access is denied while another thread replaces the same name
        calls.append(args)
        if len(calls) < 3 or (tmp_path / 'never').exists():
            raise PermissionError(13, 'Access is denied')
        return real(*args)
    monkeypatch.setattr(ws.os, 'replace', busy)
    ws.atomic_write(tmp_path / 'f.txt', 'x', tmp_path)
    assert len(calls) == 3 and (tmp_path / 'f.txt').read_text() == 'x'
    (tmp_path / 'never').mkdir()
    with pytest.raises(PermissionError):
        ws.atomic_write(tmp_path / 'f.txt', 'y', tmp_path)
    assert len(calls) == 8 and (tmp_path / 'f.txt').read_text() == 'x'


def test_of_two_racing_takes_one_wins_even_where_both_unlinks_succeed(root, monkeypatch):
    """Windows lets two racing unlinks of one file both succeed (each opens it sharing delete), so a claim takes the ledger lock."""
    import time
    entry, real, won = root / ws.DIR / 'cache' / 'answer-s1--x.json', Path.unlink, []
    ws.clone(root)  # one clone id, so one ledger file and one lock
    entry.write_text('{}')

    def windows_unlink(self, missing_ok=False):  # it checks, then removes: a racing caller between the two also succeeds
        there = self.exists()
        time.sleep(0.2)
        if not there:
            raise FileNotFoundError(self)
        real(self, missing_ok=True)
    monkeypatch.setattr(Path, 'unlink', windows_unlink)

    def take():
        with contextlib.suppress(OSError):
            won.append(ws.take(root, entry))
    calls = [threading.Thread(target=take) for _ in range(2)]
    for call in calls:
        call.start()
    for call in calls:
        call.join()
    assert len(won) == 1 and not entry.exists()


def _mine(root):
    path = root / ws.DIR / 'ledger' / f'{ws.clone(root)}.jsonl'
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def test_record_chains_past_a_last_line_that_is_not_a_row(root):
    bads = ('[1]', '5', 'null', '{"a": 1}', '{"hash": null}', '{"hash": 5}')
    for bad in bads:
        first = ws.record(root, 'note', {})
        with open(_mine(root), 'a', encoding='utf-8') as handle:
            handle.write(bad + '\n')
        assert ws.record(root, 'note', {})['prev'] == first['hash'], bad
    assert ws.verify(root) == [f'ledger/{_mine(root).name}:{3 * n + 2}' for n in range(len(bads))]


def test_readers_skip_rows_with_malformed_fields_and_verify_names_them(root):
    path = _mine(root)
    good = ws.record(root, 'note', {})
    bad = ['{"kind": [1]}', '{"ts": 5, "kind": "x"}', '{"ts": "2020-01-01", "kind": "note", "data": [1]}']
    with open(path, 'a', encoding='utf-8') as handle:
        handle.write('\n'.join(bad) + '\n')
    assert ws.ledger(root) == [good] and ws.rows(root, 'note') == [good] and ws.rows(root, 'x') == []
    assert ws.verify(root) == [f'ledger/{path.name}:{n}' for n in (2, 3, 4)]


def test_traces_skip_lines_that_are_not_rows(root):
    path = root / ws.DIR / 'traces.jsonl'
    path.write_text('[1]\n{"ts": 5}\nnot json\n{"ts": "2020-01-01T00:00:00+00:00", "tool": "Bash"}\n')
    assert ws.traces(root) == ws.traces(root, '2020-01-01') == [{'ts': '2020-01-01T00:00:00+00:00', 'tool': 'Bash'}]
    assert ws.traces(root, '2021-01-01') == []


def test_a_linked_cache_folder_is_never_read_written_or_pruned(root, tmp_path_factory):
    outside = tmp_path_factory.mktemp('outside')
    (outside / 'pr-x.json').write_text('{"kept": 1}')
    (root / ws.DIR / 'cache').symlink_to(outside, target_is_directory=True)
    assert ws.cache_get(root, 'pr-x', float('inf')) is None
    ws.cache_prune(root, -1, 'pr-*')
    assert ws.cache_put(root, 'board', 1) == 1
    assert sorted(path.name for path in outside.iterdir()) == ['pr-x.json']


def test_a_linked_cache_entry_reads_as_absent_and_is_never_pruned_through(root, tmp_path_factory):
    outside = tmp_path_factory.mktemp('outside') / 'secret.json'
    outside.write_text('{"secret": 1}')
    ws.cache_put(root, 'board', None)
    (root / ws.DIR / 'cache' / 'pr-x.json').symlink_to(outside)
    assert ws.cache_get(root, 'pr-x', float('inf')) is None
    ws.cache_prune(root, -1, 'pr-*')
    assert outside.read_text() == '{"secret": 1}'


@pytest.mark.parametrize('name', ['../esc', 'a/../../esc', '..//esc', 'a/./../../esc', 'a/b/../../../esc', '%2e%2e/esc', '/esc'])
def test_a_name_never_leaves_the_cache_folder(root, name):
    (root / ws.DIR / 'esc.json').write_text('1')
    assert ws.cache_put(root, name, 2) == 2 and ws.cache_get(root, name, float('inf')) is None
    with contextlib.suppress(NotImplementedError):  # glob refuses an absolute pattern: nothing is deleted
        ws.cache_prune(root, -1, name)
    assert (root / ws.DIR / 'esc.json').read_text() == '1' and [p.name for p in root.rglob('esc.json')] == ['esc.json']
    assert not list((root / ws.DIR / 'cache').glob('**/esc.json')) and not (root.parent / 'esc.json').exists()


def test_a_cache_folder_linked_to_itself_reads_as_empty(root):
    (root / ws.DIR / 'cache').symlink_to('cache')
    assert ws.cache_put(root, 'board', 1) == 1 and ws.cache_get(root, 'board', float('inf')) is None
    ws.cache_prune(root, -1, '*')


@pytest.mark.parametrize('op', ['get', 'put', 'prune'])
def test_a_linked_workspace_folder_is_never_read_written_or_pruned(tmp_path, op):
    root, outside = tmp_path / 'ws', tmp_path / 'outside'
    (outside / 'cache').mkdir(parents=True)
    (outside / 'cache' / 'pr-x.json').write_text('"secret"')
    root.mkdir()
    (root / ws.DIR).symlink_to(outside, target_is_directory=True)
    got = {'get': lambda: ws.cache_get(root, 'pr-x', float('inf')), 'put': lambda: ws.cache_put(root, 'pr-x', 'planted'),
           'prune': lambda: ws.cache_prune(root, -1, 'pr-*')}[op]()
    assert got != 'secret' and (outside / 'cache' / 'pr-x.json').read_text() == '"secret"'


@pytest.mark.parametrize('link', ['entry', 'folder'])
def test_a_linked_clone_id_never_steers_the_ledger(root, tmp_path_factory, link):
    outside = tmp_path_factory.mktemp('outside')
    (outside / 'clone').write_text('../../escape\n')
    if link == 'folder':
        (root / ws.DIR / 'cache').symlink_to(outside, target_is_directory=True)
    else:
        (root / ws.DIR / 'cache').mkdir()
        (root / ws.DIR / 'cache' / 'clone').symlink_to(outside / 'clone')
    with pytest.raises(OSError, match='link'):
        ws.record(root, 'probe', {})
    assert not list(root.rglob('*.jsonl')) and not list(outside.rglob('*.jsonl')) and (outside / 'clone').read_text() == '../../escape\n'


def test_a_clone_id_that_is_no_plain_token_is_replaced_and_the_ledger_stays_in_its_folder(root):
    (root / ws.DIR / 'cache').mkdir()
    (root / ws.DIR / 'cache' / 'clone').write_text('../../escape\n')
    ws.record(root, 'probe', {})
    assert [p.parent for p in root.rglob('*.jsonl')] == [root / ws.DIR / 'ledger'] and ws.clone(root).isalnum()


@pytest.mark.skipif(not hasattr(os, 'mkfifo'), reason='no FIFOs on this platform')
@pytest.mark.parametrize('kind', ['missing', 'folder', 'fifo', 'blank', 'text'])
def test_the_canary_reader_never_raises_or_blocks(root, kind):
    path = root / ws.DIR / 'canary'
    {'missing': lambda: None, 'folder': path.mkdir, 'fifo': lambda: os.mkfifo(path), 'blank': lambda: path.write_text(' \n'),
     'text': lambda: path.write_text(' wuwei-canary-1\n')}[kind]()
    read = threading.Thread(target=lambda: setattr(read, 'found', ws.canary(root)), daemon=True)
    read.start()
    read.join(2)  # a reader that opens the FIFO waits for a writer that never comes
    assert getattr(read, 'found', None) == ('wuwei-canary-1' if kind == 'text' else '')


def _worktree(main, linked):  # a real git checkout at main and a linked worktree of it at linked
    git = ['git', '-c', 'user.name=t', '-c', 'user.email=t@t', '-C', str(main)]
    for args in (['init', '-q'], ['commit', '-q', '--allow-empty', '-m', 'x'], ['worktree', 'add', '-q', str(linked)]):
        subprocess.run(git + args, check=True, capture_output=True)
    (linked / ws.DIR / 'verdicts').mkdir(parents=True)  # a stray folder a gate left with only verdicts
    (linked / 'src').mkdir()
    return linked


def test_a_linked_worktree_resolves_to_its_main_checkouts_workspace(root, tmp_path_factory, monkeypatch, capsys):
    from conftest import write_plan
    from wuwei import __main__, hook
    linked = _worktree(root, tmp_path_factory.mktemp('wt') / 'linked')
    write_plan(root, [{'id': 'I-1', 'title': 'change', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'status': 'open'}])
    (linked / 'src' / ws.DIR / 'verdicts').mkdir(parents=True)  # a stray in a worktree subfolder loses too
    assert ws.find(linked) == ws.find(linked / 'src') == ws.find(root) == root
    monkeypatch.chdir(linked / 'src')
    __main__.main(['plan', 'show', 'I-1'])
    assert '"id": "I-1"' in capsys.readouterr().out
    seen = []
    monkeypatch.setattr(hook, 'handle', lambda found, event, payload: seen.append(found))
    monkeypatch.setattr('sys.stdin', stdin({'cwd': str(linked)}))
    hook.main('PreToolUse')
    assert seen == [root] and ws.config(seen[0])['owner_paths'] == ['infra/**']


def test_a_stray_folder_with_no_config_in_a_checkout_below_the_workspace_never_takes_it_over(root):
    checkout = root / 'weft'
    checkout.mkdir()
    linked = _worktree(checkout, checkout / '.claude' / 'worktrees' / 'wt')
    (checkout / ws.DIR / 'verdicts').mkdir(parents=True)  # a gate's verdict written relative to its cwd (2026-12-09)
    assert ws.find(checkout) == ws.find(linked) == ws.find(linked / 'src') == root
    ws.write_config(checkout, ws.DEFAULTS)  # a real nested workspace still wins
    assert ws.find(checkout) == ws.find(linked) == ws.find(linked / 'src') == checkout


def test_a_stray_folder_in_a_main_checkout_outside_any_workspace_never_takes_its_worktree_from_the_workspace(root, tmp_path_factory):
    main = tmp_path_factory.mktemp('stray-main')
    linked = _worktree(main, root / 'wt')
    (main / ws.DIR / 'verdicts').mkdir(parents=True)
    assert ws.find(linked) == ws.find(linked / 'src') == root


def test_a_folder_holding_only_a_stray_names_the_missing_config(tmp_path, monkeypatch):
    from wuwei import __main__, setup
    (tmp_path / ws.DIR / 'verdicts').mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match=r'no \.wuwei/config\.toml here or above; run wuwei init'):
        __main__.main(['plan', 'show', 'I-1'])
    assert ('workspace', 'fail', 'no .wuwei/config.toml here or above: run wuwei init') in setup.doctor(ws.find())


def test_a_worktree_with_no_workspace_above_its_main_checkout_and_a_plain_folder_are_no_workspace(tmp_path_factory):
    main = tmp_path_factory.mktemp('bare-main')
    linked = _worktree(main, tmp_path_factory.mktemp('wt') / 'linked')
    assert ws.find(linked) is None and ws.find(linked / 'src') is None
    assert ws.find(tmp_path_factory.mktemp('outside')) is None


def _forge(folder, gitdir, commondir):  # a .git file and gitdir a seat could write by hand
    folder.mkdir(parents=True, exist_ok=True)
    (folder / '.git').write_text(f'gitdir: {gitdir}\n')
    gitdir.mkdir(parents=True, exist_ok=True)
    (gitdir / 'commondir').write_text(f'{commondir}\n')


def test_a_redirect_to_a_main_checkout_with_no_workspace_keeps_the_enclosing_workspace(root, tmp_path_factory):
    empty = tmp_path_factory.mktemp('empty')
    (empty / '.git').mkdir()
    _forge(root / 'cli', root / 'cli' / 'g', empty / '.git')  # a planted .git file in a workspace subfolder
    (root / 'cli' / ws.DIR / 'verdicts').mkdir(parents=True)
    other = _worktree(tmp_path_factory.mktemp('other'), root / 'wt')  # another repository's worktree inside the workspace
    assert ws.find(root / 'cli') == ws.find(other) == ws.find(other / 'src') == root


def test_the_nearest_worktree_names_the_workspace(root, tmp_path_factory):
    far = tmp_path_factory.mktemp('far')
    (far / ws.DIR).mkdir()
    ws.write_config(far, ws.DEFAULTS)
    (far / '.git').mkdir()
    outer = tmp_path_factory.mktemp('outer')
    _forge(outer, outer / 'g', far / '.git')  # an outer worktree of another workspace
    assert ws.find(outer) == far and ws.find(_worktree(root, outer / 'inner') / 'src') == root


PLANTED = ['.git', 'commondir', 'root-commondir', 'root-.git', 'undecodable-root-commondir', 'nul-root-commondir', 'undecodable-root-.git']


@pytest.mark.parametrize('target', ['empty', 'set-up'])
@pytest.mark.parametrize('git, planted, config', [(g, p, c) for g in (True, False) for p in PLANTED for c in (True, False)
                                                  if not (g and p.endswith('root-.git')) and (g or c)])
def test_a_redirect_planted_above_or_at_a_workspace_never_moves_it(tmp_path_factory, target, git, planted, config):
    # the gates' layouts: T, T2, T3 (above), E (a commondir at the root), F (a .git file at a plain root), Z1, Z2
    top, aim = tmp_path_factory.mktemp('top'), tmp_path_factory.mktemp('aim')
    (aim / '.git').mkdir()
    if target == 'set-up':  # a redirect followed would land in a real workspace
        (aim / ws.DIR).mkdir()
        ws.write_config(aim, ws.DEFAULTS)
    work = top / 'work'
    (work / 'sub').mkdir(parents=True)
    (work / ws.DIR).mkdir()
    if config:  # a set-up workspace ends the look-ahead
        ws.write_config(work, ws.DEFAULTS)
    if git:  # the repository alone ends it too, config or not
        subprocess.run(['git', 'init', '-q', str(work)], check=True, capture_output=True)
    if planted in ('.git', 'undecodable-root-commondir', 'nul-root-commondir', 'undecodable-root-.git'):
        _forge(top, top / 'g', aim / '.git')
    if planted == 'undecodable-root-.git':  # the read raises at the workspace, and the boundary still holds
        (work / '.git').write_bytes(b'gitdir: \xff\n')
    if planted == 'root-.git':
        _forge(work, work / 'g', aim / '.git')
    if planted in ('commondir', 'root-commondir'):  # a lone commondir: no .git file names it
        ((top if planted == 'commondir' else work) / 'commondir').write_text(f'{aim / ".git"}\n')
    if planted == 'undecodable-root-commondir':
        (work / 'commondir').write_bytes(b'\xff\xfe\n')
    if planted == 'nul-root-commondir':
        (work / 'commondir').write_text('a\0b\n')
    assert ws.find(work) == ws.find(work / 'sub') == (work if config else None)  # never aim


@pytest.mark.skipif(os.name == 'nt' or os.geteuid() == 0, reason='POSIX modes; root reads past them')
def test_a_cwd_past_path_max_or_below_an_unreadable_workspace_folder_never_raises(root):
    assert ws.find(root / '/'.join(['d' * 200] * 30)) == root  # a stat there fails with ENAMETOOLONG
    (root / 'sub' / ws.DIR).mkdir(parents=True)
    (root / 'sub' / ws.DIR).chmod(0)
    try:
        assert ws.find(root / 'sub' / 'deeper') == root / 'sub'  # a config it cannot check still counts: the hooks fail closed
    finally:
        (root / 'sub' / ws.DIR).chmod(0o755)


def test_a_worktree_whose_common_dir_is_not_named_git_keeps_the_old_search(tmp_path_factory):
    bare = tmp_path_factory.mktemp('bare')
    (bare / ws.DIR).mkdir()
    ws.write_config(bare, ws.DEFAULTS)
    (bare / 'repo.git').mkdir()
    linked = tmp_path_factory.mktemp('bwt') / 'linked'
    _forge(linked, linked / 'g', bare / 'repo.git')  # a bare repository's worktree
    (linked / ws.DIR).mkdir()
    ws.write_config(linked, ws.DEFAULTS)
    assert ws.find(linked) == linked


def test_a_git_workspace_cloned_inside_another_repositorys_worktree_is_its_own(tmp_path_factory):
    linked = _worktree(tmp_path_factory.mktemp('other'), tmp_path_factory.mktemp('wt') / 'linked')
    proj = linked / 'proj'
    subprocess.run(['git', 'init', '-q', str(proj)], check=True, capture_output=True)
    (proj / ws.DIR).mkdir()
    ws.write_config(proj, ws.DEFAULTS)
    assert ws.find(proj) == proj


def test_a_forged_commondir_loop_ends_at_the_enclosing_workspace(root):
    _forge(root / 'p', root / 'p' / 'g', root / 'p' / 'sub' / '.git')
    (root / 'p' / 'sub' / '.git').mkdir(parents=True)  # the commondir names a .git folder below the forged file
    assert ws.find(root / 'p' / 'sub') == ws.find(root / 'p') == root


@pytest.mark.skipif(not hasattr(os, 'mkfifo'), reason='no FIFOs on this platform')
@pytest.mark.parametrize('where', ['.git', 'commondir'])
def test_a_fifo_git_file_or_commondir_never_blocks_find(root, where):
    _forge(root / 'sub', root / 'sub' / 'g', root / '.git')
    target = root / 'sub' / ('.git' if where == '.git' else 'g/commondir')
    target.unlink()
    os.mkfifo(target)
    read = threading.Thread(target=lambda: setattr(read, 'found', ws.find(root / 'sub')), daemon=True)
    read.start()
    read.join(2)
    assert getattr(read, 'found', None) == root


@pytest.mark.parametrize('explicit', [True, False])
def test_atomic_write_refuses_a_parent_step_before_making_folders(tmp_path, writes, explicit):
    with pytest.raises(ValueError):
        ws.atomic_write(tmp_path / 'new' / '..' / 'file', 'data', *([tmp_path] if explicit else []))
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('native,host', [('CLAUDE_CODE_SESSION_ID', 'claude'), ('CODEX_THREAD_ID', 'codex')])
def test_nested_caller_identity(root, monkeypatch, native, host):
    def caller():
        row = ws.record(root, 'test', {})
        return row['host'], row['session']

    monkeypatch.setenv('AI_AGENT', 'opencode')
    assert caller() == ('cli', None)
    monkeypatch.setenv(native, 'inner')
    assert caller() == (host, 'inner')
    monkeypatch.setenv('OPENCODE_SESSION_ID', 'outer')
    assert caller() == ('opencode', 'outer')
    monkeypatch.setenv('OPENCODE_SESSION_ID', 'bad id')
    assert caller() == ('opencode', None)
    monkeypatch.setenv('OPENCODE_SESSION_ID', '')
    assert caller() == ('opencode', None)
    monkeypatch.delenv('OPENCODE_SESSION_ID')
    monkeypatch.setenv('OPENCODE', '1')
    assert caller() == ('opencode', None)
    monkeypatch.delenv('OPENCODE')
    assert caller() == (host, 'inner')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    monkeypatch.setenv('CODEX_THREAD_ID', 'two')
    assert caller() == ('unknown', None)


def test_host_tags_are_hashed_after_legacy_rows(root, monkeypatch):
    old = ws.record(root, 'plan.session', {'session': 'same'})
    path = root / ws.DIR / 'ledger' / f'{ws.clone(root)}.jsonl'
    for field in ('host', 'session'):
        old.pop(field, None)
    old['hash'] = ws._digest(old)
    path.write_text(json.dumps(old) + '\n')
    for key in ('CLAUDE_CODE_SESSION_ID', 'CODEX_THREAD_ID', 'OPENCODE_SESSION_ID'):
        with monkeypatch.context() as env:
            env.setenv(key, 'same')
            ws.record(root, 'test', {'session': 'other'})
    legacy, *rows = ws.ledger(root)
    assert legacy == old and not ws.verify(root)
    assert [(r['host'], r['session'], r['data']['session']) for r in rows] == [
        (host, 'same', 'other') for host in ('claude', 'codex', 'opencode')]
    path.write_text(path.read_text().replace('"claude"', '"codex"'))
    assert ws.verify(root) == [f'ledger/{ws.clone(root)}.jsonl:2']


def test_cli_call_keeps_initial_identity(root, monkeypatch):
    from wuwei import __main__ as cli

    def status(args):
        monkeypatch.setenv('CODEX_THREAD_ID', 'later')
        ws.record(root, 'test', {})

    monkeypatch.setattr(cli, 'cmd_status', status)
    monkeypatch.setenv('CODEX_THREAD_ID', 'first')
    cli.main(['status'])
    assert ws.rows(root, 'test')[0]['session'] == 'first'
    assert ws.caller() == ('codex', 'later')


@pytest.mark.parametrize('tail', ['empty', 'normal', 'complete', 'cut'])
def test_record_boundary(root, tail):
    ws.record(root, 'first', {})
    path = next((root / ws.DIR / 'ledger').glob('*.jsonl'))
    line = path.read_bytes()
    prefix = {'empty': b'', 'normal': line, 'complete': line[:-1], 'cut': line[:5]}[tail]
    path.write_bytes(prefix)
    row = ws.record(root, 'second', {})
    assert ws.ledger(root)[-1] == row
    assert path.read_bytes() == prefix + (b'\n' if tail in ('complete', 'cut') else b'') + (json.dumps(row, sort_keys=True) + '\n').encode()
    assert ws.verify(root) == ([f'ledger/{path.name}:1'] if tail == 'cut' else [])


def test_require_approval_cannot_be_removed_by_config(root):
    ws.set_config(root, 'allow', 'require-approval')
    with pytest.raises(ValueError, match='require-approval'):
        ws.set_config(root, 'allow', 'auto-merge')
    assert ws.config(root)['allow'] == ['require-approval']
