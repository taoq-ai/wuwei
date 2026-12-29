"""Work in progress keeps moving without the owner's nudge: owed replies, the watch pass."""

import conftest
import datetime
import json

import pytest

from conftest import launched, make_pr, write_plan
from wuwei import board, evidence, gh, hook, plan, report, ws

THREAD = 'https://acme.slack.com/archives/C0123ABC/p1760510000000200'


@pytest.fixture(autouse=True)
def numbered(monkeypatch):  # replies here number from R-1 as they are owed; test_sync holds the random ids (#1353)
    import itertools
    import types
    monkeypatch.setattr(plan, 'random', types.SimpleNamespace(randrange=lambda a, b, n=itertools.count(1): next(n)))


def test_an_owed_reply_is_on_the_board_and_overdue_once_past_due(root, fake):
    item = plan.owe(root, THREAD, 'Dade asks whether the workspace filter ships today', 'Dade', within='2h')
    assert item['id'] == 'R-1' and item['kind'] == 'reply'
    row = next(r for r in board.compute(root) if r['item'] == 'R-1')
    assert row['gaps'][0]['text'].startswith(f'reply owed to Dade in {THREAD}, due ')
    assert row['gaps'][0]['actionable'] and row['gaps'][0]['kind'] == 'safety'
    rows = plan.items(root)
    rows[0]['due'] = (ws.now() - datetime.timedelta(minutes=5)).isoformat(timespec='seconds')
    plan.save(root, rows)
    assert 'overdue since' in next(r for r in board.compute(root) if r['item'] == 'R-1')['gaps'][0]['text']


def test_a_send_into_the_thread_closes_the_reply_by_itself(root, fake):
    plan.owe(root, THREAD, 'filter question', 'Dade')
    out = hook.handle(root, 'PostToolUse', {
        'session_id': 's1', 'tool_name': 'mcp__slack__slack_send_message', 'cwd': str(root),
        'tool_input': {'channel_id': 'C0123ABC', 'thread_ts': '1760510000.000200', 'text': 'Yes, it ships at 15:00.'},
        'tool_response': {'ok': True}})
    assert plan.find(root, 'R-1')['status'] == 'done'
    assert ws.rows(root, 'reply.sent')[0]['data']['id'] == 'R-1'
    assert 'R-1' in out['hookSpecificOutput']['additionalContext']


SLACK_RECEIPT = [{'type': 'text', 'text': json.dumps({'message_link': THREAD, 'message_context': {'channel_id': 'C0123ABC', 'message_ts': '1760510001.000300'}})}]


def _post(root, response, text='Yes, it ships. https://github.com/acme/app/pull/7'):
    return hook.handle(root, 'PostToolUse', {
        'session_id': 's1', 'tool_name': 'mcp__slack__slack_send_message', 'cwd': str(root),
        'tool_input': {'channel_id': 'C0123ABC', 'thread_ts': '1760510000.000200', 'text': text}, 'tool_response': response})


@pytest.mark.parametrize('response', [{'ok': False, 'error': 'channel_not_found'}, {'isError': True, 'content': [{'type': 'text', 'text': 'rate limited'}]},
                                      [{'type': 'text', 'text': '{"ok":false,"error":"not_in_channel"}'}], [{'type': 'text', 'text': '{ "ok" : false }'}],
                                      {'is_error': True, 'message_link': THREAD}], ids=['ok-false', 'isError', 'text-block', 'spaced', 'is_error'])
def test_a_failed_send_writes_no_delivery_record_and_the_reply_stays_owed(root, fake, response):
    plan.owe(root, THREAD, 'filter question', 'Dade')
    plan.owe(root, 'acme/app#7', 'review ping for #7', 'Ana')
    out = _post(root, response)
    assert [plan.find(root, i)['status'] for i in ('R-1', 'R-2')] == ['open', 'open']
    assert ws.rows(root, 'sent') == [] and ws.rows(root, 'reply.sent') == []
    assert {'R-1', 'R-2'} <= {r['item'] for r in board.compute(root)}
    assert out is None  # the session reads the tool's own error


@pytest.mark.parametrize('response', [None, {}, [{'type': 'text', 'text': 'Message queued.'}]], ids=['none', 'empty', 'text'])
def test_a_send_without_a_receipt_asks_for_readback_and_closes_only_on_confirmed_delivery(root, fake, response):
    plan.owe(root, THREAD, 'filter question', 'Dade')
    plan.owe(root, 'acme/app#7', 'review ping for #7', 'Ana')  # keyed to the PR the send names, not to its thread
    out = _post(root, response)
    assert [plan.find(root, i)['status'] for i in ('R-1', 'R-2')] == ['open', 'open'] and ws.rows(root, 'sent') == [] and ws.rows(root, 'reply.sent') == []
    assert 'R-1, R-2 stays open' in out['hookSpecificOutput']['additionalContext'] and 'read back' in out['hookSpecificOutput']['additionalContext']
    for item in ('R-1', 'R-2'):
        gap = next(r for r in board.compute(root) if r['item'] == item)['gaps'][0]['text']
        assert 'without a delivery receipt: read it back' in gap and f'plan done {item}' in gap
    _post(root, SLACK_RECEIPT)
    assert [plan.find(root, i)['status'] for i in ('R-1', 'R-2')] == ['done', 'open']
    assert 'R-2' not in {r['item'] for r in board.compute(root)}


def test_a_send_with_the_slack_mcp_receipt_closes_the_reply_and_records_the_send(root, fake):
    plan.owe(root, THREAD, 'filter question', 'Dade')
    plan.owe(root, 'acme/app#7', 'review ping for #7', 'Ana')
    _post(root, SLACK_RECEIPT)
    assert plan.find(root, 'R-1')['status'] == 'done' and ws.rows(root, 'sent')[0]['data']['refs'] == ['acme/app#7']
    assert 'R-2' not in {r['item'] for r in board.compute(root)} and plan.find(root, 'R-2')['status'] == 'done'
    assert 'readback' not in plan.find(root, 'R-1')


@pytest.mark.parametrize('key', ['ts', 'message_ts', 'message_link', 'permalink', 'html_url'])
def test_each_receipt_key_alone_closes_the_reply(root, fake, key):
    plan.owe(root, THREAD, 'filter question', 'Dade')
    _post(root, [{'type': 'text', 'text': json.dumps({key: '1760510001.000300'})}])
    assert plan.find(root, 'R-1')['status'] == 'done'


def test_a_receipt_naming_an_owed_pr_drops_the_cached_board(root, fake):
    plan.owe(root, 'acme/app#7', 'review ping for #7', 'Ana')
    assert any(r['item'] == 'R-1' for r in board.rows(root))  # cached for board.TTL
    _post(root, {'ok': True}, text='Merged: https://github.com/acme/app/pull/7')
    assert not any(r['item'] == 'R-1' for r in board.rows(root))


IN_THREAD = 'https://x.slack.com/archives/C1/p1729590000123456?thread_ts=1729580000.000100&cid=C1'


def _send(root, **fields):
    return hook.handle(root, 'PostToolUse', {
        'session_id': 's1', 'tool_name': 'mcp__slack__slack_send_message', 'cwd': str(root),
        'tool_input': {**fields, 'text': 'Answered in the thread.'}, 'tool_response': {'ok': True}})


@pytest.mark.parametrize('link', [IN_THREAD, 'https://x.slack.com/archives/C1/p1729590000123456?cid=C1&thread_ts=1729580000.000100'],
                         ids=['thread_ts-first', 'cid-first'])
def test_a_send_into_the_thread_closes_a_reply_owed_on_a_message_inside_it(root, fake, link):
    plan.owe(root, link, 'Omer asks about the rollout', 'Omer')
    out = _send(root, channel_id='C1', thread_ts='1729580000.000100')
    assert plan.find(root, 'R-1')['status'] == 'done'
    assert 'R-1' in out['hookSpecificOutput']['additionalContext']


def test_a_send_naming_the_linked_message_inside_a_thread_closes_it_too(root, fake):
    plan.owe(root, IN_THREAD, 'Omer asks about the rollout', 'Omer')
    _send(root, channel='C1', thread_ts='1729590000.123456')
    assert plan.find(root, 'R-1')['status'] == 'done'


def test_a_thread_reply_stays_owed_on_another_channel_or_thread(root, fake):
    plan.owe(root, IN_THREAD, 'Omer asks about the rollout', 'Omer')
    plan.owe(root, 'https://x.slack.com/archives/C1/p1729590000123456?cid=C1 (thread_ts=1729580000.000900)', 'a note', 'Omer')
    plan.owe(root, 'https://x.slack.com/archives/C1/p1729590000123456?cid=C1&xthread_ts=1729580000.000800', 'a typo', 'Omer')
    _send(root, channel_id='C2', thread_ts='1729580000.000100')
    _send(root, channel_id='C12', thread_ts='1729580000.000100')
    _send(root, channel_id='C1', thread_ts='1729580000.000200')
    _send(root, channel_id='C1', thread_ts='1729580000.000900')
    _send(root, channel_id='C1', thread_ts='1729580000.000800')
    _send(root, channel_id='C1')
    assert [plan.find(root, i)['status'] for i in ('R-1', 'R-2', 'R-3')] == ['open', 'open', 'open']


QUOTES = [('mcp__slack__slack_send_message', lambda line: {'channel_id': 'D04OWNER', 'text': f'Still open: {line}'}),
          ('mcp__slack__slack_send_message', lambda line: {'channel_id': 'C1', 'text': f'Omer, {line}'}),
          ('mcp__slack__slack_send_message', lambda line: {'channel_id': 'C2', 'text': f'FYI <{line.split()[5].rstrip(",")}|thread>'}),
          ('mcp__github__add_issue_comment', lambda line: {'owner': 'acme', 'repo': 'app', 'issue_number': 7, 'body': line}),
          ('mcp__filesystem__write_file', lambda line: {'path': 'notes.md', 'content': line})]


@pytest.mark.parametrize('tool, fields', QUOTES, ids=['dm', 'channel', 'mrkdwn', 'github', 'write'])
@pytest.mark.parametrize('link', [IN_THREAD, 'https://x.slack.com/archives/C1/p1729580000000100?thread_ts=1729580000.000100&cid=C1'],
                         ids=['reply', 'root'])
def test_a_message_quoting_the_link_elsewhere_leaves_the_reply_open(root, fake, link, tool, fields):
    plan.owe(root, link, 'Omer asks about the rollout', 'Omer')
    line = next(r for r in board.compute(root) if r['item'] == 'R-1')['gaps'][0]['text']
    hook.handle(root, 'PostToolUse', {'session_id': 's1', 'tool_name': tool, 'cwd': str(root),
                                      'tool_input': fields(line), 'tool_response': {'ok': True}})
    assert link in json.dumps(fields(line)) and plan.find(root, 'R-1')['status'] == 'open'


def test_a_send_naming_only_the_channel_of_a_top_level_link_neither_fails_nor_closes_it(root, fake):
    plan.owe(root, 'https://x.slack.com/archives/C1/p1729570000000100', 'an older question', 'Omer')
    plan.owe(root, IN_THREAD, 'Omer asks about the rollout', 'Omer')
    _send(root, channel_id='C1', thread_ts='1729580000.000100')
    assert [plan.find(root, i)['status'] for i in ('R-1', 'R-2')] == ['open', 'done']
    assert ws.rows(root, 'hook.error') == []


def test_a_send_elsewhere_leaves_the_reply_open(root, fake):
    plan.owe(root, THREAD, 'filter question', 'Dade')
    hook.handle(root, 'PostToolUse', {
        'session_id': 's1', 'tool_name': 'mcp__slack__slack_send_message', 'cwd': str(root),
        'tool_input': {'channel_id': 'C0999', 'text': 'unrelated'}, 'tool_response': {'ok': True}})
    assert plan.find(root, 'R-1')['status'] == 'open'


def test_an_owed_reply_keeps_the_turn_going(root, fake):
    plan.owe(root, THREAD, 'filter question', 'Dade')
    conftest.claude_record(root, 'plan.session', {'session': 's1'})  # a planner session (#1276)
    out = hook.handle(root, 'Stop', {'session_id': 's1', 'stop_hook_active': False, 'cwd': str(root)})
    assert 'R-1' in out['reason']


def test_status_all_shows_process_gaps_for_the_watch(root, fake):
    write_plan(root, [{'id': 'I-1', 'title': 'c', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'status': 'open'}])
    fake.prs['42'] = make_pr(lines=300)
    quiet = next(r for r in board.compute(root) if r['item'] == 'I-1')['gaps']
    every = next(r for r in board.compute(root, everything=True) if r['item'] == 'I-1')['gaps']
    assert not any('changed lines' in g['text'] for g in quiet)
    assert any('changed lines' in g['text'] for g in every)


def test_the_report_counts_replies_and_response_time(root, fake):
    plan.owe(root, THREAD, 'filter question', 'Dade')
    plan.mark(root, 'R-1', 'done', 'replied')
    plan.owe(root, 'https://acme.slack.com/archives/C1/p1', 'second', 'Ana')
    text = report.day(root)
    assert 'Replies: 2 owed today, 1 closed, 1 open, 0 overdue' in text


def test_a_watch_pass_is_recorded_and_says_when_the_last_was(root, fake, capsys):
    from wuwei import __main__ as cli
    import os
    os.chdir(root)
    assert cli.main(['watch', '--record', 'acted on 2 PRs, 1 reply owed']) == 0
    assert ws.rows(root, 'watch.pass')[0]['data']['summary'] == 'acted on 2 PRs, 1 reply owed'
    assert cli.main(['watch']) == 0
    assert 'last pass' in capsys.readouterr().out


def _item(id_, **extra):
    return {'id': id_, 'title': id_, 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'status': 'open', **extra}


@pytest.fixture
def promise(root, fake, monkeypatch, capsys):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    write_plan(root, [_item('A'), _item('B')])
    now = ws.now().replace(microsecond=0)
    monkeypatch.setattr(ws, 'now', lambda: now)

    def run(*args):
        capsys.readouterr()
        assert cli.main(list(args)) == 0
        return capsys.readouterr().out
    run('owe', THREAD, 'ship', '--who', 'Ana', '--item', 'a')
    return run


def test_progress_receipt_waits_for_item(root, promise):
    _post(root, {'ok': True})
    assert not ws.rows(root, 'reply.sent')
    assert 'R-1' not in promise('watch', '--due')
    for command in ('watch', 'status'):
        assert f'{THREAD}, waiting on A' in promise(command)
    assert not board.replies(root)[0]['gaps'][0]['actionable']


@pytest.mark.parametrize('status', ['done', 'merged', 'parked', 'dropped'])
def test_result_due_on_next_pass(root, promise, status):
    plan.mark(root, 'A', status)
    assert board.replies(root)[0]['gaps'][0]['actionable']
    assert f'{THREAD} due a result for A' in promise('watch', '--due')
    promise('watch', '--ack', 'seen')
    assert 'R-1' not in promise('watch', '--due')
    for command in ('watch', 'status'):
        assert f'{THREAD}, due a result for A' in promise(command)


def test_merge_found_during_status_shows_result(root, promise, fake):
    fake.prs['9'] = make_pr(9, body='WUWEI-Item: A')
    fake.prs['9'].update(state='MERGED', mergedAt=ws.now().isoformat(timespec='seconds'))
    assert 'due a result for A' in promise('status')


def test_only_later_receipt_counts(root, promise, monkeypatch):
    _post(root, {'ok': True})
    plan.mark(root, 'A', 'done')
    later = ws.now() + datetime.timedelta(seconds=1)
    monkeypatch.setattr(ws, 'now', lambda: later)
    assert 'due a result for A' in promise('watch')
    _post(root, {'ok': True, 'ts': str(later.timestamp())})
    assert plan.find(root, 'R-1')['status'] == 'done'
    assert len(ws.rows(root, 'reply.sent')) == 1


def _advance(monkeypatch, seconds):
    now = ws.now() + datetime.timedelta(seconds=seconds)
    monkeypatch.setattr(ws, 'now', lambda: now)


@pytest.mark.parametrize('offset', [-1, 0, .8])
def test_receipt_time_not_hook_time(root, promise, monkeypatch, offset):
    plan.mark(root, 'A', 'done')
    sent = ws.now().timestamp() + offset
    _advance(monkeypatch, 10 if offset <= 0 else offset)
    _post(root, [{'type': 'text', 'text': json.dumps({'message_context': {'message_ts': str(sent)}})}])
    assert bool(ws.rows(root, 'reply.sent')) == (offset > 0)


@pytest.mark.parametrize('receipt', [{'ok': True}, {'ts': 'bad'}, {}])
def test_missing_send_time_explained(root, promise, monkeypatch, receipt):
    _advance(monkeypatch, .25)
    plan.mark(root, 'A', 'done')
    _advance(monkeypatch, .5)
    _post(root, receipt)
    assert 'missing send time' in promise('watch', '--due')
    assert 'missing send time' in promise('watch')
    _advance(monkeypatch, 10)
    _post(root, receipt)
    assert 'missing send time' in promise('watch')
    assert not ws.rows(root, 'reply.sent')


def test_edit_does_not_move_result(root, promise, monkeypatch):
    plan.mark(root, 'A', 'done')
    promise('watch', '--due')
    promise('watch', '--ack', 'seen')
    _advance(monkeypatch, 5)
    plan.mark(root, 'A', 'done', 'corrected')
    assert 'R-1' not in promise('watch', '--due')
    _post(root, {'ts': str(ws.now().timestamp())})
    assert plan.find(root, 'R-1')['status'] == 'done'


def test_unstamped_target_uses_ledger(root, promise, monkeypatch):
    plan.mark(root, 'A', 'done')
    rows = plan.items(root)
    next(i for i in rows if i['id'] == 'A').pop('changed')
    write_plan(root, rows)
    _advance(monkeypatch, 10)
    _post(root, {'ts': str(ws.now().timestamp())})
    assert plan.find(root, 'R-1')['status'] == 'done'


def test_restore_discards_old_result(root, promise, monkeypatch):
    plan.mark(root, 'A', 'done')
    _advance(monkeypatch, 2)
    plan.mark(root, 'A', 'open')
    _advance(monkeypatch, 2)
    plan.mark(root, 'A', 'done')
    _advance(monkeypatch, 2)
    _post(root, {'ts': str(ws.now().timestamp() - 3)})
    assert 'due a result' in promise('watch')
    _post(root, {'ts': str(ws.now().timestamp())})
    assert not board.replies(root)


def test_exact_destination_only(root, promise, monkeypatch):
    for place in ('acme/app#7', 'thread-42', 'thread-420'):
        plan.owe(root, place, 'ship', 'Ana', item='A')
    plan.mark(root, 'A', 'done')
    _advance(monkeypatch, 2)
    hook.handle(root, 'PostToolUse', {
        'session_id': 's1', 'tool_name': 'mcp__slack__slack_send_message', 'cwd': str(root),
        'tool_input': {'thread_id': 'thread-420', 'text': 'see acme/app#7'},
        'tool_response': {'ts': str(ws.now().timestamp())}})
    assert [r['data']['id'] for r in ws.rows(root, 'reply.sent')] == ['R-4']


@pytest.mark.parametrize('issue, number', [(7, 7), (7, 70), (70, 7)])
def test_github_destination_and_receipt(root, promise, monkeypatch, issue, number):
    plan.owe(root, 'acme/app#7', 'ship', 'Ana', item='A')
    plan.mark(root, 'A', 'done')
    _advance(monkeypatch, 1)
    hook.handle(root, 'PostToolUse', {
        'session_id': 's1', 'tool_name': 'mcp__github__add_issue_comment', 'cwd': str(root),
        'tool_input': {'owner': 'acme', 'repo': 'app', 'issue_number': issue, 'body': 'shipped'},
        'tool_response': {'html_url': f'https://github.com/acme/app/pull/{number}#issuecomment-1',
                          'created_at': ws.now().isoformat()}})
    assert bool(ws.rows(root, 'reply.sent')) == (issue == number == 7)


@pytest.mark.parametrize('action', ['done', 'park', 'drop'])
@pytest.mark.parametrize('finished', [False, True])
def test_linked_reply_cannot_be_closed_manually(root, promise, action, finished):
    from wuwei import __main__ as cli
    if finished:
        plan.mark(root, 'A', 'done')
    assert cli.main(['plan', action, 'R-1', '--reason', 'readback']) == 2
    assert THREAD in promise('watch')


def test_no_manual_kind_change_or_inferred_send(root, promise):
    with pytest.raises(ValueError):
        plan.mark(root, 'R-1', 'open', kind='run')
    plan.owe(root, 'acme/app#7', 'ship', 'Ana', item='A')
    promise('sent', 'acme/app#7', THREAD)
    ws.record(root, 'reply.sent', {'id': 'R-2'})
    assert 'acme/app#7, waiting on A' in promise('watch')


def test_waiting_expired_and_plain_exact_deadline(root, promise):
    rows = plan.items(root)
    next(i for i in rows if i['id'] == 'R-1')['due'] = '2000-01-01T00:00:00Z'
    write_plan(root, rows)
    plan.owe(root, THREAD, 'question', 'Ana', due=ws.now().isoformat())
    due = promise('watch', '--due')
    assert 'R-1' not in due and 'R-2' in due
    assert '1 overdue' in promise('watch')


def test_wrong_slack_channel_or_thread_cannot_close(root, promise, monkeypatch):
    plan.mark(root, 'A', 'done')
    _advance(monkeypatch, 2)
    for channel, thread in [('C2', '1760510000.000200'), ('C0123ABC', '1760510000.000201')]:
        hook.handle(root, 'PostToolUse', {
            'session_id': 's1', 'tool_name': 'mcp__slack__slack_send_message', 'cwd': str(root),
            'tool_input': {'channel': channel, 'thread_ts': thread, 'text': THREAD},
            'tool_response': {'ts': str(ws.now().timestamp())}})
    assert not ws.rows(root, 'reply.sent')


def test_mixed_receipts_with_bad_context_and_later_result(root, promise, monkeypatch):
    plan.owe(root, THREAD, 'question', 'Ana')
    plan.mark(root, 'A', 'done')
    _advance(monkeypatch, 2)
    _post(root, {'ok': False, 'ts': str(ws.now().timestamp())})
    assert 'readback' not in plan.find(root, 'R-1')
    _post(root, {'ok': True, 'message_context': 'bad'})
    assert plan.find(root, 'R-2')['status'] == 'done'
    assert 'missing send time' in promise('watch')
    assert plan.find(root, 'R-1')['status'] == 'open'
    _post(root, json.dumps({'content': [{'type': 'text', 'text': json.dumps({'ts': str(ws.now().timestamp())})}]}))
    assert plan.find(root, 'R-1')['status'] == 'done'


def test_terminal_change_replaces_cutoff(root, promise, monkeypatch):
    plan.mark(root, 'A', 'dropped')
    _advance(monkeypatch, 2)
    plan.mark(root, 'A', 'parked')
    _advance(monkeypatch, 2)
    plan.mark(root, 'A', 'dropped')
    _advance(monkeypatch, 2)
    _post(root, {'ts': str(ws.now().timestamp() - 3)})
    assert 'due a result' in promise('watch')
    _post(root, {'ts': str(ws.now().timestamp())})
    assert not board.replies(root)


def test_delayed_receipt_cannot_reopen_closed_reply(root, promise, monkeypatch):
    plan.mark(root, 'A', 'done')
    _advance(monkeypatch, 2)
    _post(root, {'ts': str(ws.now().timestamp())})
    plan.mark(root, 'R-1', 'open', readback='late')
    assert not board.replies(root)
    assert plan.mark(root, 'R-1', 'done', sent_at=ws.now()) is None


def test_readded_work_starts_another_period(root, promise, monkeypatch):
    plan.mark(root, 'A', 'done')
    _advance(monkeypatch, 2)
    ws.record(root, 'item.updated', {'id': 'A'})
    _advance(monkeypatch, 2)
    plan.mark(root, 'A', 'done')
    _post(root, {'ts': str(ws.now().timestamp() - 1)})
    assert 'due a result' in promise('watch')


def test_missing_github_send_time(root, promise, monkeypatch):
    plan.owe(root, 'acme/app#7', 'ship', 'Ana', item='A')
    plan.mark(root, 'A', 'done')
    _advance(monkeypatch, 2)
    hook.handle(root, 'PostToolUse', {
        'session_id': 's1', 'tool_name': 'mcp__github__add_issue_comment', 'cwd': str(root),
        'tool_input': {'owner': 'acme', 'repo': 'app', 'issue_number': 7},
        'tool_response': {'html_url': 'https://github.com/acme/app/pull/7#issuecomment-1'}})
    assert 'missing send time' in promise('watch')


def test_parked_edit_keeps_the_original_finish(root, promise, monkeypatch):
    plan.mark(root, 'A', 'parked')
    _advance(monkeypatch, 2)
    ws.record(root, 'item.updated', {'id': 'A'})
    ws.record(root, 'unrelated', {'id': []})
    _post(root, {'ts': str(ws.now().timestamp())})
    assert not board.replies(root)


def test_timed_but_unconfirmed_send_stays_open(root, promise, monkeypatch):
    plan.mark(root, 'A', 'done')
    _advance(monkeypatch, 2)
    assert _post(root, {'created_at': ws.now().isoformat()}) is None  # no ordinary readback prompt
    assert 'missing send time or receipt' in promise('watch')
    assert not ws.rows(root, 'reply.sent')


def test_same_second_receipt_waits(root, promise):
    plan.mark(root, 'A', 'done')
    _post(root, {'ok': True})
    assert 'due a result for A' in promise('watch')


def test_missing_finish_time_keeps_promise(root, promise):
    rows = plan.items(root)
    target = next(i for i in rows if i['id'] == 'A')
    target.update(status='done')
    target.pop('changed', None)
    write_plan(root, rows)
    assert 'missing finish time' in promise('watch', '--due')
    _post(root, {'ts': str(ws.now().timestamp() + 1)})
    assert 'missing finish time' in promise('watch')


def test_restored_item_waits_again(root, promise):
    plan.mark(root, 'A', 'dropped')
    assert 'due a result' in promise('watch')
    plan.mark(root, 'A', 'open')
    _post(root, {'ok': True})
    assert 'waiting on A' in promise('watch')


def test_plain_reply_on_same_thread_closes_alone(root, promise):
    plan.owe(root, THREAD, 'question', 'Ana')
    _post(root, {'ok': True})
    assert [r['item'] for r in board.replies(root)] == ['R-1']
    assert plan.find(root, 'R-2')['status'] == 'done'


def test_restart_lists_all_promises(root, promise, monkeypatch):
    import subprocess
    import sys
    from pathlib import Path
    for target in ('A', 'B'):
        promise('owe', THREAD, 'ship', '--who', 'Ana', '--item', target)
    assert [r['data']['item'] for r in ws.rows(root, 'reply.owed')] == ['A', 'B']
    plan.mark(root, 'B', 'done')
    monkeypatch.setenv('PYTHONPATH', str(Path(plan.__file__).parents[1]))
    write_plan(root, [r for r in plan.items(root) if r['id'] != 'A'])
    output = subprocess.check_output([sys.executable, '-m', 'wuwei', 'watch'], text=True)
    assert f'{THREAD}, waiting on A' in output and f'{THREAD}, due a result for B' in output


def test_pr_mention_cannot_clear_promise(root, promise):
    plan.owe(root, 'acme/app#7', 'review', 'Ana', item='A')
    _post(root, {'ok': True})
    assert 'acme/app#7, waiting on A' in promise('watch')
    plan.mark(root, 'A', 'done')
    assert 'acme/app#7, due a result for A' in promise('watch')


@pytest.mark.parametrize('target', ['', 'A\n', 'missing'])
def test_invalid_owe_item_writes_nothing(root, monkeypatch, capsys, target):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    write_plan(root, [_item('A')])
    assert cli.main(['owe', THREAD, 'ship', '--who', 'Ana', '--item', target]) == 2
    assert 'not in the plan' in capsys.readouterr().err
    assert len(plan.items(root)) == 1 and not ws.rows(root, 'reply.owed')


def test_a_pr_naming_two_items_links_both_and_closes_both_once_merged(root, fake):
    write_plan(root, [_item('A'), _item('B')])
    fake.prs['9'] = make_pr(9, body='Fixes both.\n\nWUWEI-Item: A\nWUWEI-Item: B')
    assert {r['item']: r['pr'] for r in board.compute(root) if r['item'] != 'team'} == {'A': 'acme/app#9', 'B': 'acme/app#9'}
    fake.prs['9'].update(state='MERGED', mergedAt=ws.now().isoformat(timespec='seconds'))
    ws.cache_put(root, 'prs-acme__app', None)
    board.compute(root)
    assert plan.find(root, 'A')['status'] == 'done' and plan.find(root, 'B')['status'] == 'done'


def test_a_run_item_stays_open_with_run_owed_when_its_pr_merges_until_plan_done(root, fake):
    from wuwei import __main__ as cli
    import os
    write_plan(root, [_item('R'), _item('B')])
    os.chdir(root)
    assert cli.main(['plan', 'run', 'R', '--reason', 'run: head none on production']) == 0
    fake.prs['9'] = make_pr(9, body='WUWEI-Item: R\nWUWEI-Item: B', state='MERGED')
    fake.prs['9']['mergedAt'] = ws.now().isoformat(timespec='seconds')
    rows = {r['item']: r for r in board.compute(root)}
    assert plan.find(root, 'R')['status'] == 'open' and plan.find(root, 'B')['status'] == 'done'
    assert rows['R']['gaps'][0]['text'] == 'run: run: head none on production; code merged as acme/app#9, run owed'
    board.compute(root)
    assert len([r for r in ws.rows(root, 'item.open') if 'run owed' in r['data']['reason']]) == 1
    assert cli.main(['plan', 'done', 'R', '--reason', 'run: head live in production']) == 0
    assert plan.find(root, 'R')['status'] == 'done'


def test_a_park_made_while_the_board_reads_merges_wins(root, fake, monkeypatch):
    write_plan(root, [_item('R', kind='run', approved=True)])
    fake.prs['9'] = make_pr(9, body='WUWEI-Item: R', state='MERGED')
    fake.prs['9']['mergedAt'] = ws.now().isoformat(timespec='seconds')
    read = gh.merged_prs
    monkeypatch.setattr(gh, 'merged_prs', lambda *a, **k: (read(*a, **k), plan.mark(root, 'R', 'parked', 'wait'))[0])
    board.compute(root)
    item = plan.find(root, 'R')
    assert (item['status'], item['reason']) == ('parked', 'wait')


@pytest.mark.parametrize('tool,seat,text', [('Agent', 'subagent_type', 'prompt'), ('spawn_agent', 'agent_type', 'message')])
def test_a_parked_item_starts_no_builder_until_restored(root, tool, seat, text):
    write_plan(root, [_item('A', approved=True, promise='Works', acceptance=['returns 2'])])
    def launch():
        data = {seat: 'builder' if tool == 'spawn_agent' else 'wuwei:builder', text: 'Role: builder\nItem: A'}
        return str(hook.handle(root, 'PreToolUse', dict(tool_name=tool, tool_input=data, session_id='s')))
    plan.mark(root, 'A', 'parked', 'wait')
    assert "'deny'" in (out := launch()) and 'plan restore A' in out
    plan.mark(root, 'A', 'open', 'restored')
    assert "'deny'" not in launch()


def test_a_run_item_with_a_merged_and_an_open_pr_keeps_its_run_evidence(root, fake):
    from wuwei import __main__ as cli
    import os
    write_plan(root, [_item('R')])
    os.chdir(root)
    assert cli.main(['plan', 'run', 'R', '--reason', 'run: head none on production']) == 0
    fake.prs['9'] = make_pr(9, body='WUWEI-Item: R', state='MERGED')
    fake.prs['9']['mergedAt'] = ws.now().isoformat(timespec='seconds')
    fake.prs['10'] = make_pr(10, body='WUWEI-Item: R')
    assert [r['pr'] for r in board.compute(root) if r['item'] == 'R'] == ['acme/app#10']
    assert plan.find(root, 'R')['reason'] == 'run: head none on production'


def test_an_item_whose_pr_just_merged_closes_despite_a_stale_merged_cache(root, fake):
    import os
    write_plan(root, [_item('C')])
    ws.cache_put(root, 'merged-acme__app', [])
    path = root / ws.DIR / 'cache' / 'merged-acme__app.json'
    old = ws.now().timestamp() - 120
    os.utime(path, (old, old))
    fake.prs['7'] = make_pr(7, body='WUWEI-Item: C', state='MERGED')
    fake.prs['7']['mergedAt'] = ws.now().isoformat(timespec='seconds')
    board.compute(root)
    assert plan.find(root, 'C')['status'] == 'done'


def test_an_item_with_no_pr_names_its_uncounted_verdicts(root, fake):
    from conftest import verdict_text
    write_plan(root, [_item('D', approved=True)])
    path = root / ws.DIR / 'verdicts' / 'D' / 'quality-abc1234.md'
    path.parent.mkdir(parents=True)
    path.write_text(verdict_text(item='D', head='abc1234' + '0' * 33, pr='acme/app#1'))
    texts = [g['text'] for g in board.compute(root)[0]['gaps']]
    assert texts[0] == 'no pull request yet'
    assert texts[1].startswith('verdict .wuwei/verdicts/D/quality-abc1234.md not counted: ')


def test_a_footerless_pr_links_by_branch_name_and_closes_the_item_once_merged(root, fake):
    write_plan(root, [_item('A'), _item('B')])
    fake.prs['5'] = {**make_pr(5, body='No footer here.'), 'headRefName': 'A-fix'}
    assert {r['item']: r['pr'] for r in board.compute(root) if r['item'] != 'team'} == {'A': 'acme/app#5', 'B': None}
    fake.prs['5'].update(state='MERGED', mergedAt=ws.now().isoformat(timespec='seconds'))
    ws.cache_put(root, 'prs-acme__app', None)
    board.compute(root)
    assert plan.find(root, 'A')['status'] == 'done' and plan.find(root, 'B')['status'] == 'open'


def test_a_footerless_pr_links_through_the_plan_prs_list(root, fake):
    write_plan(root, [_item('A', prs=['acme/app#6']), _item('B')])
    fake.prs['6'] = {**make_pr(6, body=''), 'headRefName': 'unrelated'}
    assert {r['item']: r['pr'] for r in board.compute(root) if r['item'] != 'team'} == {'A': 'acme/app#6', 'B': None}


SHEPHERD = 'orchestration: open PRs with no shepherd seat running'
GATES = 'orchestration: gates owed with no gate seat running'


def open_prs(root, fake, count=3, rollup=None):
    """count open PRs, each owing its quality gate at its own head, CI green unless rollup says otherwise."""
    write_plan(root, [{'id': f'I-{n}', 'title': 'c', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'status': 'open', 'promise': 'Count', 'acceptance': ['returns 2']}
                      for n in range(1, count + 1)])
    for n in range(1, count + 1):
        fake.prs[str(40 + n)] = make_pr(number=40 + n, head=f'{n}' * 40, body=f'WUWEI-Item: I-{n}')
        fake.prs[str(40 + n)]['statusCheckRollup'] = rollup or fake.prs[str(40 + n)]['statusCheckRollup']


def team(root):
    return [g['text'] for r in board.compute(root) if r['item'] == 'team' for g in r['gaps']]


def seat(root, role, session='s1', agent='a1', kind='seat.started'):
    ws.record(root, kind, {'role': role, 'agent': agent, 'session': session})


def test_open_prs_and_owed_gates_with_no_seat_running_show_one_team_row(root, fake, monkeypatch):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')
    open_prs(root, fake)
    assert team(root) == [SHEPHERD, GATES]
    assert '- team seats: ' + SHEPHERD in board.text(board.compute(root), root)


def test_a_running_seat_in_this_session_clears_its_line(root, fake, monkeypatch):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')
    open_prs(root, fake)
    seat(root, 'shepherd')
    assert team(root) == [GATES]
    seat(root, 'sentinel-quality', agent='a2')
    assert team(root) == []


def test_a_dead_stopped_or_unconfirmed_seat_never_counts_as_running(root, fake, monkeypatch):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's2')
    open_prs(root, fake)
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=6, seconds=1))
    seat(root, 'shepherd', session='s1')  # a session that died without a stop, past the live bound
    monkeypatch.setattr(ws, 'now', lambda: now)
    seat(root, 'shepherd', session='s2', agent='a2')
    seat(root, 'shepherd', session='s2', agent='a2', kind='seat.stopped')
    seat(root, 'sentinel-quality', session='s1', agent='a3')
    seat(root, 'sentinel-quality', session='s1', agent='a3', kind='seat.unconfirmed')
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(days=1))
    seat(root, 'shepherd', session='s2', agent='a4')  # this session's seat from yesterday
    monkeypatch.setattr(ws, 'now', lambda: now)
    assert team(root) == [SHEPHERD, GATES]
    hook.handle(root, 'PostToolUse', {'tool_name': 'Agent', 'tool_input': {'subagent_type': 'shepherd'}, 'tool_response': {'agentId': 'a5'}})
    monkeypatch.delenv('CLAUDE_CODE_SESSION_ID')
    assert team(root) == [SHEPHERD, GATES]  # a seat with no session counts in no session


def test_two_open_prs_need_no_shepherd_line(root, fake, monkeypatch):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')
    open_prs(root, fake, count=2)
    assert team(root) == [GATES]


def test_owed_gates_on_a_head_whose_ci_runs_or_has_not_started_owe_a_gate_seat_and_a_red_head_none(root, fake, monkeypatch):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')  # gates start at push, in parallel with CI (#1221)
    seat(root, 'shepherd')
    open_prs(root, fake, rollup=[{'name': 'test', 'conclusion': '', 'status': 'IN_PROGRESS'}])
    assert team(root) == [GATES]
    open_prs(root, fake, rollup=[{'name': 'test', 'conclusion': 'FAILURE', 'status': 'COMPLETED'}])
    assert team(root) == []  # a red head goes to the builder first


def test_owed_gates_on_a_head_missing_a_required_check_owe_a_gate_seat(root, fake, monkeypatch):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')
    seat(root, 'shepherd')
    fake.protection['main'] = ['build']  # the base requires a check that has not run at the heads
    open_prs(root, fake)
    assert team(root) == [GATES]
    open_prs(root, fake, rollup=[])  # no check started yet
    assert team(root) == [GATES]


def test_a_team_line_is_a_duty_that_never_holds_a_merge(root):
    found = [evidence.gap(SHEPHERD), evidence.gap(GATES)]
    assert {g['kind'] for g in found} == {'duty'} and evidence.blocking(found) == [] and evidence.visible(found) == found


def _owe_pr(root, opened=None):
    plan.owe(root, 'acme/app#7', 'review ping for #7', 'Ana')
    if opened:
        rows = plan.items(root)
        rows[0]['opened'] = opened
        plan.save(root, rows)


def _listed(root):
    return any(r['item'] == 'R-1' for r in board.compute(root)) or any(r['item'] == 'R-1' for r in board.replies(root))


def test_an_owe_keyed_to_a_pr_closes_on_a_slack_send_that_names_the_pr(root, fake):
    _owe_pr(root)
    hook.handle(root, 'PostToolUse', {
        'session_id': 's1', 'tool_name': 'mcp__slack__slack_send_message', 'cwd': str(root),
        'tool_input': {'channel_id': 'C0AD2QW0C4U', 'text': 'Review please: https://github.com/acme/app/pull/7'},
        'tool_response': {'ok': True}})
    assert not _listed(root)
    assert plan.find(root, 'R-1')['status'] == 'done'


def test_an_owe_keyed_to_a_pr_closes_on_a_send_recorded_by_another_session_or_wuwei_sent(root, fake, monkeypatch):
    from wuwei import __main__ as cli
    _owe_pr(root)
    monkeypatch.chdir(root)
    assert cli.main(['sent', 'acme/app#7', 'https://acme.slack.com/archives/C1/p1792392138932809']) == 0
    assert not _listed(root)
    assert 'acme/app#7' in plan.find(root, 'R-1')['reason']


def test_an_owe_keyed_to_a_pr_stays_open_on_an_earlier_send_or_another_pr(root, fake):
    ws.record(root, 'sent', {'tool': 'outside the session', 'refs': ['acme/app#7'], 'link': 'https://x/1'})
    _owe_pr(root, opened=(ws.now() + datetime.timedelta(minutes=1)).isoformat(timespec='seconds'))
    ws.record(root, 'sent', {'tool': 'outside the session', 'refs': ['acme/app#8'], 'link': 'https://x/2'})
    assert _listed(root)
    assert plan.find(root, 'R-1')['status'] == 'open'


def test_an_owe_keyed_to_a_pr_stays_open_on_a_later_send_naming_another_pr(root, fake):
    _owe_pr(root, opened=(ws.now() - datetime.timedelta(minutes=5)).isoformat(timespec='seconds'))
    ws.record(root, 'sent', {'tool': 'outside the session', 'refs': ['acme/app#8'], 'link': 'https://x/2'})
    assert _listed(root)
    assert plan.find(root, 'R-1')['status'] == 'open'


OPENED, BEFORE, AFTER = '2026-10-20T06:11:00+00:00', '2026-10-20T06:10:59Z', '2026-10-20T06:11:00Z'


def node(*comments):
    """An unresolved GraphQL review thread from (login, createdAt) pairs."""
    return {'isResolved': False, 'comments': {'nodes': [{'author': {'login': who}, 'createdAt': at} for who, at in comments]}}


def test_an_owe_keyed_to_a_pr_closes_when_every_unresolved_thread_ends_with_the_owners_reply(root, fake):
    _owe_pr(root, opened=OPENED)
    fake.threads['7'] = [node(('alice', BEFORE), ('owner', AFTER)), node(('owner', BEFORE), ('alice', AFTER))]
    assert _listed(root)
    fake.threads['7'][1] = node(('owner', BEFORE), ('alice', AFTER), ('owner', AFTER))
    assert not _listed(root)
    assert 'owner' in plan.find(root, 'R-1')['reason']


def test_an_owe_stays_open_while_a_thread_ends_with_an_owner_reply_older_than_the_owe(root, fake):
    _owe_pr(root, opened=OPENED)  # the ask is newer than every reply the owner gave on the PR
    fake.threads['7'] = [node(('alice', BEFORE), ('owner', AFTER)), node(('alice', BEFORE), ('owner', BEFORE))]
    assert _listed(root)
    fake.threads['7'][1] = node(('alice', BEFORE), ('owner', AFTER))
    assert not _listed(root)


def test_an_owe_on_the_ccr_route_reads_the_reply_time_there(root, fake):
    fake.graphql = False
    _owe_pr(root, opened=OPENED)
    fake.ccr['7'] = [{'is_resolved': False, 'comments': [{'user': {'login': 'owner'}, 'created_at': BEFORE}]}]
    assert _listed(root)
    fake.ccr['7'][0]['comments'].append({'user': {'login': 'owner'}, 'created_at': AFTER})
    assert not _listed(root)


def test_an_owe_naming_two_prs_stays_open_while_either_waits_on_the_owner(root, fake):
    plan.owe(root, 'acme/app#7 and acme/app#8', 'replies on both', 'Ana')
    rows = plan.items(root)
    rows[0]['opened'] = OPENED
    plan.save(root, rows)
    fake.threads['7'] = [node(('alice', BEFORE), ('owner', AFTER))]
    fake.threads['8'] = [node(('owner', BEFORE), ('alice', AFTER))]
    assert _listed(root)
    fake.threads['8'] = [node(('owner', BEFORE), ('alice', AFTER), ('owner', AFTER))]
    assert not _listed(root)


def test_an_owe_keyed_to_a_pr_stays_open_when_its_threads_are_unreadable(root, fake, monkeypatch):
    _owe_pr(root)
    fake.threads['7'] = [{'isResolved': False, 'comments': {'nodes': [{'author': {'login': 'owner'}}]}}]

    def down(args, timeout=30):
        raise gh.GhError('HTTP 502: Bad Gateway')
    monkeypatch.setattr(gh, 'run', down)
    assert [r['item'] for r in board.replies(root)] == ['R-1']


def test_an_item_naming_an_open_pr_without_its_link_says_so(root, fake):
    write_plan(root, [_item('T', title='take over acme/app#7', approved=True), _item('U', promise='finish #8', approved=True),
                      _item('V', title='take over acme/app#9', approved=True)])
    fake.prs['7'] = make_pr(7, body='by another author')
    fake.prs['8'] = make_pr(8, body='by another author')
    fake.prs['9'] = make_pr(9, body='', state='CLOSED')
    gaps = {r['item']: r['gaps'][0]['text'] for r in board.compute(root) if r['item'] in 'TUV'}
    assert gaps == {'T': 'PR acme/app#7 not linked: add the WUWEI footer naming T',
                    'U': 'PR acme/app#8 not linked: add the WUWEI footer naming U', 'V': 'no pull request yet'}


def test_plan_add_with_pr_links_a_taken_over_pr(root, fake, monkeypatch):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    fake.prs['7'] = make_pr(7, body='by another author')
    assert cli.main(['plan', 'add', 'T', 'take over', '--goal', 'G-1', '--repo', 'acme/app', '--pr', 'acme/app#7',
                     '--value', '3', '--time', '3', '--risk', '3', '--size', '3']) == 0
    assert plan.find(root, 'T')['prs'] == ['acme/app#7']
    assert next(r for r in board.compute(root) if r['item'] == 'T')['pr'] == 'acme/app#7'


def test_an_item_naming_another_items_open_pr_gets_no_not_linked_line(root, fake):
    write_plan(root, [_item('A', promise='start after #9', approved=True), _item('B')])
    fake.prs['9'] = make_pr(9, body='WUWEI-Item: B')
    assert next(r for r in board.compute(root) if r['item'] == 'A')['gaps'][0]['text'] == 'no pull request yet'


def _add(*extra):
    from wuwei import __main__ as cli
    return cli.main(['plan', 'add', 'T', 'take over', '--goal', 'G-1', '--repo', 'acme/app',
                     '--value', '3', '--time', '3', '--risk', '3', '--size', '3', *extra])


def test_plan_add_refuses_a_pr_that_is_not_owner_repo_number(root, fake, monkeypatch):
    import pytest
    monkeypatch.chdir(root)
    for bad in ('7', 'foo', 'acme/app#x'):
        with pytest.raises(SystemExit, match='name the PR as owner/repo#number'):
            _add('--pr', bad)
        assert plan.find(root, 'T') is None


def test_plan_add_keeps_and_merges_recorded_prs_and_matches_the_repo_case(root, fake, monkeypatch):
    monkeypatch.chdir(root)
    _add('--pr', 'Acme/App#7')
    _add('--promise', 'new contract')
    _add('--pr', 'acme/app#8')
    assert plan.find(root, 'T')['prs'] == ['acme/app#7', 'acme/app#8']


def launch(root, session, prompt, agent=None, role='builder'):
    """A builder launch in session: its PreToolUse decision, then (when agent names one) the seat it starts."""
    data = {'subagent_type': f'wuwei:{role}', 'description': 'build', 'prompt': prompt}
    out = hook.handle(root, 'PreToolUse', {'session_id': session, 'tool_name': 'Agent', 'cwd': str(root), 'tool_input': data})
    if agent and not refused(out):  # an accepted launch only
        hook.handle(root, 'PostToolUse', {'session_id': session, 'tool_name': 'Agent', 'cwd': str(root), 'tool_input': data,
                                          'tool_response': {'agentId': agent}})
    return out


def refused(out):
    return out['hookSpecificOutput']['permissionDecisionReason'] if out and out['hookSpecificOutput'].get('permissionDecision') == 'deny' else None


def test_a_live_seat_in_another_session_shows_on_the_board_and_counts_for_the_team_row(root, fake, monkeypatch):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'B')
    open_prs(root, fake)
    launch(root, 'A', 'Item: i-2\nBuild it.', agent='b1')
    seat(root, 'shepherd', session='A', agent='sh1')
    assert team(root) == [GATES]
    rows = [r for r in board.compute(root) if r['item'] == 'I-2']
    assert [g['text'] for r in rows for g in r['gaps'] if 'running' in g['text']] == ['builder running in session A']
    assert '- I-2 c (acme/app#42) [standard, last event 0h ago]: ' in (text := board.text(board.compute(root), root)) and 'builder running in session A [waiting]' in text
    assert not [g for r in board.compute(root) if r['item'] != 'I-2' for g in r['gaps'] if 'running in session' in g['text']]


def test_a_seat_past_the_live_bound_no_longer_counts_in_any_session(root, fake, monkeypatch):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'B')
    open_prs(root, fake)
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=6, minutes=1))
    seat(root, 'shepherd', session='A', agent='old')
    launch(root, 'A', 'Item: I-2', agent='b-old')
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=6, minutes=-1))
    seat(root, 'sentinel-quality', session='A', agent='young')
    monkeypatch.setattr(ws, 'now', lambda: now)
    assert team(root) == [SHEPHERD] and [s['agent'] for s in board.running(root)] == ['young']
    assert refused(launch(root, 'B', 'Item: I-2')) is None


def test_a_launch_for_an_item_another_live_session_holds_is_sent_back_naming_it(root, fake):
    open_prs(root, fake)
    launch(root, 'A', 'Model: claude-opus-5-5 high\nItem: I-1\nBuild it.', agent='b1')
    reason = refused(launch(root, 'B', 'Item: I-1\nBuild it.'))
    assert 'I-1' in reason and 'session A' in reason and 'b1' in reason
    assert refused(launch(root, 'B', 'Item: i-1\n> returns 2', role='sentinel-quality'))  # the plan reads ids without case
    assert ws.rows(root, 'refused')[-1]['data']['session'] == 'B'
    assert refused(launch(root, 'A', 'Item: I-1\nBuild the next part.')) is None  # the holding session itself
    hook.handle(root, 'SubagentStop', launched({'session_id': 'A', 'agent_id': 'b1', 'agent_type': 'wuwei:builder',
                                                'last_assistant_message': 'done', 'cwd': str(root)}))
    assert refused(launch(root, 'B', 'Item: I-1\nBuild it.')) is None  # stopped: free again


@pytest.mark.parametrize('prompt, sent_back', [
    ('Item: I-10\nBuild it.', False),  # I-1 is a prefix of I-10: a different item
    ('Item: I-1x', False), ('Item: I', False),
    ('Item: I-2\nThe brief in session A said `Item: I-1`; leave it alone.', False),  # a quote after the brief's own line
    ('The brief in session A said `Item: I-1`.\nItem: I-2\nBuild it.', False),  # a quote before the brief's own line
    ('> Item: I-1\nItem: I-2', False),  # a quoted line
    ('Item: I-2\nItem: I-1', True),
    ('Item: I-1\nItem: I-2', True), ('  Item: I-1', True), ('Build Item: `I-1`, then stop.', True),
    ('Item:I-1.', True), ('Item: I-1 in acme/app.', True), ('Model: x\nItem: I-1', True),
    ('The brief in session A said `Item: I-1`.\n- Item: I-2', True), ('Done: `Item: I-1`.\n**Item:** I-2', True),  # list and bold lines
    ('- Item: I-1', True), ('* Item: I-1', True), ('**Item:** I-1', True), ('**Item: I-1**', True)])
def test_a_brief_that_quotes_or_wraps_another_items_line_is_judged_by_its_own_item(root, fake, prompt, sent_back):
    open_prs(root, fake, count=3)
    write_plan(root, [{'id': i, 'title': 'c', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'status': 'open', 'promise': 'Count', 'acceptance': ['returns 2']}
                      for i in ('I-1', 'I-10', 'I-1x', 'I', 'I-2')])
    launch(root, 'A', 'Item: I-1', agent='b1')
    assert bool(refused(launch(root, 'B', prompt, agent='b2'))) is sent_back
    held = [s['item'] for s in board.running(root) if s['session'] == 'B']
    assert held == ([] if sent_back else [hook.asked({'prompt': prompt})[0]])


def test_a_seat_recorded_without_a_session_holds_nothing(root, fake):
    open_prs(root, fake)
    ws.record(root, 'seat.started', {'role': 'builder', 'agent': 'x1', 'item': 'I-1'})
    ws.record(root, 'seat.started', {'role': 'builder', 'agent': 'x2', 'item': 'I-1', 'session': ''})
    assert refused(launch(root, 'B', 'Item: I-1')) is None and board.running(root) == []


def test_a_host_session_builder_counts_as_a_live_seat_from_its_record_and_names_its_session(root, fake, monkeypatch):
    """builder-host: no seat.started row (create_session fires no subagent hook); the item's record is the seat."""
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'P')
    open_prs(root, fake)
    plan.mark(root, 'I-2', 'open', '', host='session', session='session_01ABC')
    plan.mark(root, 'I-3', 'open', '', host='agent', session='session_ignored')
    assert [(s['role'], s['item'], s['session']) for s in board.running(root, hosted=True)] == [('builder', 'I-2', 'session_01ABC')]
    assert board.running(root) == []  # the hook's held check: the planner's gate launches on I-2 stay free
    assert [g['text'] for r in board.compute(root) if r['item'] == 'I-2' for g in r['gaps'] if 'running' in g['text']] == ['builder running in session session_01ABC']
    assert refused(launch(root, 'P', 'Item: I-2\nGate it.\n> returns 2', agent='g1', role='sentinel-quality')) is None  # gates stay here
    conftest.claude_record(root, 'item.added', {'session': 'session_01ABC', 'id': 'I-1'})
    conftest.claude_record(root, 'plan.session', {'session': 'session_01ABC'})  # a planner session (#1276)
    assert hook.handle(root, 'Stop', {'session_id': 'session_01ABC', 'cwd': str(root)})['decision'] == 'block'  # its record quiets no Stop
    plan.mark(root, 'I-1', 'open', '', host='session')  # added with --host session, no session recorded yet: no seat, no crash
    assert [s['item'] for s in board.running(root, hosted=True) if s['agent'] != 'g1'] == ['I-2'] and len(board.compute(root)) == 4
    plan.mark(root, 'I-2', 'done', 'merged')
    assert [s['agent'] for s in board.running(root, hosted=True)] == ['g1']


# flow-board: finish before starting. In progress counts across the workspace against the WIP limit; the rest queue.

def wip(root, fake, busy, idle, **extra):
    """busy items with an open PR each (P-1..), idle approved items with none (scores from extra, else 1)."""
    write_plan(root, [{'id': i, 'title': 'c', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'status': 'open', 'approved': True,
                       'score': 1, **extra.get(i, {})} for i in [f'P-{n}' for n in range(1, busy + 1)] + list(idle)])
    for n in range(1, busy + 1):
        fake.prs[str(60 + n)] = make_pr(number=60 + n, head=f'{n}' * 40, body=f'WUWEI-Item: P-{n}')


def first(root):
    return {r['item']: r['gaps'][0]['text'] + ('' if r['gaps'][0]['actionable'] else ' [waiting]')
            for r in board.compute(root) if r['item'] in ('X', 'Y')}


def test_at_the_wip_limit_each_approved_item_with_no_pr_queues_and_the_stop_leaves_it_out(root, fake):
    wip(root, fake, 4, 'XY')
    queued = 'queued: 4 items in progress, WIP limit 4: finish one first [waiting]'
    assert first(root) == {'X': queued, 'Y': queued}
    conftest.planned(root)
    conftest.claude_record(root, 'plan.session', {'session': 's1'})  # a planner session (#1276)
    reason = hook.handle(root, 'Stop', {'session_id': 's1', 'cwd': str(root)})['reason']
    assert 'X' not in reason and 'Y' not in reason and 'Left out' not in reason and 'WIP limit' not in reason


def test_under_the_limit_the_highest_score_fills_the_free_slot(root, fake):
    wip(root, fake, 3, 'XY', Y={'score': 9})
    assert first(root) == {'Y': 'no pull request yet', 'X': 'queued: 3 items in progress, WIP limit 4: finish one first [waiting]'}


def test_a_builder_seat_counts_only_while_live_and_under_four_hours(root, fake, monkeypatch):
    wip(root, fake, 3, 'XY', Y={'score': 9})
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=5))
    ws.record(root, 'seat.started', {'role': 'builder', 'agent': 'b0', 'session': 's1', 'item': 'X'})
    monkeypatch.setattr(ws, 'now', lambda: now)
    assert first(root)['Y'] == 'no pull request yet'  # X does not count: Y takes the one free slot
    ws.record(root, 'seat.started', {'role': 'builder', 'agent': 'b1', 'session': 's2', 'item': 'X'})
    assert first(root) == {'X': 'no pull request yet', 'Y': 'queued: 4 items in progress, WIP limit 4: finish one first [waiting]'}
    ws.record(root, 'seat.stopped', {'role': 'builder', 'agent': 'b1', 'session': 's2'})
    assert first(root)['Y'] == 'no pull request yet'
    ws.record(root, 'seat.started', {'role': 'shepherd', 'agent': 'h1', 'session': 's2', 'item': 'X'})
    assert first(root)['Y'] == 'no pull request yet'  # only a builder seat starts an item
    plan.mark(root, 'X', 'open', '', host='session', session='session_01ABC')  # builder-host: a recorded session builder is in progress
    assert first(root)['Y'] == 'queued: 4 items in progress, WIP limit 4: finish one first [waiting]'


def test_a_running_codex_job_counts_in_progress(root, fake, tmp_path):
    job = tmp_path / 'job.json'
    job.write_text(json.dumps({'status': 'running'}))
    wip(root, fake, 3, 'JY', J={'kind': 'run', 'job': str(job)})
    assert first(root)['Y'] == 'queued: 4 items in progress, WIP limit 4: finish one first [waiting]'
    job.write_text(json.dumps({'status': 'completed'}))
    assert first(root)['Y'] == 'no pull request yet'


def test_the_owners_last_wip_limit_line_holds(root, fake):
    (root / ws.DIR / 'standards.md').write_text('- WIP limit: 2 (2026-10-01)\n- 2026-10-22 WIP limit: 6, the owner\n')
    wip(root, fake, 5, 'XY', Y={'score': 9})
    assert board.limit(root, 'WIP limit', 4) == 6
    assert first(root) == {'Y': 'no pull request yet', 'X': 'queued: 5 items in progress, WIP limit 6: finish one first [waiting]'}
    (root / ws.DIR / 'standards.md').write_text('- 2026-10-22 WIP limit: 6\nWe do not set a WIP limit: 0 here.\n- WIP limit: 99999\n')
    assert board.limit(root, 'WIP limit', 4) == 6  # a line that only mentions the key, or an overlong number, sets nothing
    (root / ws.DIR / 'standards.md').write_bytes('Caf\u00e9 rules\nWIP limit: 5\n'.encode('cp1252'))
    assert board.limit(root, 'WIP limit', 4) == 5 and board.limit(root, 'Seat ceiling', 8) == 8
    (root / ws.DIR / 'standards.md').unlink()
    (root / ws.DIR / 'standards.md').mkdir()  # unreadable: the defaults hold
    assert board.limit(root, 'WIP limit', 4) == 4 and board.compute(root)


def test_the_team_row_names_work_over_the_wip_limit_and_seats_over_the_ceiling(root, fake):
    wip(root, fake, 5, '')
    assert 'orchestration: 5 items in progress, over the WIP limit of 4: finish before starting' in team(root)
    for n in range(9):
        seat(root, 'shepherd' if n else 'sentinel-quality', agent=f'a{n}')
    seat(root, 'builder', session='s2', agent='z')
    assert team(root) == ['orchestration: 5 items in progress, over the WIP limit of 4: finish before starting',
                          'orchestration: 9 seats running, over the ceiling of 8']
    assert [g['actionable'] for r in board.compute(root) if r['item'] == 'team' for g in r['gaps']] == [True, False]  # another session cannot stop these seats
    (root / ws.DIR / 'standards.md').write_text('Seat ceiling: 9\nWIP limit: 5\n')
    assert team(root) == []


def test_hosted_builder_ceiling(root, fake):
    open_prs(root, fake)
    plan.mark(root, 'I-2', 'open', '', host='session', session='s')
    for n in range(8):
        conftest.claude_record(root, 'seat.started', {'session': 's', 'agent': str(n)})
    assert 'over the ceiling' in str(team(root))


def test_only_own_seats_can_cover_own_team_duties(root, fake):
    open_prs(root, fake)
    conftest.planned(root)
    conftest.claude_record(root, 'plan.session', dict(session='s1'))
    conftest.claude_record(root, 'seat.started', dict(session='peer', role='shepherd', agent='other'))
    with ws.calling(('claude', 's1')):
        assert 'no shepherd' in board.text(board.personal(root, board.rows(root)))
        ws.record(root, 'seat.started', dict(role='shepherd', agent='local'))
        assert 'no shepherd' not in board.text(board.personal(root, board.rows(root)))


def test_receipt_closes_other_lane_without_naming_it(root, monkeypatch):
    monkeypatch.setenv('WUWEI_LANE', 'blue')
    item = plan.owe(root, THREAD, 'question', 'reader')
    monkeypatch.delenv('WUWEI_LANE')
    assert _post(root, {'ok': True}) is None
    assert plan.find(root, item['id'])['status'] == 'done'


@pytest.mark.parametrize('limit', ['bad', '0'])
def test_goal_gap_personal(root, fake, limit):
    ws.set_config(root, 'allow', 'auto-approve')
    (root / ws.DIR / 'goals.md').write_text(f'## G-1\nLimit: {limit}\n')
    write_plan(root, [_item('A', approved=False)])
    rows = board.compute(root)
    label = 'invalid Limit: bad' if limit == 'bad' else 'goal limit 0'
    assert label in board.text(board.personal(root, rows, mine={'A'}))
    assert label in board.handover(root, ws.ledger(root), rows)


def test_invalid_limit_with_pr(root, fake):
    ws.set_config(root, 'allow', 'auto-approve')
    (root / ws.DIR / 'goals.md').write_text('## G-1\nLimit: bad\n')
    write_plan(root, [_item('A', approved=False)])
    fake.prs['9'] = make_pr(9, body='WUWEI-Item: A')
    row = next(r for r in board.compute(root) if r['item'] == 'A')
    assert len(row['gaps']) > 1 and 'invalid Limit: bad' in board.text([row])


def test_invalid_limit_after_approval(root, fake):
    ws.set_config(root, 'allow', 'auto-approve')
    (root / ws.DIR / 'goals.md').write_text('## G-1\nLimit: bad\n')
    write_plan(root, [_item('A', approved=True)])
    rows = board.rows(root)
    assert 'invalid Limit: bad' in board.text(rows) and 'queued:' not in board.text(rows)
    assert rows[0]['gaps'][0]['text'] == 'no pull request yet'
    assert plan.find(root, 'A')['approved']
