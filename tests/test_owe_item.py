"""Promised results use the plan at receipt processing, including after a restart."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

import pytest

from conftest import answered, claude_record, make_pr, planned, write_plan
from test_ask_in import ask, comment, parked  # noqa: F401
from test_hook import stop
from test_sync import clone, git, remote, workspace  # noqa: F401
from test_watch import AFTER, BEFORE, OPENED, THREAD, _item, node
from test_watch_wait import watch  # noqa: F401
from wuwei import __main__ as cli, board, hook, plan, report, sync, ws


def owe(root, where='thread', **kw):
    return plan.owe(root, where, 'result', 'reader', item='A', **kw)['id']


def send(root, data=None, response=True, tool='send'):
    return hook.handle(root, 'PostToolUse', {
        'session_id': 's1', 'cwd': str(root), 'tool_name': 'mcp__chat__' + tool,
        'tool_input': data or {'text': 'thread'}, 'tool_response': {'ok': True} if response is True else response})


@pytest.fixture
def work(root, monkeypatch):
    monkeypatch.chdir(root)
    write_plan(root, [_item('A'), _item('B')])
    return root


def test_link_and_dedup(work):
    def record(target):
        return cli.main(['owe', 'thread', 'result', '--who', 'reader', '--item', target])
    plain = plan.owe(work, 'thread', 'question', 'reader')
    for invalid in ('unknown', '', ' ', plain['id']):
        assert record(invalid) == 2
    assert record('a') == record('A') == record('B') == 0
    assert [r['data'].get('item') for r in ws.rows(work, 'reply.owed')] == [None, 'A', 'B']
    assert {r.get('item') for r in plan.items(work) if r.get('kind') == 'reply'} == {None, 'A', 'B'}
    assert plan.find(work, owe(work))['item'] == 'A'


@pytest.mark.parametrize('state', ['open', 'parked', 'missing', 'restored', 're-added'])
def test_progress(work, state):
    rid = owe(work)
    plain = plan.owe(work, 'thread', 'question', 'reader')['id']
    if state == 'missing':
        write_plan(work, [r for r in plan.items(work) if r['id'] != 'A'])
    elif state in ('restored', 're-added'):
        plan.mark(work, 'A', 'done')
        if state == 'restored':
            plan.mark(work, 'A', 'open')
        else:
            plan.add(work, 'A', 'again', 'G-1', 'acme/app', 'light', dict(value=1, time=1, risk=1, size=1))
    else:
        plan.mark(work, 'A', state)
    note = send(work)['hookSpecificOutput']['additionalContext']
    assert note.endswith(f'closed {plain}.')
    assert [r['data']['id'] for r in ws.rows(work, 'reply.sent')] == [plain]
    [row] = board.replies(work)
    gap = row['gaps'][0]
    assert row['item'] == rid and 'waiting on A' in gap['text'] and not gap['actionable']


@pytest.mark.parametrize('state', ['done', 'dropped', 'merged'])
def test_result_in_same_read(work, fake, state):
    rid = owe(work)
    if state == 'merged':
        fake.prs['9'] = make_pr(9, body='WUWEI-Item: A') | dict(state='MERGED', mergedAt=ws.now().isoformat())
        state = 'done'
    else:
        plan.mark(work, 'A', state)
    gap = next(r for r in board.compute(work) if r['item'] == rid)['gaps'][0]
    assert 'in thread' in gap['text'] and f'result due: A is {state}' in gap['text'] and gap['actionable']
    send(work)
    assert plan.find(work, rid)['status'] == 'done'


def test_one_clock_both_orders(work, monkeypatch):
    monkeypatch.setattr(ws, 'now', lambda now=ws.now(): now)
    rid = owe(work, 'acme/app#7')
    send(work, {'text': 'acme/app#7'})
    assert cli.main(['sent', 'acme/app#7', 'https://example.org/post']) == 0
    plan.mark(work, 'A', 'done')
    assert board.replies(work)[0]['item'] == rid and not ws.rows(work, 'reply.sent')
    send(work, {'text': 'acme/app#7'}, {'ts': '1.000000'})
    assert plan.find(work, rid)['status'] == 'done'
    new = owe(work, 'acme/app#7')
    assert new != rid and board.replies(work)[0]['item'] == new


def question(rid):
    return f'scope: close {rid} without a result? It waits for A in thread.'


@pytest.mark.parametrize('command', ['done', 'drop', 'park', 'run'])
def test_manual(work, capsys, command):
    rid = owe(work)
    original = plan.find(work, rid)
    for status in ('open', 'done'):
        plan.mark(work, 'A', status)
        assert cli.main(['plan', command, rid, '--reason', 'abandoned']) == 2
        assert question(rid) in capsys.readouterr().err and plan.find(work, rid) == original


@pytest.mark.parametrize('case', ['yes', 'No', 'Yes if ready', 'wrong thread', 'wrong item', 'unverified', 'closed'])
def test_owner(work, case):
    rid = owe(work)
    q = question(rid)
    if case == 'wrong thread':
        q = q.replace('thread', 'other')
    if case == 'wrong item':
        q = q.replace(' A ', ' B ')
    if case == 'closed':
        plan.mark(work, 'A', 'done')
        send(work)
    original = plan.find(work, rid)
    payload = answered(work, [q], {q: case if case in ('No', 'Yes if ready') else 'Yes'})
    if case == 'unverified':
        payload['transcript_path'] = None
    if case == 'yes':
        assert hook.handle(work, 'PreToolUse', payload) is None
    hook.handle(work, 'PostToolUse', payload)
    if case == 'yes':
        row = plan.find(work, rid)
        assert row['status'] == 'done' and row['reason'] == 'closed by the owner'
        plan.mark(work, rid, 'open')
        hook.handle(work, 'PostToolUse', payload)
        assert plan.find(work, rid)['status'] == 'open'
    else:
        assert plan.find(work, rid) == original
        if case == 'No':
            assert 'already answered' in str(hook.handle(work, 'PreToolUse', payload))


def test_question_rechecked_under_lock(work, monkeypatch):
    rid = owe(work)
    mark = plan.mark

    def moved(*args, **kwargs):
        rows = plan.items(work)
        next(r for r in rows if r['id'] == rid)['where'] = 'another'
        plan.save(work, rows)
        return mark(*args, **kwargs)

    monkeypatch.setattr(plan, 'mark', moved)
    q = question(rid)
    hook.handle(work, 'PostToolUse', answered(work, [q], {q: 'Yes'}))
    assert plan.find(work, rid)['where'] == 'another' and plan.find(work, rid)['status'] == 'open'


def test_github_owner(root, parked):  # noqa: F811
    rid = owe(root)
    ask(root, parked, question(rid), labels=('Yes', 'No'))
    parked.issue_comments['42'].append(comment(101, 'the-owner', 'Yes q1'))
    assert cli.main(['watch']) == 0 and plan.find(root, rid)['reason'] == 'closed by the owner'


PR, URL = 'acme/app#7', 'https://github.com/acme/app/pull/7'
DEST = {'owner': 'acme', 'repo': 'app', 'issue_number': 7}
PARENT = '1760510000.000200'


@pytest.mark.parametrize('where,data,response,tool,closed', [
    ('thread', 'thread', {'ts': '1'}, 'send', True),
    ('thread', 'thread', {'message_ts': '1'}, 'send', True),
    ('thread', 'thread', {'thread_ts': 'other', 'ts': '1'}, 'send', True),
    ('thread', 'thread', {'created_at': 'old', 'ts': '2'}, 'send', True),
    ('thread', 'thread', True, 'edit_comment', True),
    ('thread', 'thread', json.dumps({'text': json.dumps({'ts': '1'})}), 'send', False),
    ('thread', 'thread', {}, 'send', False),
    ('thread', 'thread', {'text': json.dumps({'ok': False}), 'ts': '1'}, 'send', False),
    ('thread-42', 'thread-420', True, 'send', True),
    (PR, PR + '0', True, 'send', True),
    (PR, '> ' + PR, True, 'send', True),
    (PR, 'acme/other#7', True, 'send', False),
    (PR, DEST, {'html_url': URL}, 'comment', False),
    (URL, DEST, {'html_url': URL}, 'comment', False),
    (PR, URL, True, 'send', True),
    (PR, PR, {'ok': True}, 'comment', True),
    (THREAD, {'channel': 'C0123ABC', 'thread_ts': PARENT}, True, 'send', True),
    (THREAD + '?thread_ts=1760510000.000100', {'channel_id': 'C0123ABC', 'thread_ts': '1760510000.000100'}, {'permalink': THREAD}, 'reply', True),
    (THREAD, {'channel_id': 'C000', 'thread_ts': PARENT}, True, 'send', False),
])
def test_same_receipts(work, fake, where, data, response, tool, closed):
    plan.mark(work, 'A', 'done')
    linked = owe(work, where)
    plain = plan.owe(work, where, 'question', 'reader')['id']
    note = send(work, {'text': data} if isinstance(data, str) else data, response, tool)
    assert (plan.find(work, linked)['status'] == 'done') == closed
    gaps = {r['item']: r['gaps'][0]['text'] for r in board.replies(work)}
    assert set(gaps) == (set() if closed else {linked, plain})
    if response == {} or isinstance(response, str):
        assert linked in str(note) and 'read back' in str(note)
        assert 'plan done' in gaps[plain] and 'plan done' not in gaps[linked]
        assert 'readback' not in plan.find(work, linked)


def test_old_readback_does_not_suggest_manual_close(work):
    rid = owe(work)
    plan.mark(work, rid, 'open', readback='chat')
    assert 'plan done' not in board.replies(work)[0]['gaps'][0]['text']


def test_wake(root, watch, monkeypatch):  # noqa: F811
    now = ws.now().replace(microsecond=0)
    monkeypatch.setattr(ws, 'now', lambda: now)
    write_plan(root, [_item('A', status='parked')])
    rid = owe(root, due='2000-01-01T00:00:00Z')
    plain = plan.owe(root, 'other', 'q', 'reader', due=now.isoformat())['id']
    assert 'overdue since' in board.replies(root)[0]['gaps'][0]['text']
    assert watch('--due') == [f'reply {plain} due']
    assert '2 (1 overdue)' in str(watch()) and '2 open, 1 overdue' in report.day(root)
    watch('--ack', 'checked')
    write_plan(root, [dict(_item('A'), status='done') if r['id'] == 'A' else r for r in plan.items(root)])
    due = [f'reply {rid} result due']
    assert watch('--due') == due
    watch('--ack', 'checked')
    assert watch('--due') == []
    plan.mark(root, 'A', 'open')
    plan.mark(root, 'A', 'done')
    assert watch('--due') == due


def test_stop(root, fake):
    write_plan(root, [_item('A', status='parked')])
    owe(root)
    planned(root)
    claude_record(root, 'watch.pass', {'session': 's1', 'summary': 'checked'})
    assert not stop(root)
    plan.mark(root, 'A', 'done')
    assert 'result due' in stop(root)['reason']


def test_restart(work):
    owe(work, 'one')
    plan.owe(work, 'two', 'q', 'reader', item='B')
    plan.mark(work, 'A', 'done')
    output = subprocess.check_output([sys.executable, '-m', 'wuwei', 'status'], cwd=work, text=True,
                                     env=dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / 'cli')))
    assert 'in one' in output and 'result due: A' in output and 'in two' in output and 'waiting on B' in output


def test_sync(remote, tmp_path):  # noqa: F811
    a = workspace(clone(remote, tmp_path / 'a'))
    write_plan(a, [_item('A')])
    rid = owe(a)
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    plan.mark(b, 'A', 'done')
    sync.push(b)
    send(a)
    assert plan.find(a, rid)['status'] == 'open'
    sync.pull(a)
    assert 'result due' in str(board.replies(a))
    send(a)
    sync.push(a)
    sync.pull(b)
    assert plan.find(b, rid)['status'] == 'done'


@pytest.mark.parametrize('before,after', [('open', 'done'), ('done', 'open')])
def test_concurrent_finish(work, monkeypatch, before, after):
    rid = owe(work)
    mark = plan.mark
    mark(work, 'A', before)
    matched = threading.Event()

    def receipt(*args, **kwargs):
        matched.set()
        return mark(*args, **kwargs)

    monkeypatch.setattr(plan, 'mark', receipt)
    with ThreadPoolExecutor(1) as pool:
        with plan.lock(work):
            future = pool.submit(send, work)
            assert matched.wait(10)  # hook matched the thread and must wait for this writer
            mark(work, 'A', after)
        future.result()
    assert plan.find(work, 'A')['status'] == after
    assert plan.find(work, rid)['status'] == after
    assert bool(ws.rows(work, 'reply.sent')) == (after == 'done')


@pytest.mark.parametrize('linked', [True, False])
def test_offline_reply_ids(remote, tmp_path, monkeypatch, linked):  # noqa: F811
    a = workspace(clone(remote, tmp_path / 'a'))
    write_plan(a, [_item('A')])
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    monkeypatch.setattr(plan.random, 'randrange', lambda *args: 291234)
    alpha = owe(a, 'alpha')
    beta = plan.owe(b, 'beta', 'result', 'reader', item='A' if linked else None)['id']
    if not linked:
        send(b, {'text': 'beta'})
    sync.push(a)
    sync.push(b)
    sync.pull(a)
    for root in (a, b):
        assert {r['item'] for r in board.replies(root)} == ({alpha, beta} if linked else {alpha})
        assert alpha != beta and plan.find(root, alpha)['where'] == 'alpha'
        if linked:
            q = plan.ask(plan.find(root, alpha))
            hook.handle(root, 'PostToolUse', answered(root, [q], {q: 'Yes'}))
            assert plan.find(root, beta)['status'] == 'open'


@pytest.mark.parametrize('label', ['Yes', 'Yes (Recommended)', 'Proceed', 'Approve', 'Accept', 'Yes.', 'Yes!', 'Yes (Recommended).', 'Met', 'Later'])
def test_owner_label(work, label):
    rid = owe(work)
    q = question(rid)
    hook.handle(work, 'PostToolUse', answered(work, [q], {q: label}))
    assert (plan.find(work, rid)['status'] == 'done') == (label in ('Yes', 'Yes (Recommended)'))


def test_scope_delegate_cannot_release_another_goal(root, parked, monkeypatch):  # noqa: F811
    (root / ws.DIR / 'goals.md').write_text('## G-1\nOutcome: ship\nDate: 2099-01-01\n')
    monkeypatch.setenv('WUWEI_ANSWERER_SCOPE', 'delegate')
    write_plan(root, plan.items(root) + [_item('B', goal='G-2', status='dropped')])
    reply = plan.owe(root, 'other', 'result', 'reader', item='B')
    ask(root, parked, plan.ask(reply), labels=('Yes', 'No'))
    parked.issue_comments['42'].append(comment(101, 'delegate', 'Yes q1'))
    assert cli.main(['watch']) == 0
    assert plan.find(root, reply['id'])['status'] == 'open' and not ws.rows(root, 'prompt')
    parked.issue_comments['42'].append(comment(102, 'the-owner', 'Yes q1'))
    assert cli.main(['watch']) == 0 and plan.find(root, reply['id'])['status'] == 'done'


@pytest.mark.parametrize('action', ['restore', 'add'])
def test_restore_missing_target(work, capsys, action):
    rid = owe(work)
    write_plan(work, [plan.find(work, rid)])
    old = question(rid)
    hook.handle(work, 'PostToolUse', answered(work, [old], {old: 'Yes'}))
    assert plan.find(work, rid)['status'] == 'done'
    for _ in range(2):
        if action == 'restore':
            assert cli.main(['plan', 'restore', rid]) == 0
        else:
            plan.add(work, rid, 'again', 'G-1', 'acme/app', 'light', dict(value=1, time=1, risk=1, size=1))
        assert cli.main(['plan', 'done', rid]) == 2
        new = plan.ask(plan.find(work, rid))
        assert new in capsys.readouterr().err
        hook.handle(work, 'PostToolUse', answered(work, [old], {old: 'Yes'}))
        assert plan.find(work, rid)['status'] == 'open'
        payload = answered(work, [new], {new: 'Yes'})
        assert hook.handle(work, 'PreToolUse', payload) is None
        hook.handle(work, 'PostToolUse', payload)
        assert plan.find(work, rid)['status'] == 'done'
        old = new


@pytest.mark.parametrize('status', ['done', 'dropped'])
def test_restore_wake(root, watch, status, capsys):  # noqa: F811
    write_plan(root, [_item('A', status=status)])
    rid = owe(root)
    due = [f'reply {rid} result due']
    assert watch('--due') == due
    watch('--ack', 'checked')
    assert watch('--due') == []
    send(root)
    assert plan.find(root, rid)['status'] == 'done'
    assert cli.main(['plan', 'restore', rid]) == 0
    capsys.readouterr()
    assert watch('--due') == due


def test_owner_comment_is_no_receipt(work, fake):
    linked = owe(work, PR)
    plain = plan.owe(work, PR, 'question', 'reader')['id']
    write_plan(work, [dict(r, opened=OPENED) for r in plan.items(work)])
    fake.threads['7'] = [node(('reader', BEFORE), ('owner', AFTER))]
    assert [r['item'] for r in board.replies(work)] == [linked]
    assert plan.find(work, plain)['status'] == 'done'


def test_other_scope_still_delegated(root, parked, monkeypatch):  # noqa: F811
    (root / ws.DIR / 'goals.md').write_text('## G-1\nOutcome: ship\nDate: 2099-01-01\n')
    monkeypatch.setenv('WUWEI_ANSWERER_SCOPE', 'delegate')
    ask(root, parked, 'scope: close R-1 milestone?', labels=('Yes', 'No'))
    parked.issue_comments['42'].append(comment(101, 'delegate', 'Yes q1'))
    assert cli.main(['watch']) == 0 and plan.find(root, 'A')['status'] == 'open'


def test_one_answer_only_releases_its_own_reply(work):
    first = owe(work, 'first')
    second = owe(work, 'second')
    q, other = (plan.ask(plan.find(work, rid)) for rid in (first, second))
    hook.handle(work, 'PostToolUse', answered(work, [q, other], {q: 'Yes', other: 'No'}))
    assert plan.find(work, first)['status'] == 'done' and plan.find(work, second)['status'] == 'open'


def numeric_promise(root, where):
    """The pre-upgrade row and ledger entry, before linked replies got UUIDs."""
    row = dict(id='R-291234', kind='reply', where=where, item='A', title='result', who='reader',
               opened='2026-01-01T00:00:00Z', due='2026-01-02T00:00:00Z', status='open', approved=True)
    plan.save(root, plan.items(root) + [row])
    ws.record(root, 'reply.owed', {k: row[k] for k in ('id', 'where', 'item', 'who', 'due')})


@pytest.mark.parametrize('peer', ['plain', 'numeric', 'first-push'])
def test_numeric_upgrade(remote, tmp_path, monkeypatch, peer):  # noqa: F811
    a = workspace(clone(remote, tmp_path / 'a'))
    b = workspace(clone(remote, tmp_path / 'b'))
    for root in (a, b):
        write_plan(root, [_item('A')])
    numeric_promise(a, 'alpha')
    if peer == 'numeric':
        numeric_promise(b, 'beta')
    else:
        monkeypatch.setattr(plan.random, 'randrange', lambda *args: 291234)
        plan.owe(b, 'beta', 'question', 'reader')
        send(b, {'text': 'beta'})
    if peer == 'first-push':
        sync.push(a)
        # An older peer merges by ID alone. The shared copy must already be safe.
        assert plan.find(a, 'R-291234') is None
    if peer == 'numeric':
        # Publish the older peer's state verbatim, without passing it through the upgrade.
        for name, data in sync.files(b).items():
            (b / name).parent.mkdir(exist_ok=True, parents=True)
            (b / name).write_bytes(data)
            git(b, 'add', name)
        git(b, 'commit', '-qm', 'numeric reply')
        git(b, 'push', 'origin', 'HEAD:refs/heads/' + ws.state_branch())
    else:
        sync.push(b)
    sync.pull(a)
    sync.push(a)
    sync.pull(b)
    for root in (a, b):
        replies = {r['where']: r for r in plan.items(root) if r.get('kind') == 'reply'}
        assert set(replies) == {'alpha', 'beta'} and len(plan.items(root)) == 3
        assert replies['alpha']['status'] == 'open'
        if peer != 'numeric':
            assert replies['beta']['id'] == 'R-291234'
        assert replies['beta']['status'] == ('open' if peer == 'numeric' else 'done')
        assert len(ws.rows(root, 'reply.owed')) == 2
        assert 'alpha' in str(board.replies(root))
    assert {r['item'] for r in board.replies(a)} == {r['item'] for r in board.replies(b)}


@pytest.mark.parametrize('linked', [True, False])
def test_failed_merge_keeps_promise(remote, tmp_path, monkeypatch, linked):  # noqa: F811
    a = workspace(clone(remote, tmp_path / 'a'))
    write_plan(a, [_item('A')])
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    numeric_promise(b, 'beta')
    sync.push(b)
    if linked:
        numeric_promise(a, 'alpha')
    else:
        plan.owe(a, 'alpha', 'q', 'reader')
    monkeypatch.setattr(plan, 'merge', lambda *args: None)
    if not linked:
        assert 'kept local' in sync.pull(a)
        return
    with pytest.raises(ValueError, match='plan.json'):
        sync.pull(a)
    assert 'alpha' in str(board.replies(a))


@pytest.mark.parametrize('source', [False, True])
def test_add_reopens_reply(root, watch, capsys, source):  # noqa: F811
    write_plan(root, [_item('A', status='dropped')])
    rid = owe(root)
    old = plan.ask(plan.find(root, rid))
    due = [f'reply {rid} result due']
    assert watch('--due') == due
    watch('--ack', 'seen')
    send(root)
    assert plan.find(root, rid)['status'] == 'done'
    if source:
        path = root / 'again.json'
        path.write_text(json.dumps([_item(rid, scores=dict(value=1, time=1, risk=1, size=1))]))
        args = ['--from', str(path)]
    else:
        args = [rid, 'again', '--repo', 'acme/app', '--goal', 'G-1', '--value', '1', '--time', '1', '--risk', '1', '--size', '1']
    assert cli.main(['plan', 'add', *args]) == 0
    capsys.readouterr()
    assert watch('--due') == due
    hook.handle(root, 'PostToolUse', answered(root, [old], {old: 'Yes'}))
    assert plan.find(root, rid)['status'] == 'open'
    assert plan.ask(plan.find(root, rid)) != old


def test_independent_restores(remote, tmp_path, monkeypatch, watch):  # noqa: F811
    a = workspace(clone(remote, tmp_path / 'a'))
    monkeypatch.chdir(a)
    write_plan(a, [_item('A', status='done')])
    rid = owe(a)
    send(a)
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.pull(workspace(b))
    old = plan.ask(plan.mark(a, rid, 'open'))
    due = [f'reply {rid} result due']
    assert watch('--due') == due
    watch('--ack', 'seen')
    send(a)
    new = plan.ask(plan.mark(b, rid, 'open'))
    sync.push(a)
    sync.push(b)
    sync.pull(a)
    assert watch('--due') == due
    assert new != old and plan.ask(plan.find(a, rid)) == new
    hook.handle(a, 'PostToolUse', answered(a, [old], {old: 'Yes'}))
    assert plan.find(a, rid)['status'] == 'open'
