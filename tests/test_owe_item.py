"""Promised results use the plan at receipt processing, including after a restart."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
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
        hook.handle(work, 'PostToolUse', payload)
        assert plan.find(work, rid) == row
    else:
        assert plan.find(work, rid) == original
        if case == 'No':
            assert 'already answered' in str(hook.handle(work, 'PreToolUse', payload))


@pytest.mark.parametrize('close', ['yes', 'receipt'])
@pytest.mark.parametrize('now', [{'where': 'another'}, {'item': 'B'}, {'item': None}, {'status': 'done'}])
def test_a_close_names_its_promise(work, monkeypatch, close, now):
    """A sync or another writer put something else under the id after the hook matched it: nothing closes."""
    plan.mark(work, 'A', 'done')
    plan.mark(work, 'B', 'done')
    rid = owe(work)
    mark = plan.mark

    def moved(*args, **kwargs):
        write_plan(work, [{k: v for k, v in dict(r, **now).items() if v is not None} if r['id'] == rid else r for r in plan.items(work)])
        return mark(*args, **kwargs)

    monkeypatch.setattr(plan, 'mark', moved)
    q = question(rid)
    assert (hook.handle(work, 'PostToolUse', answered(work, [q], {q: 'Yes'})) if close == 'yes' else send(work)) is None
    row = plan.find(work, rid)
    assert row['status'] == now.get('status', 'open') and 'reason' not in row and not ws.rows(work, 'reply.sent')


def test_a_plain_receipt_never_closes_a_promise(work, monkeypatch):
    plan.mark(work, 'A', 'done')
    rid = plan.owe(work, 'thread', 'question', 'reader')['id']
    mark = plan.mark

    def moved(*args, **kwargs):
        write_plan(work, [dict(r, item='A') if r['id'] == rid else r for r in plan.items(work)])
        return mark(*args, **kwargs)

    monkeypatch.setattr(plan, 'mark', moved)
    assert send(work) is None and plan.find(work, rid)['status'] == 'open' and not ws.rows(work, 'reply.sent') and not ws.rows(work, 'hook.error')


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
    write_plan(work, [dict(r, readback='chat') if r['id'] == rid else r for r in plan.items(work)])
    assert 'plan done' not in board.replies(work)[0]['gaps'][0]['text']


@pytest.mark.parametrize('status', ['done', 'dropped'])
def test_wake(root, watch, monkeypatch, status):  # noqa: F811
    now = ws.now().replace(microsecond=0)
    monkeypatch.setattr(ws, 'now', lambda: now)
    write_plan(root, [_item('A', status='parked')])
    rid = owe(root, due='2000-01-01T00:00:00Z')
    plain = plan.owe(root, 'other', 'q', 'reader', due=now.isoformat())['id']
    assert 'overdue since' in board.replies(root)[0]['gaps'][0]['text']
    assert watch('--due') == [f'reply {plain} due']
    assert '2 (1 overdue)' in str(watch()) and '2 open, 1 overdue' in report.day(root)
    watch('--ack', 'checked')
    write_plan(root, [dict(_item('A'), status=status) if r['id'] == 'A' else r for r in plan.items(root)])
    due = [f'reply {rid} result due']
    assert watch('--due') == due
    watch('--ack', 'checked')
    assert watch('--due') == []
    plan.mark(root, 'A', 'open')
    plan.mark(root, 'A', status)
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


@pytest.mark.parametrize('label', ['Yes', 'Yes (Recommended)', 'Proceed', 'Approve', 'Accept', 'Yes.', 'Yes!', 'Yes (Recommended).', 'Met', 'Later', 'yes', 'yes (recommended)'])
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


def closed(root, how):
    rid = owe(root)
    if how == 'receipt':
        plan.mark(root, 'A', 'done')
        send(root)
    else:
        q = question(rid)
        hook.handle(root, 'PostToolUse', answered(root, [q], {q: 'Yes'}))
    assert plan.find(root, rid)['status'] == 'done'
    return rid


@pytest.mark.parametrize('how', ['receipt', 'owner', 'open'])
@pytest.mark.parametrize('command', ['restore', 'add', 'add --from', 'done', 'drop', 'park', 'run', 'session'])
def test_written_twice_only(work, capsys, how, command):
    """No command reopens or edits a promise: open, then closed for good."""
    rid = owe(work) if how == 'open' else closed(work, how)
    before, ledger = plan.find(work, rid), len(ws.ledger(work))
    path = work / 'again.json'
    path.write_text(json.dumps([_item(rid, scores=dict(value=1, time=1, risk=1, size=1))]))
    args = {'add': ['add', rid, 'again', '--repo', 'acme/app', '--goal', 'G-1', '--value', '1', '--time', '1', '--risk', '1', '--size', '1'],
            'add --from': ['add', '--from', str(path)], 'session': ['session', rid, 'builder']}.get(command, [command, rid, '--reason', 'again'])
    assert cli.main(['plan', *args]) == 2
    err = capsys.readouterr().err
    assert 'wuwei owe' in err
    assert command == 'session' or (question(rid) if how == 'open' and 'add' not in command else 'wuwei owe thread "<what>" --who reader --item A') in err
    assert plan.find(work, rid) == before and len(ws.ledger(work)) == ledger


@pytest.mark.parametrize('how', ['receipt', 'owner'])
def test_a_new_promise_is_a_new_owe(root, watch, how):  # noqa: F811
    write_plan(root, [_item('A', status='dropped')])
    first = owe(root)
    assert watch('--due') == [f'reply {first} result due']
    watch('--ack', 'seen')
    old = question(first)
    if how == 'receipt':
        send(root)
    else:
        hook.handle(root, 'PostToolUse', answered(root, [old], {old: 'Yes'}))
    assert plan.find(root, first)['status'] == 'done' and f'reply {first} result due' not in watch('--due')
    second = owe(root)
    assert second != first and re.fullmatch('R-[0-9]+', second) and [r['data']['id'] for r in ws.rows(root, 'reply.owed')] == [first, second]
    assert f'reply {second} result due' in watch('--due')  # the old acknowledgement does not hide it
    hook.handle(root, 'PostToolUse', answered(root, [old], {old: 'Yes'}))
    assert plan.find(root, second)['status'] == 'open'  # the old answer does not close it
    new = answered(root, [question(second)], {question(second): 'Yes'})
    assert hook.handle(root, 'PreToolUse', new) is None  # and its own question can be asked at once
    hook.handle(root, 'PostToolUse', new)
    assert plan.find(root, second)['reason'] == 'closed by the owner' and plan.find(root, first)['status'] == 'done'


def test_a_plain_reply_reopens_as_before(work, capsys):
    rid = plan.owe(work, 'thread', 'question', 'reader')['id']
    send(work)
    row = plan.find(work, rid)
    assert cli.main(['plan', 'restore', rid]) == 0 and plan.find(work, rid) == dict(row, status='open', reason='restored', changed=plan.find(work, rid)['changed'])
    send(work)
    assert cli.main(['plan', 'add', rid, 'again', '--repo', 'acme/app', '--goal', 'G-1', '--value', '1', '--time', '1', '--risk', '1', '--size', '1']) == 0
    assert plan.find(work, rid)['status'] == 'open' and cli.main(['plan', 'done', rid, '--reason', 'read back']) == 0


@pytest.mark.parametrize('peer', ['finished the item', 'closed the reply'])
def test_a_pull_between_match_and_write(remote, tmp_path, monkeypatch, peer):  # noqa: F811
    """The id never changes, so the write finds the promise the hook matched, in the state the pull left it."""
    a = workspace(clone(remote, tmp_path / 'a'))
    write_plan(a, [_item('A', status='open' if peer == 'finished the item' else 'done')])
    rid = owe(a)
    sync.push(a)
    b = clone(remote, tmp_path / 'b')
    sync.restore(b)
    if peer == 'finished the item':
        plan.mark(b, 'A', 'done')
    else:
        send(b)
    sync.push(b)
    pull, mark = sync.pull, plan.mark

    def late(*args, **kwargs):
        monkeypatch.setattr(plan, 'mark', mark)
        pull(a)
        return mark(*args, **kwargs)

    monkeypatch.setattr(plan, 'mark', late)
    note = send(a)
    assert (rid in str(note)) == (peer == 'finished the item') and [r['data']['id'] for r in ws.rows(a, 'reply.sent')] == [rid]  # closed once, never written again
    sync.push(a)
    sync.pull(b)
    assert plan.find(a, rid) == plan.find(b, rid) and plan.find(a, rid)['status'] == 'done' and not board.replies(a) and not board.replies(b)
