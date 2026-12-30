import datetime
import errno
import json
import os
import random
import tomllib
import re
import subprocess
import sys

import pytest

from conftest import stdin
from wuwei import plan, sync, ws


def git(cwd, *args):
    return subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def remote(tmp_path):
    bare = tmp_path / 'remote.git'
    git(tmp_path, 'init', '-q', '--bare', '-b', 'main', str(bare))
    seed = tmp_path / 'seed'
    git(tmp_path, 'clone', '-q', str(bare), str(seed))
    (seed / 'README.md').write_text('app\n')
    git(seed, 'add', '.')
    git(seed, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'init')
    git(seed, 'push', '-q', 'origin', 'main')
    return bare


def clone(remote, path):
    git(remote.parent, 'clone', '-q', str(remote), str(path))
    git(path, 'config', 'user.name', 'Owner')
    git(path, 'config', 'user.email', 'owner@example.com')
    return path


def workspace(path):
    (path / ws.DIR).mkdir()
    ws.write_config(path, {**ws.DEFAULTS, 'repos': ['acme/app']})
    return path


def test_a_fresh_clone_starts_where_the_last_session_stopped(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'plan.json').write_text('{"items": [{"id": "I-1"}]}\n')
    ws.record(a, 'plan.approved', {})
    ws.trace(a, {'tool': 'Bash'})
    assert sync.push(a).startswith('pushed')
    b = clone(remote, tmp_path / 'b')
    assert sync.restore(b) == b
    assert (b / ws.DIR / 'plan.json').read_text() == '{"items": [{"id": "I-1"}]}\n'
    assert [r['kind'] for r in ws.ledger(b)] == ['plan.approved']
    assert not (b / ws.DIR / 'traces.jsonl').exists()
    assert git(b, 'log', '--format=%s', 'main') == 'init'  # the working branch never carries the state


def test_a_clone_with_no_git_identity_commits_the_state_as_wuwei(remote, tmp_path, monkeypatch):
    a = workspace(clone(remote, tmp_path / 'a'))
    git(a, 'config', '--unset', 'user.email')
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', str(tmp_path / 'none'))
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    assert sync.push(a).startswith('pushed')
    assert git(a, 'log', '-1', '--format=%an <%ae>', 'origin/wuwei/state') == 'wuwei <wuwei@localhost>'


def test_a_binary_file_on_the_branch_pulls_byte_for_byte(remote, tmp_path):  # a PNG artifact once stopped every pull (0x89)
    png = b'\x89PNG\r\n\x1a\n\x00\xff binary'
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'artifacts').mkdir()
    (a / ws.DIR / 'artifacts' / 'shot.png').write_bytes(png)
    assert sync.push(a).startswith('pushed')
    b = workspace(clone(remote, tmp_path / 'b'))
    assert sync.pull(b).startswith('pulled')
    assert (b / ws.DIR / 'artifacts' / 'shot.png').read_bytes() == png


def test_two_clones_never_lose_each_others_ledger_rows(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    ws.record(a, 'from-a', {})
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    ws.record(b, 'from-b', {})
    sync.push(b)
    ws.record(a, 'from-a-again', {})
    sync.push(a)  # a never pulled b's row; it must not drop it
    c = clone(remote, tmp_path / 'c')
    sync.restore(c)
    assert sorted(r['kind'] for r in ws.ledger(c)) == ['from-a', 'from-a-again', 'from-b']
    assert ws.verify(c) == []


def test_a_file_changed_here_and_there_keeps_the_local_copy(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'notes.txt').write_text('v1')
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    (a / ws.DIR / 'notes.txt').write_text('v2')
    sync.push(a)
    assert 'notes.txt' not in sync.pull(b) and (b / ws.DIR / 'notes.txt').read_text() == 'v2'
    (a / ws.DIR / 'notes.txt').write_text('v3')
    sync.push(a)
    (b / ws.DIR / 'notes.txt').write_text('mine')
    assert 'kept local notes.txt' in sync.pull(b)
    assert (b / ws.DIR / 'notes.txt').read_text() == 'mine'


def test_nothing_new_pushes_nothing(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    sync.push(a)
    assert sync.push(a) == 'state already pushed'


def test_a_clone_holding_a_stray_folder_with_no_config_restores_the_workspace_into_it(remote, tmp_path):
    b, c = clone(remote, tmp_path / 'b'), clone(remote, tmp_path / 'c')
    (b / ws.DIR / 'verdicts').mkdir(parents=True)  # a gate's verdict written relative to its cwd
    assert sync.restore(b) is None is sync.restore(c)  # no state branch yet
    assert (b / ws.DIR / 'verdicts').is_dir() and not (c / ws.DIR).exists()  # the stray is never removed
    a = workspace(clone(remote, tmp_path / 'a'))
    ws.record(a, 'plan.approved', {})
    sync.push(a)
    assert sync.restore(b) == b == ws.find(b)
    assert [r['kind'] for r in ws.ledger(b)] == ['plan.approved'] and (b / ws.DIR / 'verdicts').is_dir()


def test_a_state_branch_with_no_config_restores_no_workspace(remote, tmp_path):
    a, b = workspace(clone(remote, tmp_path / 'a')), clone(remote, tmp_path / 'b')
    with (a / ws.DIR / 'config.toml').open('a') as f:
        f.write('# ghp_' + 'A1b2' * 9 + '\n')  # a token keeps config.toml off the branch
    ws.record(a, 'plan.approved', {})
    assert 'held config.toml' in sync.push(a)
    assert sync.restore(b) is None is ws.find(b) and not (b / ws.DIR).exists()  # restore and find agree


def test_outside_git_the_state_stays_local(root):
    assert 'state stays local' in sync.push(root)
    assert sync.restore(root) == root


def test_a_change_after_the_first_push_reaches_the_branch(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'notes.txt').write_text('v1')
    sync.push(a)
    (a / ws.DIR / 'notes.txt').write_text('v2')
    assert 'notes.txt' not in sync.pull(a) and (a / ws.DIR / 'notes.txt').read_text() == 'v2'
    assert sync.push(a).startswith('pushed')
    assert git(a, 'show', 'origin/wuwei/state:notes.txt') == 'v2'


def test_a_verdict_no_stop_masked_is_pushed_masked_and_pulls_back_clean(remote, tmp_path):
    """wuwei/state is public: a verdict a gate wrote but never named still reaches it with *** for a token and the canary."""
    a = workspace(clone(remote, tmp_path / 'a'))
    token, canary = 'ghp_' + 'A1b2' * 9, 'wuwei-canary-abcdef'
    (a / ws.DIR / 'canary').write_text(canary + '\n')
    (a / ws.DIR / 'verdicts' / 'x').mkdir(parents=True)
    (a / ws.DIR / 'verdicts' / 'x' / 'quality-abc1234.md').write_bytes(f'read {token} beside {canary}\n'.encode() + b'\xff')
    (a / ws.DIR / 'goals.md').write_text(f'not a verdict: {token}\n')
    assert 'held goals.md' in sync.push(a)  # any other file holding a token stays here (#1305)
    shown = subprocess.run(['git', 'show', 'origin/wuwei/state:verdicts/x/quality-abc1234.md'], cwd=a, capture_output=True, check=True).stdout
    assert shown == b'read *** beside ***\n\xff'
    assert 'goals.md' not in git(a, 'ls-tree', '-r', '--name-only', 'origin/wuwei/state')
    assert 'kept local' not in sync.pull(a) and sync.push(a).startswith('state already pushed')


def test_a_kept_local_copy_is_pushed(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'notes.txt').write_text('v1')
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    (a / ws.DIR / 'notes.txt').write_text('theirs')
    sync.push(a)
    (b / ws.DIR / 'notes.txt').write_text('mine')
    assert 'kept local notes.txt' in sync.pull(b)
    assert sync.push(b).startswith('pushed')
    assert git(b, 'show', 'origin/wuwei/state:notes.txt') == 'mine'


def test_a_pull_never_writes_through_a_link_planted_under_the_workspace(remote, tmp_path, monkeypatch, capsys):
    from wuwei import __main__ as cli
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'verdicts' / 'x').mkdir(parents=True)
    (a / ws.DIR / 'verdicts' / 'x' / 'quality-abc1234.md').write_text('verdict\n')
    sync.push(a)
    b = workspace(clone(remote, tmp_path / 'b'))
    ws.record(b, 'from-b', {})
    (b / ws.DIR / 'verdicts').mkdir()
    (b / ws.DIR / 'verdicts' / 'x').symlink_to(b / ws.DIR / 'ledger')
    monkeypatch.chdir(b)
    assert cli.main(['sync']) == 1  # the pull stops at the link and names the file it was writing, with no traceback
    assert (err := capsys.readouterr().err).startswith('wuwei sync: ') and '.wuwei/verdicts/x/quality-abc1234.md' in err
    assert sorted(p.name for p in (b / ws.DIR / 'ledger').iterdir()) == [f'{ws.clone(b)}.jsonl']


def test_an_unreachable_origin_fails_the_sync_and_names_the_read(remote, tmp_path, monkeypatch, capsys):
    from wuwei import __main__ as cli
    a = workspace(clone(remote, tmp_path / 'a'))
    sync.push(a)
    remote.rename(tmp_path / 'gone.git')  # unchanged local state, origin gone: never 'state already pushed'
    monkeypatch.chdir(a)
    assert cli.main(['sync']) == 1
    out, err = capsys.readouterr()
    assert 'already pushed' not in out and err.startswith('wuwei sync: cannot read wuwei/state from origin')


SCORES = {'value': 1, 'time': 1, 'risk': 1, 'size': 1}


def test_two_clones_that_each_add_an_item_both_keep_both(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    plan.add(a, 'I-1', 'first', 'G-1', 'acme/app', 'light', SCORES)
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    plan.add(a, 'A-2', 'from a', 'G-1', 'acme/app', 'light', SCORES)
    plan.add(b, 'B-2', 'from b', 'G-1', 'acme/app', 'light', SCORES)
    plan.mark(b, 'I-1', 'parked', 'b parks it')
    sync.push(a)
    assert sync.push(b).startswith('pushed')  # b never pulled a's item: the push merges it in, never drops it
    assert {i['id'] for i in plan.items(b)} == {'I-1', 'A-2', 'B-2'}
    assert sync.pull(a).startswith('pulled') and {i['id'] for i in plan.items(a)} == {'I-1', 'A-2', 'B-2'}
    assert plan.find(a, 'I-1')['status'] == 'parked'
    shown = json.loads(git(a, 'show', 'origin/' + ws.state_branch() + ':plan.json'))['items']
    assert {i['id'] for i in shown} == {'I-1', 'A-2', 'B-2'}


@pytest.mark.parametrize('first', ['a', 'b'])
def test_replies_and_follow_ups_made_in_two_clones_keep_distinct_ids(remote, tmp_path, first):  # #1353
    a = workspace(clone(remote, tmp_path / 'a'))
    sync.push(a)
    b = sync.restore(clone(remote, tmp_path / 'b'))
    made = [plan.owe(a, 'https://x/a', 'from a', 'Ana')['id'], plan.followup(a, 'close a', 'acme/app', 'G-1', 'a')['id'],
            plan.owe(b, 'https://x/b', 'from b', 'Bo')['id'], plan.followup(b, 'close b', 'acme/app', 'G-1', 'b')['id']]
    assert all(re.fullmatch(r'[RX]-[0-9]+', i) for i in made)  # the patterns weft parses
    clones = {'a': a, 'b': b}
    sync.push(clones[first])
    sync.push(clones['b' if first == 'a' else 'a'])
    sync.pull(clones[first])
    assert sorted(i['id'] for i in plan.items(a)) == sorted(i['id'] for i in plan.items(b)) == sorted(made)


def test_a_numbered_reply_done_in_another_clone_keeps_its_id_and_completion(remote, tmp_path):
    from conftest import write_plan
    a = workspace(clone(remote, tmp_path / 'a'))
    write_plan(a, [{'id': 'R-1', 'kind': 'reply', 'title': 'q', 'where': 'https://x/1', 'who': 'Ana', 'status': 'open'}])
    sync.push(a)
    b = sync.restore(clone(remote, tmp_path / 'b'))
    plan.mark(b, 'R-1', 'done', 'replied')
    sync.push(b)
    sync.pull(a)
    assert [(i['id'], i['status']) for i in plan.items(a)] == [('R-1', 'done')]


def test_the_newest_change_to_an_item_wins_whichever_clone_syncs_last(remote, tmp_path, monkeypatch):
    a = workspace(clone(remote, tmp_path / 'a'))
    plan.add(a, 'I-1', 'first', 'G-1', 'acme/app', 'light', SCORES)
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    now = ws.now()  # the stamps are clock reads: a coarse clock (Windows, 15 ms) gives both changes one stamp, and a tie keeps this clone's
    with monkeypatch.context() as m:  # monkeypatch.undo() would also undo the autouse offline fixtures
        m.setattr(ws, 'now', lambda: now + datetime.timedelta(minutes=1))
        plan.mark(b, 'I-1', 'parked', 'older change')
        m.setattr(ws, 'now', lambda: now + datetime.timedelta(minutes=2))
        plan.mark(a, 'I-1', 'dropped', 'newer change')
    sync.push(a)
    assert 'kept local' not in sync.pull(b)  # changed here and there: merged by item, the newer change wins
    assert plan.find(b, 'I-1')['reason'] == 'newer change'
    sync.push(b)
    assert json.loads(git(b, 'show', 'origin/' + ws.state_branch() + ':plan.json'))['items'][0]['reason'] == 'newer change'


def test_a_plan_change_stamps_only_the_items_it_changed(root, monkeypatch):
    import datetime
    plan.add(root, 'I-1', 'one', 'G-1', 'acme/app', 'light', SCORES)
    plan.add(root, 'I-2', 'two', 'G-1', 'acme/app', 'light', SCORES)
    first = {i['id']: i['changed'] for i in plan.items(root)}
    later = ws.now() + datetime.timedelta(minutes=5)
    monkeypatch.setattr(ws, 'now', lambda: later)
    plan.mark(root, 'I-2', 'parked', 'later')
    assert {i['id']: i['changed'] for i in plan.items(root)} == {'I-1': first['I-1'], 'I-2': later.isoformat()}
    newer = (later + datetime.timedelta(minutes=1)).isoformat()
    monkeypatch.setattr(ws, 'now', lambda: later + datetime.timedelta(minutes=9))
    assert plan.merge(root, json.dumps({'items': [{'id': 'I-1', 'title': 'theirs', 'changed': newer}]}))
    assert (plan.find(root, 'I-1')['title'], plan.find(root, 'I-1')['changed']) == ('theirs', newer)  # merged in, never stamped again


def test_on_a_tie_this_clones_item_stays(root):
    from conftest import write_plan
    write_plan(root, [{'id': 'I-1', 'title': 'mine', 'status': 'open'}])  # an item from before the stamps
    assert plan.merge(root, json.dumps({'items': [{'id': 'I-1', 'title': 'theirs', 'status': 'open'}, {'id': 'I-9', 'title': 'new'}]}))
    assert [(i['id'], i['title']) for i in plan.items(root)] == [('I-1', 'mine'), ('I-9', 'new')]


@pytest.mark.parametrize('theirs', [b'not json', b'{"items":[{"id":42}]}', b'{"items": ["I-1"]}', b'{"items": [{"title": "no id"}]}', b'[]',
                                    b'{"items": [{"id": "I-1", "changed": 5}]}', b'{"items": {"id": "I-1"}}'])
def test_a_plan_that_is_not_a_plan_is_never_merged(root, theirs):
    plan.add(root, 'I-1', 'one', 'G-1', 'acme/app', 'light', SCORES)
    before = (root / ws.DIR / 'plan.json').read_bytes()
    assert not plan.merge(root, theirs) and (root / ws.DIR / 'plan.json').read_bytes() == before


def hook_run(monkeypatch, event, cwd):
    from wuwei import hook
    monkeypatch.setenv('GIT_ALLOW_PROTOCOL', 'file')  # these origins are folders
    monkeypatch.setattr('sys.stdin', stdin({'cwd': str(cwd)}))
    return hook.main(event)


@pytest.mark.parametrize('env, vendored, runs', [
    ({'WUWEI_SYNC': '1'}, False, ['restore', 'push']),  # a host that asks for the sync
    ({}, False, []),  # a machine as today
    ({'WUWEI_SYNC': '1'}, True, []),  # the vendored copy stays for cloud sessions: the installed plugin acts
    ({'CLAUDE_CODE_REMOTE': 'true'}, True, ['restore', 'push']),
], ids=('host', 'off', 'vendored-host', 'cloud'))
def test_the_hook_syncs_on_a_host_that_sets_wuwei_sync(root, monkeypatch, env, vendored, runs):
    from wuwei import hook
    for name in ('WUWEI_SYNC', 'CLAUDE_CODE_REMOTE'):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(hook, 'VENDORED', vendored)
    ran = []
    monkeypatch.setattr(sync, 'restore', lambda cwd: ran.append('restore') or root)
    monkeypatch.setattr(sync, 'push', lambda r: ran.append('push'))
    assert hook_run(monkeypatch, 'SessionStart', root) == 0 and hook_run(monkeypatch, 'Stop', root) == 0
    assert ran == runs


def test_a_fresh_host_clone_is_restored_at_session_start(remote, tmp_path, monkeypatch):
    a = workspace(clone(remote, tmp_path / 'a'))
    plan.add(a, 'I-1', 'the first item', 'G-1', 'acme/app', 'light', SCORES)
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    monkeypatch.delenv('CLAUDE_CODE_REMOTE', raising=False)
    monkeypatch.setenv('WUWEI_SYNC', '1')
    hook_run(monkeypatch, 'SessionStart', b)
    assert [i['id'] for i in plan.items(b)] == [i['id'] for i in plan.items(a)] == ['I-1']


def test_a_failed_fetch_of_a_branch_origin_holds_still_fails_the_pull(remote, tmp_path, monkeypatch):
    a = workspace(clone(remote, tmp_path / 'a'))
    sync.push(a)
    real = sync._git
    monkeypatch.setattr(sync, '_git', lambda cwd, *args, **kw: (_ for _ in ()).throw(RuntimeError('fetch broke')) if args[0] == 'fetch' else real(cwd, *args, **kw))
    with pytest.raises(RuntimeError, match='cannot read wuwei/state from origin: fetch broke'):
        sync.pull(a)  # origin advertises the exact branch


def test_a_host_session_start_names_an_unreachable_origin_and_fails_open(remote, tmp_path, monkeypatch, capsys):
    b = clone(remote, tmp_path / 'b')
    remote.rename(tmp_path / 'gone.git')
    monkeypatch.delenv('CLAUDE_CODE_REMOTE', raising=False)
    monkeypatch.setenv('WUWEI_SYNC', '1')
    assert hook_run(monkeypatch, 'SessionStart', b) == 0
    assert 'cannot read wuwei/state from origin' in capsys.readouterr().err and not (b / ws.DIR).exists()


@pytest.mark.parametrize('name', ['goals.md', 'standards.md'])
def test_a_push_never_overwrites_an_owner_edit_made_on_the_branch(remote, tmp_path, name):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / name).write_text('v1\n')
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    (a / ws.DIR / name).write_text('edited on GitHub\n')
    sync.push(a)
    ws.record(b, 'from-b', {})
    assert sync.push(b).startswith('pushed')  # a Stop before any pull: the stale copy stays here
    assert git(b, 'show', f'origin/wuwei/state:{name}') == 'edited on GitHub'
    assert f'ledger/{ws.clone(b)}.jsonl' in git(b, 'ls-tree', '-r', '--name-only', 'origin/wuwei/state')
    sync.pull(b)
    assert (b / ws.DIR / name).read_text() == 'edited on GitHub\n'


@pytest.mark.parametrize('name', ['goals.md', 'standards.md'])
def test_an_owner_file_edited_on_both_sides_before_a_push_is_named_at_the_next_pull(remote, tmp_path, name):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / name).write_text('v1\n')
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    (a / ws.DIR / name).write_text('edited on GitHub\n')
    sync.push(a)
    (b / ws.DIR / name).write_text('a host edit\n')
    assert sync.push(b).startswith('pushed')
    assert git(b, 'show', f'origin/wuwei/state:{name}') == 'edited on GitHub'
    assert f'took the branch copy of {name}' in sync.pull(b)
    assert (b / ws.DIR / name).read_text() == 'edited on GitHub\n'


def test_a_host_session_names_what_its_sync_held_or_took(remote, tmp_path, monkeypatch, capsys):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'goals.md').write_text('v1\n')
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    (a / ws.DIR / 'goals.md').write_text('edited on GitHub\n')
    sync.push(a)
    (b / ws.DIR / 'goals.md').write_text('a host edit\n')
    (b / ws.DIR / 'notes.md').write_text('ghp_' + 'A1b2' * 9 + '\n')
    monkeypatch.delenv('CLAUDE_CODE_REMOTE', raising=False)
    monkeypatch.setenv('WUWEI_SYNC', '1')
    hook_run(monkeypatch, 'SessionStart', b)
    assert 'took the branch copy of goals.md' in capsys.readouterr().err
    hook_run(monkeypatch, 'Stop', b)
    assert 'held notes.md' in capsys.readouterr().err


def test_a_config_changed_on_the_branch_is_never_taken(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    mine = (b / ws.DIR / 'config.toml').read_text()
    (a / ws.DIR / 'config.toml').write_text(mine + 'allow = ["admin-merge"]\n')
    sync.push(a)
    theirs = git(a, 'show', 'origin/wuwei/state:config.toml')
    ws.record(b, 'before-pull', {})
    assert sync.push(b).startswith('pushed') and git(b, 'show', 'origin/wuwei/state:config.toml') == theirs  # a Stop before the pull
    note = sync.pull(b)
    assert (b / ws.DIR / 'config.toml').read_text() == mine and 'kept local config.toml' in note
    ws.record(b, 'after-pull', {})
    assert sync.push(b).startswith('pushed') and git(b, 'show', 'origin/wuwei/state:config.toml') == theirs  # neither side clobbers the other
    assert 'kept local config.toml' in sync.pull(b) and (b / ws.DIR / 'config.toml').read_text() == mine


def test_a_push_never_follows_a_link_under_the_workspace(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    (tmp_path / '.npmrc').write_text('//registry.npmjs.org/:_authToken=npm_secret\n')
    (a / ws.DIR / 'notes.md').symlink_to(tmp_path / '.npmrc')
    (a / ws.DIR / 'goals.md').write_text('ship it\n')
    assert sync.push(a).startswith('pushed')
    pushed = git(a, 'ls-tree', '-r', '--name-only', 'origin/wuwei/state').splitlines()
    assert 'goals.md' in pushed and 'notes.md' not in pushed


@pytest.mark.parametrize('name', ['goals.md', 'standards.md'])
def test_an_owner_file_changed_on_the_branch_takes_the_branch_copy(remote, tmp_path, name):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / name).write_text('v1\n')
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    (a / ws.DIR / name).write_text('edited on GitHub\n')
    (a / ws.DIR / 'retro.md').write_text('theirs\n')
    sync.push(a)
    (b / ws.DIR / name).write_text('a host edit\n')
    (b / ws.DIR / 'retro.md').write_text('mine\n')
    note = sync.pull(b)
    assert (b / ws.DIR / name).read_text() == 'edited on GitHub\n' and f'took the branch copy of {name}' in note
    assert (b / ws.DIR / 'retro.md').read_text() == 'mine\n' and 'kept local retro.md' in note  # any other file as today


def test_a_push_never_sends_a_file_holding_a_token_or_the_canary(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    canary = 'wuwei-canary-abcdef'
    (a / ws.DIR / 'canary').write_text(canary + '\n')
    (a / ws.DIR / 'credentials').mkdir()
    (a / ws.DIR / 'credentials' / 'gh').write_text('ghp_' + 'A1b2' * 9 + '\n')
    (a / ws.DIR / 'env').write_text(f'X={canary}\n')
    (a / ws.DIR / 'goals.md').write_text('ship it\n')
    note = sync.push(a)
    assert note.startswith('pushed') and 'held credentials/gh, env' in note
    pushed = git(a, 'ls-tree', '-r', '--name-only', 'origin/wuwei/state').splitlines()
    assert 'goals.md' in pushed and 'config.toml' in pushed and not {'credentials/gh', 'env'} & set(pushed)
    assert (a / ws.DIR / 'env').read_text() == f'X={canary}\n'  # never deleted here
    (a / ws.DIR / 'goals.md').write_text(f'ship {canary}\n')
    assert 'held credentials/gh, env, goals.md' in sync.push(a)
    assert 'branch copy' not in sync.pull(a) and (a / ws.DIR / 'goals.md').read_text() == f'ship {canary}\n'  # a held owner file is not taken back
    assert git(a, 'show', 'origin/wuwei/state:goals.md') == 'ship it'
    ws.record(a, 'beside-a-held-file', {})  # a push that sends something keeps the held file's synced digest
    assert sync.push(a).startswith('pushed') and 'branch copy' not in sync.pull(a)
    assert (a / ws.DIR / 'goals.md').read_text() == f'ship {canary}\n'


def test_a_push_after_a_plan_merge_still_holds_a_file_with_a_token(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    plan.add(a, 'I-1', 'one', 'G-1', 'acme/app', 'light', SCORES)
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    plan.add(a, 'I-2', 'two', 'G-1', 'acme/app', 'light', SCORES)
    sync.push(a)
    (b / ws.DIR / 'env').write_text('TOKEN=ghp_' + 'A1b2' * 9 + '\n')
    ws.record(b, 'from-b', {})
    assert 'held env' in sync.push(b)  # the branch plan changed since b's pull: the push merges it first
    assert 'env' not in git(b, 'ls-tree', '-r', '--name-only', 'origin/wuwei/state').splitlines()
    assert [i['id'] for i in plan.items(b)] == ['I-1', 'I-2']


def test_a_configured_state_branch_starts_empty_and_carries_the_state(remote, tmp_path, monkeypatch):
    """WUWEI_STATE_BRANCH names the state branch: the first sync creates it from an empty tree, never from main."""
    monkeypatch.setenv('WUWEI_STATE_BRANCH', 'wuwei/state-alice')
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'plan.json').write_text('{"items": [{"id": "I-1"}]}\n')
    assert sync.pull(a) == 'no wuwei/state-alice branch yet'
    assert sync.push(a) == 'pushed .wuwei/ to wuwei/state-alice'
    assert git(a, 'rev-list', '--count', 'origin/wuwei/state-alice') == '1'
    assert 'README.md' not in git(a, 'ls-tree', '-r', '--name-only', 'origin/wuwei/state-alice')
    assert git(a, 'ls-remote', '--heads', 'origin', 'wuwei/state') == ''
    b = clone(remote, tmp_path / 'b')
    assert sync.restore(b) == b and (b / ws.DIR / 'plan.json').read_text() == '{"items": [{"id": "I-1"}]}\n'
    (b / ws.DIR / 'goals.md').write_text('next\n')
    assert sync.push(b) == 'pushed .wuwei/ to wuwei/state-alice'
    assert git(b, 'rev-list', '--count', 'origin/wuwei/state-alice') == '2'  # the second push builds on the first


@pytest.mark.parametrize('step', [sync.pull, sync.push])
def test_a_state_branch_under_wuwei_state_is_refused_with_the_reason(remote, tmp_path, monkeypatch, step):
    monkeypatch.setenv('WUWEI_STATE_BRANCH', 'wuwei/state/alice')
    a = workspace(clone(remote, tmp_path / 'a'))
    with pytest.raises(RuntimeError, match='git cannot hold wuwei/state and wuwei/state/<x> together'):
        step(a)


@pytest.mark.parametrize('name', ['main', 'refs/heads/wuwei/state', 'wuwei/state-', 'wuwei/state--x', 'wuwei/state-a/b',
                                  'wuwei/state-a..b', 'wuwei/statex', 'wuwei/state-a b', ' wuwei/state', 'wuwei/state-a\n'])
def test_a_state_branch_outside_wuwei_state_dash_name_is_refused(monkeypatch, name):
    monkeypatch.setenv('WUWEI_STATE_BRANCH', name)
    with pytest.raises(RuntimeError, match='only wuwei/state or wuwei/state-<name>'):
        ws.state_branch()


@pytest.mark.parametrize('name', ['wuwei/state', 'wuwei/state-alice', 'wuwei/state-a.b_C-9'])
def test_a_state_branch_named_wuwei_state_dash_name_is_taken(monkeypatch, name):
    monkeypatch.setenv('WUWEI_STATE_BRANCH', name)
    assert ws.state_branch() == name


def test_an_empty_state_branch_setting_is_wuwei_state(monkeypatch):
    monkeypatch.setenv('WUWEI_STATE_BRANCH', '')
    assert ws.state_branch() == 'wuwei/state'


@pytest.mark.parametrize('existing', [False, True])
def test_pull_refuses_numeric_id_without_losing_lane(remote, tmp_path, monkeypatch, existing):
    from wuwei import hook
    a = clone(remote, tmp_path / 'a')
    (a / 'plan.json').write_text(json.dumps(dict(items=[dict(id=42)])))
    git(a, 'add', 'plan.json')
    git(a, 'commit', '-qm', 'invalid plan')
    git(a, 'push', 'origin', 'HEAD:refs/heads/' + ws.state_branch())
    b = workspace(clone(remote, tmp_path / 'b'))
    path = b / ws.DIR / 'plan.json'
    if existing:
        plan.add(b, 'I-1', 'one', 'G-1', '', 'light', SCORES, lane='red')
        before = path.read_bytes()
    with pytest.raises(ValueError, match='item ID'):
        sync.pull(b)
    if existing:
        assert path.read_bytes() == before
        with pytest.raises(ValueError, match='plan.json'):
            sync.push(b)
        monkeypatch.setenv('WUWEI_LANE', 'blue')
        call = dict(tool_name='Agent', tool_input=dict(subagent_type='builder', prompt='Item: I-1'))
        assert 'lane red' in str(hook.handle(b, 'PreToolUse', call))
    else:
        assert not path.exists()


def test_push_refuses_numeric_id(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'plan.json').write_text(json.dumps(dict(items=[dict(id=42)])))
    with pytest.raises(ValueError, match='item ID'):
        sync.push(a)
    assert not git(a, 'ls-remote', '--heads', 'origin', ws.state_branch())


def state_tree(remote, names, folders=(), links=(), data=b'state'):
    blob = bytes.fromhex(sync._text(remote, 'hash-object', '-w', '--stdin', data=data))

    def tree(entries):
        raw = b''.join(mode + b' ' + name.encode(errors='surrogateescape') + b'\0' + oid for name, mode, oid in sorted(entries, key=lambda e: e[0] + ('/' if e[1] == b'40000' else '')))
        return sync._text(remote, 'hash-object', '-t', 'tree', '-w', '--stdin', '--literally', data=raw)

    child = bytes.fromhex(tree([('escaped', b'100644', blob)]))
    top = tree([(name, b'40000', child) for name in folders] +
               [(name, b'100644', blob) for name in names] +
               [(name, b'160000', bytes.fromhex(git(remote, 'rev-parse', 'main'))) for name in links])
    commit = git(remote, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit-tree', top, '-m', 'state')
    git(remote, 'update-ref', 'refs/heads/wuwei/state', commit)


@pytest.mark.parametrize('folders, other', [
    (['..', '.', '.git', '.GiT', 'C:'], []),
    ([], ['a\\b', 'D:relative', 'a//b', '/absolute']),
    ([], ['x/../../escaped', 'verdicts/.git/config']),
    ([], ['bad\udcff', 'line\n\x1b']),
])
def test_pull_takes_only_plain_synced_names(remote, tmp_path, folders, other):
    root = workspace(clone(remote, tmp_path / 'a'))
    state_tree(remote, [*other, 'notes.md', 'café.md'], folders)
    note = sync.pull(root)
    assert not (root / 'escaped').exists()
    assert set(sync.files(root)) == {'config.toml', 'notes.md', 'café.md'}
    assert (root / ws.DIR / 'café.md').read_bytes() == b'state'
    assert set(ws.cache_get(root, 'sync', float('inf'))) == {'notes.md', 'café.md'}
    assert note.split('; skipped ')[1].split(', ') == [n if n.isprintable() else ascii(n) for n in sorted(other + [f'{name}/escaped' for name in folders])]


def test_pull_and_push_leave_local_names_alone(remote, tmp_path):
    a = clone(remote, tmp_path / 'a')
    git(a, 'switch', '-qc', 'wuwei/state')
    names = ['cache/x', 'canary', 'plan.html', 'handover.md', 'executable', 'traces.jsonl']
    (a / 'cache').mkdir()
    for name in names:
        (a / name).write_text('branch')
    git(a, 'add', '-f', *names)
    git(a, 'commit', '-qm', 'state')
    git(a, 'push', '-q', 'origin', 'wuwei/state')
    b = workspace(clone(remote, tmp_path / 'b'))
    base = b / ws.DIR
    (base / 'canary').write_text('local')
    note = sync.pull(b)
    assert (base / 'canary').read_text() == 'local'
    for name in names:
        assert note.count(name) == 1
        if name != 'canary':
            assert not (base / name).exists()
    assert set(ws.cache_get(b, 'sync', float('inf'))) == {'README.md'}
    assert sync.push(b).startswith('pushed')
    for name in names:
        assert git(remote, 'show', f'wuwei/state:{name}') == 'branch'


def test_sync_compares_names_without_case():
    for name in ['Executable', 'Canary', 'Cache/x', 'PLAN.HTML', 'Traces.jsonl', 'traceſ.jsonl', 'cache./x', 'Config.toml. ']:
        assert not sync._plain(name)
    assert sync._fold('Config.toml') == sync._fold('config.toml')


def test_sync_bounds_each_name_and_lists_them_all():
    names = ['a\n\x1b', 'b' * 100, 'c', 'd', 'e', 'f', 'g']
    assert sync._names(names) == ", ".join(ascii(n)[:80] for n in names[:2]) + ', c, d, e, f, g'


@pytest.mark.parametrize('upgraded', [False, True])
def test_push_leaves_a_skipped_branch_copy_alone(remote, tmp_path, upgraded):
    root = workspace(clone(remote, tmp_path / 'a'))
    name = 'Plan.html' if root.drive else 'C:note'
    path = root / ws.DIR / name
    if upgraded:
        path.write_bytes(b'old')
        ws.cache_put(root, 'sync', sync._digests({name: b'old'}))
    state_tree(remote, [name])
    assert name in sync.pull(root)
    assert path.exists() == upgraded
    (root / ws.DIR / 'ordinary').write_text('new')
    assert sync.push(root).startswith('pushed')
    assert git(remote, 'show', f'wuwei/state:{name}') == 'state'
    assert git(remote, 'show', 'wuwei/state:ordinary') == 'new'
    state_tree(remote, ['renamed'])
    sync.pull(root)
    (root / ws.DIR / 'ordinary').write_text('again')
    note = sync.push(root)
    assert name not in git(remote, 'ls-tree', '-r', '--name-only', 'wuwei/state').splitlines()
    assert not upgraded or name in note
    assert git(remote, 'show', 'wuwei/state:ordinary') == 'again'


def test_pull_skips_gitlinks_and_long_components(remote, tmp_path):
    root = workspace(clone(remote, tmp_path / 'a'))
    state_tree(remote, ['a' * 300, 'notes.md'], links=['module'])
    note = sync.pull(root)
    assert "module" in note and 'a' * 79 in note
    assert (root / ws.DIR / 'notes.md').read_bytes() == b'state'
    assert set(ws.cache_get(root, 'sync', float('inf'))) == {'notes.md'}


@pytest.mark.parametrize('winerror', [123, 206, None])
def test_pull_skips_invalid_names(remote, tmp_path, monkeypatch, winerror):
    root = workspace(clone(remote, tmp_path / 'a'))
    state_tree(remote, ['invalid', 'notes.md'])
    write = ws.atomic_write

    def checked(path, *args):
        if path.name == 'invalid':
            error = OSError(errno.EINVAL if winerror is None else errno.ENOENT, 'invalid name')
            error.winerror = winerror
            raise error
        write(path, *args)

    monkeypatch.setattr(ws, 'atomic_write', checked)
    assert 'invalid' in sync.pull(root)
    assert set(ws.cache_get(root, 'sync', float('inf'))) == {'notes.md'}
    assert (root / ws.DIR / 'notes.md').read_bytes() == b'state'


def test_local_files_replace_gitlinks(remote, tmp_path):
    root = workspace(clone(remote, tmp_path / 'a'))
    ws.record(root, 'local', {})
    base = root / ws.DIR
    (base / 'verdicts/I-1').mkdir(parents=True)
    (base / 'verdicts/I-1/security-abc1234.md').write_text('local')
    (base / 'standards.md').write_text('local')
    (base / 'plan.json').write_text('{"items":[]}')
    local = sync.files(root)
    commit = git(root, 'rev-parse', 'HEAD')
    for name in local.keys() - {'config.toml'}:
        git(root, 'update-index', '--add', '--cacheinfo', f'160000,{commit},{name}')
    git(root, 'commit', '-qm', 'links')
    git(root, 'push', 'origin', 'HEAD:refs/heads/wuwei/state')
    sync.pull(root)
    sync.push(root)
    for name, data in local.items():
        assert sync._git(remote, 'show', f'wuwei/state:{name}') == data


def test_pull_checks_existing_paths(remote, tmp_path, monkeypatch):
    root = workspace(clone(remote, tmp_path / 'a'))
    base = root / ws.DIR
    aliases = ['CONFIG~1.TOM', 'Notes.md', 'cafe\u0301.md', 'Draft.TMP']
    state_tree(remote, aliases + ['new'])
    exists = os.path.lexists
    monkeypatch.setattr(os.path, 'lexists', lambda p: p in [base / n for n in aliases] or exists(p))
    note = sync.pull(root)
    assert set(sync.files(root)) == {'config.toml', 'new'}
    assert all((n if n.isascii() else ascii(n)) in note for n in aliases)


def test_pull_uses_volume_case_rules(remote, tmp_path):
    root = workspace(clone(remote, tmp_path / 'a'))
    base = root / ws.DIR
    (base / 'notes.md').write_bytes(b'local')
    insensitive = (base / 'Notes.md').exists()
    if sys.platform in ('darwin', 'win32') and not insensitive:
        pytest.skip('test volume distinguishes case')
    state_tree(remote, ['Notes.md', '0A.md', '0a.md'])
    note = sync.pull(root)
    assert (base / 'notes.md').read_bytes() == b'local'
    for name in ['Notes.md', '0a.md']:
        assert (name in note) == insensitive
        assert (name in sync.files(root)) != insensitive
    assert (base / '0A.md').read_bytes() == b'state'


def test_dotted_standard_does_not_change_exact_sync(remote, tmp_path):
    root = workspace(clone(remote, tmp_path / 'a'))
    base = root / ws.DIR
    state_tree(remote, ['standards.md.'])
    sync.pull(root)
    path = base / 'standards.md'
    if path.exists() or sys.platform == 'win32':
        pytest.skip('the volume ignores trailing dots, or Git refuses them (Windows)')
    path.write_text('local')
    sync.push(root)
    assert git(remote, 'show', 'wuwei/state:standards.md') == 'local'
    state_tree(remote, ['standards.md', 'standards.md.'])
    sync.pull(root)
    assert path.read_text() == 'state'
    path.write_text('again')
    sync.push(root)
    assert git(remote, 'show', 'wuwei/state:standards.md') == 'again'
    assert git(remote, 'show', 'wuwei/state:standards.md.') == 'state'


def test_sync_reports_git_errors_on_one_line(remote, tmp_path, monkeypatch, capsys):
    from wuwei import __main__ as cli
    root = workspace(clone(remote, tmp_path / 'a'))
    state_tree(remote, ['../line\n' + 'x' * 200, 'notes.md'])
    monkeypatch.chdir(root)
    assert cli.main(['sync']) == 1
    out, err = capsys.readouterr()
    assert 'skipped' in out and len(out.splitlines()) == 1
    assert len(err.splitlines()) == 1 and len(err) < 120


def test_restore_reports_skips_in_a_fresh_clone(remote, tmp_path, capsys):
    root = clone(remote, tmp_path / 'a')
    state_tree(remote, ['config.toml', 'Canary'])
    assert sync.restore(root) == root
    assert 'skipped Canary' in capsys.readouterr().err


def test_push_keeps_distinct_local_spellings(remote, tmp_path):
    root = workspace(clone(remote, tmp_path / 'a'))
    base = root / ws.DIR
    names = ['draft', 'draft.', 'Notes.md', 'notes.md']
    for name in names:
        if (base / name).exists():
            pytest.skip('volume treats these names as aliases')
        (base / name).write_text(name)
    state_tree(remote, names + ['line\nbreak'])
    sync.pull(root)
    sync.push(root)
    for name in names:
        assert git(remote, 'show', f'wuwei/state:{name}') == name
    assert git(remote, 'show', 'wuwei/state:line\nbreak') == 'state'


@pytest.mark.parametrize('name', ['x' * 245, 'notes.md'], ids=['long', 'replace'])
def test_failed_update_stops_pull(remote, tmp_path, monkeypatch, name):
    a = workspace(clone(remote, tmp_path / 'a'))
    b = workspace(clone(remote, tmp_path / 'b'))
    for root in (a, b):
        (root / ws.DIR / name).write_bytes(b'v1')
    sync.push(a)
    sync.pull(b)
    (a / ws.DIR / name).write_bytes(b'v2')
    sync.push(a)
    replace = os.replace

    def checked(src, dst, **kwargs):
        if os.path.basename(dst) == 'notes.md':
            raise OSError(errno.EINVAL, 'invalid replacement')
        replace(src, dst, **kwargs)

    monkeypatch.setattr(os, 'replace', checked)
    with pytest.raises(OSError):
        sync.pull(b)
    assert (b / ws.DIR / name).read_bytes() == b'v1'
    sync.push(b)
    assert git(remote, 'show', f'wuwei/state:{name}') == 'v2'


def test_pull_updates_report_tmp(remote, tmp_path):
    root = workspace(clone(remote, tmp_path / 'a'))
    for data in (b'v1', b'v2', b'v3'):
        state_tree(remote, ['report.tmp'], data=data)
        sync.pull(root)
        assert (root / ws.DIR / 'report.tmp').read_bytes() == data


@pytest.mark.parametrize('ignore_case', [False, True])
def test_exact_state_names_arrive_after_variants(remote, tmp_path, monkeypatch, ignore_case):
    root = workspace(clone(remote, tmp_path / 'a'))
    base = root / ws.DIR
    variants = ['Plan.json', 'Goals.md', 'Standards.md', 'Verdicts/x', 'Ledger/x']
    exact = [name.lower() for name in variants]
    if ignore_case:
        exists, write = os.path.lexists, ws.atomic_write

        def resolve(path):
            for name in variants:
                if path == base / name.lower() and (base / name.split('/')[0]).exists():
                    return base / name
            return path

        monkeypatch.setattr(os.path, 'lexists', lambda p: exists(resolve(p)))
        monkeypatch.setattr(ws, 'atomic_write', lambda p, *args: write(resolve(p), *args))

    data = b'{"items":[]}'
    state_tree(remote, variants, data=data)
    note = sync.pull(root)
    state_tree(remote, variants + exact, data=data)
    sync.pull(root)
    files = sync.files(root)
    assert all(files.get(name) == data for name in exact)
    assert all(name in note and name not in files for name in variants)


def test_push_note_omits_other_ledgers(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    b = workspace(clone(remote, tmp_path / 'b'))
    ws.record(a, 'local', {})
    sync.push(a)
    sync.pull(b)
    for root in (a, b):
        for name in (*sync.OWNER, 'config.toml'):
            (root / ws.DIR / name).write_text(root.name)
    sync.push(a)
    assert sync.push(b).endswith('; skipped config.toml, goals.md, standards.md')


@pytest.mark.parametrize('length', [1, 60])
def test_pull_and_restore_name_conflicts_and_skips(remote, tmp_path, capsys, length):
    root = workspace(clone(remote, tmp_path / 'a'))
    kept = ['a' * length + str(i) for i in range(5)]
    for name in kept:
        (root / ws.DIR / name).write_bytes(b'local')
    kept.append('config.toml')
    skipped = [f'cache/{i}' for i in range(6)]
    state_tree(remote, kept + skipped)
    assert sync.restore(root) == root
    err = capsys.readouterr().err
    assert 'kept local config.toml' in err
    if length == 1:
        assert all(name in err for name in kept + skipped)
    state_tree(remote, kept + skipped, data=b'next')
    note = sync.pull(root)
    assert all(name in note for name in kept + skipped)


@pytest.mark.parametrize('ignore_case', [False, True])
def test_pull_upgrades_owner_spelling(remote, tmp_path, monkeypatch, ignore_case):
    root = workspace(clone(remote, tmp_path / 'a'))
    base = root / ws.DIR
    old, exact = base / 'Standards.md', base / 'standards.md'
    state_tree(remote, [old.name], data=b'v1')
    with monkeypatch.context() as legacy:
        legacy.setattr(sync, '_plain', lambda name: True)  # older pulls accepted both spellings
        sync.pull(root)
    assert old.read_bytes() == b'v1'
    native = exact.exists()
    if native and not ignore_case:
        pytest.skip('test volume ignores case')
    exists, write = os.path.lexists, ws.atomic_write
    writes = []

    def resolve(path):
        return old if ignore_case and not native and path == exact and exists(old) else path

    def mapped_write(path, *args):
        writes.append(path)
        write(resolve(path), *args)

    monkeypatch.setattr(os.path, 'lexists', lambda p: exists(resolve(p)))
    lstat = type(base).lstat
    monkeypatch.setattr(type(base), 'lstat', lambda p: lstat(resolve(p)))
    monkeypatch.setattr(ws, 'atomic_write', mapped_write)
    for data in (b'v2', b'v3'):
        state_tree(remote, [exact.name], data=data)
        sync.pull(root)
        assert sync.files(root)[exact.name] == data
        assert sync.files(root).get(old.name) == (None if ignore_case else b'v1')
        writes.clear()
        assert '; ' not in sync.pull(root)
        assert exact not in writes
        sync.push(root)
        assert old.name not in git(remote, 'ls-tree', '--name-only', 'wuwei/state').splitlines()


def test_first_sync_ignores_a_branch_with_the_same_suffix(remote, tmp_path, monkeypatch):
    from wuwei import __main__ as cli
    a = workspace(clone(remote, tmp_path / 'a'))
    git(a, 'push', 'origin', 'HEAD:refs/heads/archive/refs/heads/wuwei/state')
    monkeypatch.chdir(a)
    assert cli.main(['sync']) == 0
    assert git(remote, 'show-ref', '--verify', 'refs/heads/wuwei/state')


@pytest.mark.parametrize('command', ['fetch', 'ls-remote', 'rev-parse', 'commit-tree'])
def test_git_timeout_fails_sync_in_one_line(remote, tmp_path, monkeypatch, capsys, command):
    from wuwei import __main__ as cli
    monkeypatch.chdir(workspace(clone(remote, tmp_path / 'a')))
    run = subprocess.run

    def timeout(args, **kwargs):
        if args[:2] == ['git', command]:
            raise subprocess.TimeoutExpired(args, 60)
        return run(args, **kwargs)
    monkeypatch.setattr(subprocess, 'run', timeout)
    assert cli.main(['sync']) == 1
    err = capsys.readouterr().err
    assert len(err.splitlines()) == 1 and err.startswith('wuwei sync: ') and 'timed out' in err
    if command in ('fetch', 'ls-remote'):
        assert 'cannot read wuwei/state from origin' in err


def test_sync_keeps_the_configured_identity(remote, tmp_path, monkeypatch):
    a = workspace(clone(remote, tmp_path / 'a'))
    for role in ('AUTHOR', 'COMMITTER'):
        for field in ('NAME', 'EMAIL'):
            monkeypatch.delenv(f'GIT_{role}_{field}', raising=False)
    sync.push(a)
    identity = [git(a, 'config', key) for key in ('user.name', 'user.email')]
    assert git(remote, 'log', '-1', '--format=%an%n%ae%n%cn%n%ce', 'wuwei/state').splitlines() == identity * 2


@pytest.mark.parametrize('mode', ['WUWEI_SYNC', 'CLAUDE_CODE_REMOTE'])
@pytest.mark.parametrize('entries, expected', [
    ('"repo-settings"', []),
    ("'repo-settings', 'auto-approve'", ['auto-approve']),
    ('"a", "repo-settings", "b"', ['a', 'b']),
    ('"a", "repo-settings"', ['a']),
    ('"""repo-settings""", "a", "repo-settings",', ['a']),
    ('"""\r\nrepo-settings""", "a"', ['a']),
    ('"repo-settings" # keep this\r\n, "a"', ['a']),
    (r'"repo-\u0073ettings", "a"', ['a']),
    ('"repo-settings-extra", "a"', ['repo-settings-extra', 'a']),
])
def test_session_start_restores_only_shared_settings(remote, tmp_path, monkeypatch, capsys, mode, entries, expected):
    a = workspace(clone(remote, tmp_path / 'a'))
    before = b'# allow = ["repo-settings"]\r\nlabel = \'\'\'\r\nallow = ["repo-settings"]\r\n\'\'\'\r\n'
    after = '] # keep "repo-settings"\r\n[merge]\r\nowner_paths = ["docs/𐐀/*"]\r\nnever_auto_paths = ["ops/*"]\r\n'.encode()
    data = before + f'allow = [{entries}'.encode() + after
    (a / ws.DIR / 'config.toml').write_bytes(data)
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    monkeypatch.setenv('WUWEI_SYNC', '1' if mode == 'WUWEI_SYNC' else '0')
    monkeypatch.setenv('CLAUDE_CODE_REMOTE', 'true' if mode == 'CLAUDE_CODE_REMOTE' else 'false')
    writes, write = [], ws.atomic_write

    def record(path, data, *args):
        if path == b / ws.DIR / 'config.toml':
            writes.append(data)
        return write(path, data, *args)

    monkeypatch.setattr(ws, 'atomic_write', record)
    assert hook_run(monkeypatch, 'SessionStart', b) == 0
    restored = (b / ws.DIR / 'config.toml').read_bytes()
    assert writes == [restored]
    assert parsed(restored)['allow'] == expected
    check_restore(data, restored, capsys.readouterr().err)


@pytest.mark.parametrize('entry', ['repo-settings', 'auto-approve'])
@pytest.mark.parametrize('newline', [b'\n', b'\r'])
def test_restored_config_settles_and_local_choice_stays(remote, tmp_path, entry, newline):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'config.toml').write_bytes(b'telemetry = false' + newline + f'allow = ["{entry}"]'.encode() + newline)
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    assert sync.restore(b) == b
    sync.push(b)
    expected = b'telemetry = false' + newline + (b'allow = []' if entry == 'repo-settings' else b'allow = ["auto-approve"]') + newline
    assert sync._git(remote, 'show', 'wuwei/state:config.toml') == (b / ws.DIR / 'config.toml').read_bytes() == expected
    for _ in range(2):
        assert ';' not in sync.pull(b)
        assert sync.push(b) == 'state already pushed'
        sync.pull(a)
        sync.push(a)
        assert ws.config(a)['allow'] == [entry]


@pytest.mark.parametrize('data', [b'', b'\xff', b'x=' + b'[' * 600 + b']' * 600, b'allow = ["a"\n', b'allow = []\nallow = ["a"]\n'])
def test_restore_preserves_empty_or_invalid_config(remote, tmp_path, data):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'config.toml').write_bytes(data)
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    assert sync.restore(b) == b
    assert (b / ws.DIR / 'config.toml').read_bytes() == data


def parsed(data):
    return tomllib.loads(data.decode().replace('\r\n', '\n').replace('\r', '\n'))


def check_restore(data, restored, note):
    wanted = parsed(data)
    allow = wanted.get('allow')
    changed = isinstance(allow, list) and 'repo-settings' in allow
    if changed:
        wanted['allow'] = [v for v in allow if v != 'repo-settings']
    else:
        assert data == restored
    assert repr(parsed(restored)) == repr(wanted)  # nan is not equal to itself
    assert note.count('left out repo-settings') == int(changed)


@pytest.mark.parametrize('text', [
    'allow = [\n "a", "repo-settings", "b"\n]',
    r'allow = ["repo-\u0073ettings"]',
    '"allow" = ["repo-settings"]',
    'repos = 5\nallow = ["repo-settings"]',
    'allow = ["repo-settings"]\n[merge]\nowner_paths = 5',
    'allow = ["repo-settings"] # was C:\\old\nowner_paths = ["infra/*", "auth/*"]',
    'allow = ["repo-settings"]\n[merge] # C:\\old\nnever_auto_paths = ["ops/*"]',
    'allow = ["repo-settings"] # C:\\old\n[old]\nnames = ["x", "auto-approve"]',
    'allow = "repo-settings"',
    'allow = ["repo-settings", "a"]\ntracker = "repo-settings"\nrepos = ["repo-settings"]\n[t]\nallow = ["repo-settings"]',
    'allow = ["repo-settings"]\nn = -nan\nf = 1.0\nd = 2026-01-01T07:32:00Z\ni = inf',
    'allow = [["repo-settings"], {a = "repo-settings"}, "repo-settings", 1.0, 2026-01-01]',
    'allow = ["repo-settings"]\ntracker = "repo-settings"\n' + 'a.' * 300 + 'b = 1',
    'label = """\nallow = ["repo-settings"]\n"""\n"\\u0061llow" = ["repo-settings"]',
    'label = """\n' + 'allow = ["x"]\n' * 30 + '"""\nallow = ["repo-settings"]',
    'allow = ["repo-settings", """a"""", \'\'\'repo-settings\'\'\', "repo-settings-extra"] # """',
    'allow = ["repo-settings"]\nx = {allow = "repo-settings", b = ["repo-settings"]}\ny = ["repo-settings"]',
    'allow = {allow = "repo-settings"}\n"a=b" = ["repo-settings"]',
])
def test_session_restores_branch_values(remote, tmp_path, monkeypatch, capsys, text):
    a = workspace(clone(remote, tmp_path / 'a'))
    data = text.encode()
    (a / ws.DIR / 'config.toml').write_bytes(data)
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    monkeypatch.setenv('WUWEI_SYNC', '1')
    hook_run(monkeypatch, 'SessionStart', b)
    restored = (b / ws.DIR / 'config.toml').read_bytes()
    check_restore(data, restored, capsys.readouterr().err)


@pytest.mark.parametrize('data', [
    b'allow = ["repo-settings"]\ntracker = "a\\\\b"\n' + b'#' * 40 + b'\n# owner settings\n' + b'#' * 40,
    b'allow = ["repo-settings" ' + b'#' * 40 + b'\n]',
    b'allow = [' + b'"repo-settings",' * 800 + b']',
], ids=['banner', 'comment', 'copies'])
def test_restore_time(data):
    code = """
import sys, time
from wuwei import sync
data = sys.stdin.buffer.read()
start = time.monotonic()
restored, note = sync._restore_config(data)
assert time.monotonic() - start < 1
sys.stdout.buffer.write(restored)
print(note, file=sys.stderr)
"""
    run = subprocess.run([sys.executable, '-c', code], cwd=ws.PLUGIN / 'cli', input=data,
                         capture_output=True, check=True, timeout=5)
    check_restore(data, run.stdout, run.stderr.decode())


def generated_configs(n):
    pick = random.Random(1418).choice
    for _ in range(n):
        key = pick(['allow', '"allow"', 'other'])
        comment = pick(['', ' # C:\\old', ' # "repo-settings"', " # 'x' \\"])
        values = [pick(['"repo-settings"', "'repo-settings'", r'"repo-\u0073ettings"', '"x"', '42'])
                  for _ in range(pick(range(5)))]
        entries = pick([', ', ',' + comment + '\n']).join(values)
        table = pick(['[t]\nallow = ["repo-settings", "b"]', '[merge]\nowner_paths = ["docs/*"]'])
        text = f'{key} = [\n{entries}]{comment}\n"odd.key" = "𐐀"\n{table}'
        yield text.replace('\n', pick(['\n', '\r', '\r\n'])).encode()


def test_generated_restores():
    for data in generated_configs(400):
        check_restore(data, *sync._restore_config(data))


def test_restore_keeps_plain_comments():
    data = b'allow = ["repo-settings", "a"] # keep "repo-settings"\r\n'
    restored, note = sync._restore_config(data)
    check_restore(data, restored, note)
    assert restored.endswith(b'"a"] # keep "repo-settings"\r\n')


REST = {'lists': 'x = ' + '[' * 3000 + ']' * 3000, 'digits': 'x = ' + '9' * 5000, 'key': 'a.' * 9000 + 'b = 1', 'broken': 'x = "a'}


@pytest.mark.parametrize('rest', REST.values(), ids=REST)
@pytest.mark.parametrize('before, after', [
    ('allow = ["repo-settings", "repo-settings-extra"]', 'allow = ["_", "repo-settings-extra"]'),
    ('allow = ["my-repo-settings", "repo-settings-extra"] # C:\\old', 'allow = ["my-repo-settings", "repo-settings-extra"] # C:\\old'),
], ids=['opt-in', 'none'])
def test_a_config_this_reader_cannot_read_loses_only_the_word(remote, tmp_path, monkeypatch, capsys, rest, before, after):
    a = workspace(clone(remote, tmp_path / 'a'))
    (a / ws.DIR / 'config.toml').write_bytes(f'{before}\n{rest}\n'.encode())
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    monkeypatch.setenv('WUWEI_SYNC', '1')
    hook_run(monkeypatch, 'SessionStart', b)
    assert (b / ws.DIR / 'config.toml').read_bytes() == f'{after}\n{rest}\n'.encode()
    assert capsys.readouterr().err.count('left out repo-settings') == (before != after)


@pytest.mark.parametrize('text, left', [
    ('x = [1, 2\nallow = ["repo-settings"]', 'x = [1, 2\nallow = ["_"]'),  # any of these is one repair away from an opt-in
    ('x = """\nallow = ["repo-settings"]', 'x = """\nallow = ["_"]'),
    ('x = """\nallow = ["repo-settings"]\ny = """z"""', 'x = """\nallow = ["_"]\ny = """z"""'),
    ('[t\nallow = ["repo-settings", "a"', '[t\nallow = ["_", "a"'),
    ('allow = ["repo-settings]', 'allow = ["_]'),
    ('allow = repo-settings"]', 'allow = _"]'),
    ('allow = "repo-settings"]', 'allow = "_"]'),
    ('allow = ["repo-settings" "keep", "last"]', 'allow = ["_" "keep", "last"]'),
    ('x = [\n# "repo-settings"  , keep', 'x = [\n# "_"  , keep'),
    ('allow = ["repo-"repo-settings"settings", "a"]', 'allow = ["repo-"_"settings", "a"]'),  # its place joins nothing
    ('allow = ["""repo-\\\nrepo-settings\\\nsettings"""', 'allow = ["""repo-\\\n_\\\nsettings"""'),
    ('allow = ["repo-settings"]\n# \udcff', 'allow = ["_"]\n# \udcff'),  # not UTF-8, which every other reader refuses
    ('x = {\n b = "repo-settings", c = 1 }\nallow = [r', 'x = {\n b = "_", c = 1 }\nallow = [r'),
    ('allow = ["repo-\\x73ettings", \'repo-settings\', """\\\n  repo-\\\n settings"""]\nx', 'allow = ["_", \'_\', """\\\n  _"""]\nx'),
    ('\ufeffallow = ["repo-settings"]', '\ufeffallow = ["_"]'),
])
def test_no_repair_of_a_broken_config_brings_the_opt_in_back(text, left):
    assert sync._restore_config(text.encode('utf-8', 'surrogateescape')) == (left.encode('utf-8', 'surrogateescape'), '; left out repo-settings')


@pytest.mark.parametrize('data', [
    b'bad\n# repo-\\\n\xc2\xa0settings', b'bad\n"a\\\\x72epo-settings"', b'bad\nallow = ["my-repo-settings"]',
    b'allow = ["""repo-\\\n\xc2\xa0settings"""]\n', *[b'bad\nallow = ["repo-settings\\' + e + b'extra"]' for e in (b'x2d', b'u002D', b'U0000002d')]])
def test_another_word_stays(data):
    assert sync._restore_config(data) == (data, '')


@pytest.mark.parametrize('end', [b'\r', b'\t'])
def test_white_space_inside_the_word_is_another_word_in_a_config_that_can_be_read(end):
    data = b'allow = ["""repo-' + end + b'settings"""]\n'
    assert sync._restore_config(data) == (data, '')


@pytest.mark.parametrize('data, left', [
    (b'allow = ["a", "repo-\xffsettings"]', b'allow = ["a", "_"]'), (b'allow = ["repo-settings\xff"]', b'allow = ["_\xff"]'), (b'allow = ["r\0epo-settings"]', b'allow = ["_"]'),
    *[('allow = ["repo-settings"]'.encode(code), 'allow = ["'.encode(code) + tail + '"]'.encode(code[:6] + '-le' if code == 'utf-16' else code))
      for code, tail in (('utf-16', b'_\0'), ('utf-16-be', b'\0_'))],
    ('allow = ["\\u0072epo-settings"]'.encode('utf-16-le'), 'allow = ["'.encode('utf-16-le') + b'_\0' + '"]'.encode('utf-16-le')),
    *[(b'allow = ["""repo-' + joined + b'settings"""]', b'allow = ["""_"""]') for joined in (b'\\\xff\n', b'\\ \0\r\n \xff ', b'\xff\\\n\0\\\n', b'\\\x01\n')],
    *[(b'allow = ["' + first + b'epo-settings"]', b'allow = ["_"]')
      for first in (b'\\\xffx72', b'\\x\xff72', b'\\x7\xff2', b'\\u0\xff072', b'\\u007\x002', b'\\U000\xff00072', b'\\U0000007\x012', b'\\U\xff00000072', b'r\x01')],
    *[(b'bad\nallow = ["repo-' + bytes([n]) + b'settings"]', b'bad\nallow = ["_"]') for n in range(256) if n < 32 and n != 10 or n > 126]])
def test_no_repair_of_unreadable_bytes_brings_the_opt_in_back(data, left):
    assert sync._restore_config(data) == (left, '; left out repo-settings')


@pytest.mark.parametrize('error', [ValueError, RecursionError, MemoryError])
def test_a_config_the_parser_gives_up_on_loses_the_word_everywhere(monkeypatch, error):
    monkeypatch.setattr(sync.tomllib, 'loads', lambda text: (_ for _ in ()).throw(error))
    assert sync._restore_config(b'x = "repo-settings"\n') == (b'x = "_"\n', '; left out repo-settings')


@pytest.mark.parametrize('rest', ['# {}', 'x = "{}"', 'x = [1.5, 2.5] # {}'])
@pytest.mark.parametrize('size, left', [(16384, 'tracker = "repo-settings"\nallow = ["a"]\n'), (16385, 'tracker = "_"\nallow = ["_","a"]\n')])
def test_only_a_config_up_to_16_kb_is_read(rest, size, left):
    text = 'tracker = "repo-settings"\nallow = ["repo-settings","a"]\n'
    rest = rest.format('.' * (size - len(text + rest) + 2))
    assert len(text + rest) == size
    assert sync._restore_config((text + rest).encode()) == ((left + rest).encode(), '; left out repo-settings')


@pytest.mark.parametrize('entry', [r'"\x72epo-settings"', r'"repo\x2Dsettings"', r'"repo\u002dsettings"', r'"\U00000072epo-settings"',
                                   '"""\r\nrepo-settings"""', "\'\'\'\rrepo-settings\'\'\'", '"""\\\n\n  repo-\\ \n settings\\\n """'])
@pytest.mark.parametrize('key', ['allow', "'allow'", r'"\x61llow"', r'"\u0061llow"'])
def test_every_toml_spelling_of_the_opt_in_goes(key, entry):
    data = f'{key} = [{entry}, "a"]\n'.encode()
    try:
        tomllib.loads(data.decode().replace('\r\n', '\n').replace('\r', '\n'))
        left = f'{key} = [ "a"]\n'
    except ValueError:  # a spelling of TOML 1.1 that this Python does not read
        ends = '"""\\\n\n  ', '\\\n """', '"""\r\n', '"""', "'''\r", "'''", '"'
        begin = next(e for e in ends if entry.startswith(e))
        left = f'{key} = [{begin}_{next(e for e in ends if entry.endswith(e))}, "a"]\n'
    assert sync._restore_config(data) == (left.encode(), '; left out repo-settings')


@pytest.mark.parametrize('data', [b'allow = [' + b'"repo-settings",' * 30000, b'x = "' + b'\\"' * 100000, b'"repo-' * 3000 + b'settings"' * 3000,
                                  b'x = "' + b'\\\n' * 100000, b'allow = ["repo-settings"' + b' #' * 100000, b'r\\ ' * 100000,
                                  b'.'.join([b'a'] * 8000) + b' = 1\nallow = ["repo-settings"]\n',
                                  b'allow = ["repo-settings"]\n' + b''.join(b'[' + b'a.' * 500 + b'b%d]\n' % i for i in range(180)), b'"""\n\\"' * 50000 + b'allow = ["repo-settings"]\n'],
                         ids=['copies', 'escapes', 'nested', 'joins', 'comments', 'letters', 'long key', 'deep tables', 'open strings'])
def test_a_broken_config_restores_in_time(data):
    code = 'import sys\nfrom wuwei import sync\nsys.stdout.buffer.write(sync._restore_config(sys.stdin.buffer.read())[0])'
    run = subprocess.run([sys.executable, '-c', code], cwd=ws.PLUGIN / 'cli', input=data, capture_output=True, check=True, timeout=20)
    assert b'"repo-settings"' not in run.stdout


@pytest.mark.skipif(sys.platform != 'linux', reason='an address space limit')
def test_a_long_string_restores_in_little_memory():
    code = ('import resource, sys\nfrom wuwei import sync\nresource.setrlimit(resource.RLIMIT_AS, (800 << 20,) * 2)\n'
            'kept, note = sync._restore_config(b\'allow = ["repo-settings"]\\nx = "\' + b"\\\\\\\\" * 5_000_000 + b\'"\\n\')\n'
            'assert note and len(kept) == 10_000_021, len(kept)')
    run = subprocess.run([sys.executable, '-c', code], cwd=ws.PLUGIN / 'cli', capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-500:]


def test_checkpoint_chain_survives_push_and_pull(remote, tmp_path):
    a = workspace(clone(remote, tmp_path / 'a'))
    first = ws.record(a, 'item.done', {'id': 'A'})
    mark = ws.record(a, 'day.checkpoint', {}, after=first['hash'])
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    assert ws.rows(b, 'day.checkpoint') == [mark]
    retry = ws.record(a, 'day.retry', {'checkpoint': mark['hash']}, after=mark['hash'])
    sync.pull(a)
    sync.push(a)
    sync.pull(b)
    assert ws.rows(b, 'day.retry') == [retry] and ws.verify(b) == []
