import datetime
import io
import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_day_end
from conftest import answered, claude_record, footer, make_pr, planned, write_plan
from test_day_end import HUMAN, idle, turns
from test_hook import opened, start
from wuwei import __main__ as cli
from wuwei import board, hook, plan, report, ws

day = test_day_end.day


def item(key, score=1, **fields):
    return {'id': key, 'title': 'work\n' + 'x' * 400, 'repo': 'acme/app', 'approved': True, 'score': score} | fields


def note(root):
    return root / ws.DIR / 'handover.md'


def resume(capsys):
    capsys.readouterr()
    assert cli.main(['plan', 'pass']) == 0
    return capsys.readouterr().out


def answer(root, text):
    ws.record(root, 'prompt', {'answers': {'scope: ship?': text}})


def test_close_and_pass(day, fake, capsys):
    write_plan(day, [item('LOW'), item('HIGH', 3), item('NEW', 10), item('ASK', 20, status='parked', reason='owner: choose\nnow')])
    for n, key in enumerate(('LOW', 'HIGH'), 42):
        fake.prs[str(n)] = {**make_pr(body=footer(key)), 'number': n}
    answer(day, 'first\nchoice')
    report.close(day)
    saved = note(day).read_text(encoding='utf-8')
    assert saved.startswith('Handover: continue HIGH\n')
    assert all(t in saved for t in ('LOW', 'acme/app#42', 'acme/app#43', 'ASK', r'[owner] waiting on owner: choose\nnow', r'first\nchoice'))
    assert 'x' * 200 not in saved and ': no pull request yet' in saved
    assert resume(capsys).startswith(saved)
    answer(day, 'second')
    report.close(day)
    saved = note(day).read_text(encoding='utf-8')
    assert 'second' in saved and r'first\nchoice' not in saved


def test_idle_and_same_session_pass(day, capsys):
    write_plan(day, [item('A'), item('B', 5), item('BLOCK', 10, after=['A']), item('OTHER', 20, lane='red')])
    turns(day, [(30, 'work', HUMAN)])
    assert idle(capsys)[0] == 0
    saved = note(day).read_text(encoding='utf-8')
    assert saved.startswith('Handover: continue B\n') and '[waiting] waiting on A' in saved and 'OTHER' not in saved
    assert resume(capsys).startswith(saved)
    answer(day, 'ship')
    out = resume(capsys)
    assert 'last session did not close' not in out and 'ship' in out


def test_start_scope_and_empty(day, monkeypatch, capsys):
    before = start(day)
    assert not note(day).exists() and resume(capsys).startswith('plan pass recorded')
    assert start(day) == before and not note(day).exists()
    write_plan(day, [item('MINE'), item('THEIRS'), item('ELSEWHERE', lane='red')])
    planned(day)
    claude_record(day, 'plan.session', {'session': 'other'})
    claude_record(day, 'item.added', {'session': 'other', 'id': 'THEIRS'})
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')
    assert 'last session did not close' not in start(day)
    for text in (note(day).read_text(encoding='utf-8'), resume(capsys)):
        assert 'continue MINE' in text and 'THEIRS' not in text and 'ELSEWHERE' not in text


def test_upgrade_damage_and_link(day, capsys):
    write_plan(day, [item('OLD', approved=False)])
    ws.record(day, 'day.closed', {})
    path = note(day)
    assert resume(capsys).startswith('Handover: waiting\n')
    path.write_bytes(b'\xff')
    assert 'OLD' in resume(capsys)
    path.unlink()
    target = day / 'target'
    target.write_text('planted', encoding='utf-8')
    path.symlink_to(target)
    out = resume(capsys)
    assert 'OLD' in out and 'planted' not in out and target.read_text(encoding='utf-8') == 'planted'


def test_lane_decisions_and_second_close(day, monkeypatch, capsys):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')
    monkeypatch.setenv('WUWEI_LANE', 'blue')
    write_plan(day, [item('BLUE', lane='blue'), item('RED', lane='red')])
    ws.record(day, 'prompt', {'lane': 'red', 'answers': {'secret': 'private'}})
    from test_hook import answer as respond
    respond(day, 'scope: old', 'before')
    assert 'before' in resume(capsys)
    assert 'BLUE' in report.day(day) and 'scope: old' in ws.answers(day)[0]
    report.close(day)
    ws.record(day, 'prompt', {'lane': 'blue', 'answers': {'new': 'after', 'empty': ''}})
    report.close(day)
    text = resume(capsys)
    assert 'new -> after' in text and 'before' not in text and 'private' not in text and 'empty' not in text
    assert 'last session did not close' not in text and 'RED' not in text


def test_work_after_close_and_unwritable_file(day, capsys):
    write_plan(day, [item('WAIT', 100, approved=False), item('GO')])
    report.close(day)
    ws.record(day, 'item.updated', {'id': 'GO'})
    note(day).unlink()
    note(day).mkdir()
    text = resume(capsys)
    assert text.startswith('Handover: continue GO') and 'last session did not close' not in text


def test_active_builder_and_ready_pr(day, fake, capsys):
    write_plan(day, [item('LIVE', 50), item('READY'), item('NEW', 10)])
    ws.record(day, 'seat.started', {'session': 'p', 'agent': 'a', 'role': 'builder', 'item': 'LIVE'})
    fake.prs['42'] = make_pr(body=footer('READY'))
    assert resume(capsys).startswith('Handover: continue READY')


def test_no_second_builder_or_hidden_dependency(day, capsys):
    write_plan(day, [item('BUSY', 30), item('HERE', after=['HIDDEN']), item('HIDDEN', lane='red'), item('FREE')])
    ws.record(day, 'seat.started', {'session': 'p', 'agent': 'a', 'role': 'builder', 'item': 'BUSY'})
    text = resume(capsys)
    assert 'HIDDEN' not in text and text.startswith('Handover: continue FREE')


def test_variable_pass_reply(day):
    from test_hook import plan_pass
    plan_pass(day, 's1', 'cat handover.md', 'Handover: waiting\n')
    assert not list(ws.rows(day, 'plan.session'))
    plan_pass(day, 's1', '$W plan pass', 'Handover: waiting\nplan pass recorded; the day is open\n')
    assert list(ws.rows(day, 'plan.session'))


def test_ready_without_gaps_and_unapproved_start(day, monkeypatch, capsys):
    from wuwei import board
    write_plan(day, [item('READY'), item('UNAPPROVED', 30, approved=False)])
    rows = [{'item': 'READY', 'title': 'ready', 'pr': 'acme/app#5', 'gaps': []},
            {'item': 'UNAPPROVED', 'title': 'pending', 'score': 30, 'pr': None, 'gaps': [board.evidence.gap('no repository')]}]
    monkeypatch.setattr(board, 'rows', lambda *_: rows)
    out = resume(capsys)
    assert 'continue READY' in out and 'ready to merge' in out
    rows.pop(0)
    assert resume(capsys).startswith('Handover: waiting')


def test_only_this_planners_decisions(day, monkeypatch, capsys):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')
    write_plan(day, [item('HERE')])
    planned(day)
    claude_record(day, 'plan.session', {'session': 's1'})
    answer(day, 'local')
    claude_record(day, 'prompt', {'session': 's2', 'answers': {'secret': 'private'}})
    report.close(day)
    saved = note(day).read_text(encoding='utf-8')
    assert 'local' in saved and 'private' not in saved
    assert resume(capsys).startswith(saved)


def test_recovery_starts_a_new_decision_window(day, capsys):
    write_plan(day, [item('OPEN')])
    answer(day, 'earlier')
    assert 'earlier' in resume(capsys)
    answer(day, 'later')
    out = resume(capsys)
    assert 'later' in out and 'earlier' not in out


def planner_work(root, session, key, checkpoint='day.closed', host='claude', lane='default'):
    with ws.calling((host, session)):
        ws.record(root, 'plan.session', {'session': session})
        ws.record(root, 'item.added', {'id': key, 'lane': lane})
        ws.record(root, 'prompt', {'answers': {'scope: ship?': 'choice-' + key}, 'lane': lane})
        if checkpoint:
            ws.record(root, checkpoint, {'lane': lane})


def test_new_planner_claims_on_first_pass(day, monkeypatch, capsys):
    write_plan(day, [item('WORK'), item('FREE', 0)])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')
    planned(day)
    claude_record(day, 'plan.session', {'session': 's1'})
    answer(day, 'approved yesterday')
    report.close(day)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's2')
    assert 'Handover:' not in opened(day, 's2')
    out = resume(capsys)
    assert out.startswith('Handover: continue WORK\n') and 'approved yesterday' in out
    assert 'continue WORK' in opened(day, 's2')
    assert 'continue WORK' in resume(capsys)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's3')
    assert 'WORK' not in resume(capsys)


def test_quiet_codex_planner_and_active_peer(day, monkeypatch, capsys):

    from wuwei import board
    write_plan(day, [item('LOST'), item('ACTIVE', 50), item('FREE', 0)])
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=board.STALE_HOURS + 1))
    planner_work(day, 's1', 'LOST', None, 'codex')
    monkeypatch.setattr(ws, 'now', lambda: now)
    planner_work(day, 'active', 'ACTIVE', None)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's2')
    claude_record(day, 'plan.session', {'session': 's2'})
    assert 'continue LOST (last session did not close)' in opened(day, 's2')
    out = resume(capsys)
    assert out.startswith('Handover: continue LOST (last session did not close)')
    assert 'choice-LOST' in out and 'FREE' in out and 'ACTIVE' not in out


def test_all_stopped_holders_and_own_work_first(day, monkeypatch, capsys):
    write_plan(day, [item('OLDER', 8), item('LAST'), item('RED', lane='red'), item('FREE', 0)])
    planner_work(day, 'old', 'OLDER')
    planner_work(day, 'last', 'LAST', 'day.idle')
    planner_work(day, 'red', 'RED', lane='red')
    monkeypatch.setenv('CODEX_THREAD_ID', 'next')
    out = resume(capsys)
    assert out.startswith('Handover: continue OLDER\n') and 'choice-LAST' in out and 'FREE' in out
    assert 'choice-OLDER' in out and 'RED' not in out
    out = resume(capsys)
    assert 'continue OLDER' in out and 'choice-OLDER' in out and 'choice-LAST' in out and '- LAST ' not in out


def test_active_or_reopened_planner_never_hands_over(day, monkeypatch, capsys):
    write_plan(day, [item('BUSY')])
    planner_work(day, 'busy', 'BUSY', None)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'next')
    assert resume(capsys).startswith('plan pass recorded')
    claude_record(day, 'day.closed', {'session': 'busy'})
    claude_record(day, 'item.updated', {'id': 'BUSY', 'session': 'busy'})
    assert resume(capsys).startswith('plan pass recorded')


def test_legacy_close_and_unclaimed_item(day, monkeypatch, capsys):
    write_plan(day, [item('OLD'), item('FREE', 3)])
    with ws.calling(('claude', 'old')):
        ws.record(day, 'item.added', {'id': 'OLD'})
        ws.record(day, 'plan.session', {'session': 'old'})
        answer(day, 'legacy')
        ws.record(day, 'day.closed', {})
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    out = resume(capsys)
    assert out.startswith('Handover: continue FREE\n') and 'legacy' in out


def test_recent_heartbeat_and_nonplanner_are_private(day, monkeypatch, capsys):
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=5))
    write_plan(day, [item('BUSY'), item('READY')])
    planner_work(day, 'busy', 'BUSY', None)
    monkeypatch.setattr(ws, 'now', lambda: now)
    claude_record(day, 'watch.pass', {'session': 'busy'})
    claude_record(day, 'day.closed', {'session': 'other'})
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    out = resume(capsys)
    assert 'continue READY' in out and 'BUSY' not in out


def test_same_id_on_different_hosts_and_no_claim_when_waiting(day, monkeypatch, capsys):
    write_plan(day, [item('WAIT', approved=False)])
    planner_work(day, 'same', 'WAIT')
    monkeypatch.setenv('CODEX_THREAD_ID', 'same')
    assert resume(capsys).startswith('Handover: waiting\n')
    assert 'claim' not in ws.ledger(day)[-1]['data']


def test_one_claim_per_pass(day, monkeypatch, capsys):
    write_plan(day, [item('FIRST', 9), item('SECOND')])
    planner_work(day, 'one', 'FIRST')
    planner_work(day, 'two', 'SECOND')
    for session, key in [('three', 'FIRST'), ('four', 'SECOND')]:
        monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', session)
        assert 'continue ' + key in resume(capsys)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'five')
    assert resume(capsys).startswith('plan pass recorded')


def test_checkpoint_cannot_take_over_or_include_a_foreign_decision(day, monkeypatch, capsys):
    write_plan(day, [item('WORK')])
    planner_work(day, 'old', 'WORK')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    report.close(day)
    assert not note(day).exists()
    assert 'choice-WORK' in resume(capsys)


@pytest.mark.parametrize('action', ['restore', '--ack', '--record', 'other lane'])
def test_any_work_reopens_the_holder(day, monkeypatch, capsys, action):
    monkeypatch.setenv('WUWEI_LANE', 'blue')
    write_plan(day, [item('WORK', lane='blue', status='open')])
    planner_work(day, 'one', 'WORK', lane='blue')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    if action == 'restore':
        assert cli.main(['plan', 'park', 'WORK', '--reason', 'later']) == 0
        assert cli.main(['plan', 'restore', 'WORK']) == 0
    elif action == 'other lane':
        ws.record(day, 'new.activity', {'lane': 'red'})
    else:
        assert cli.main(['watch', action, 'busy']) == 0
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert resume(capsys).startswith('plan pass recorded')


def test_live_builder_with_pr_never_claimed(day, fake, monkeypatch, capsys):
    write_plan(day, [item('WORK')])
    fake.prs['42'] = make_pr(body=footer('WORK'))
    with ws.calling(('claude', 'one')):
        ws.record(day, 'seat.started', {'item': 'WORK', 'role': 'builder', 'agent': 'live'})
        assert cli.main(['close']) == 0
    for session in ('two', 'three'):
        monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', session)
        assert 'continue WORK' not in resume(capsys)
        assert not {'claim', 'item'} & ws.ledger(day)[-1]['data'].keys()


def test_shell_sees_only_free_work(day, capsys):
    write_plan(day, [item('BUSY', 9), item('FREE')])
    planner_work(day, 'one', 'BUSY', None)
    out = resume(capsys)
    assert 'BUSY' not in out and 'continue FREE' in out
    assert 'claim' not in ws.ledger(day)[-1]['data']


@pytest.mark.parametrize('first', [None, 'scheduled'])
def test_unclaimed_close_to_first_pass(day, monkeypatch, capsys, first):
    write_plan(day, [item('FREE', title='plain')])
    if first:
        monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', first)
        assert 'continue FREE' in resume(capsys)
    answer(day, 'keep this')
    assert cli.main(['close']) == 0
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'next')
    out = resume(capsys)
    assert '- FREE plain : no pull request yet' in out and 'keep this' in out


def test_idle_close_and_retro_keep_decision(day, monkeypatch, capsys):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'p1')
    write_plan(day, [item('FREE')])
    turns(day, [(30, 'work', HUMAN)])
    answer(day, 'approved blue')
    assert idle(capsys)[0] == 0
    assert 'approved blue' in note(day).read_text(encoding='utf-8')
    assert cli.main(['close']) == 0
    assert 'approved blue' in note(day).read_text(encoding='utf-8')
    for kind in ('seat.started', 'seat.stopped'):
        ws.record(day, kind, {'agent': 'retro', 'role': 'steward'})
    ws.record(day, 'day.ended', {})
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'next')
    assert 'approved blue' in resume(capsys)


def test_claim_preserves_stale_builder(day, monkeypatch, capsys):
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=7))
    write_plan(day, [item('WORK', host='session', session='builder', status='open')])
    planner_work(day, 'one', 'WORK', None)
    monkeypatch.setattr(ws, 'now', lambda: now)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert 'continue WORK' in resume(capsys)
    data = ws.ledger(day)[-1]['data']
    assert data.get('claim') == 'WORK' and 'item' not in data
    ws.cache_put(day, 'board', None)
    assert 'stale: no event' in resume(capsys)


def test_full_ids_and_visible_limits(day, monkeypatch, capsys):
    key = 'x' * 130
    write_plan(day, [item(key + '1'), item(key + '2', 2), item('ASK', status='parked', reason='owner: ' + 'r' * 2001)])
    with ws.calling(('claude', 'old')):
        planned(day, 'old')
        ws.record(day, 'plan.session', {})
        answer(day, 'Proceed ' + 'a' * 150 + ' except Europe')
        answer(day, 'z' * 2001)
        assert cli.main(['close']) == 0
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    out = resume(capsys)
    assert out.startswith('Handover: continue ' + key + '2\n') and key + '1' in out
    assert 'except Europe' in out and 'z' * 2000 + ' [cut]' in out and 'r' * 1900 + ' [cut]' in out
    assert 'x' * 110 + ' [cut]' in out


def test_escape_unprintable_fields(day, monkeypatch, capsys):
    raw = '東京é\x1b\u202e\ud800\n'
    key = 'WORK' + raw
    write_plan(day, [item(key, title=raw), item('WAIT', status='parked', reason='owner: ' + raw)])
    with ws.calling(('claude', 'old')):
        planned(day, 'old')
        ws.record(day, 'plan.session', {})
        answer(day, raw)
        assert cli.main(['close']) == 0
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    out = resume(capsys)
    assert out.count(r'東京é\x1b\u202e\ud800\n') == 5
    assert out.startswith(note(day).read_text(encoding='utf-8'))


def test_stopped_holder_withdraws_only_its_own_claim(day, monkeypatch, capsys):
    write_plan(day, [item('HELD'), item('FREE', 2)])
    planner_work(day, 'one', 'HELD')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert cli.main(['close']) == 0
    saved = note(day).read_text(encoding='utf-8')
    assert 'FREE' in saved and '- HELD ' not in saved
    assert 'continue FREE' in resume(capsys)
    assert '- HELD ' not in resume(capsys)


def test_close_with_item_then_idle_keeps_the_answer(day, monkeypatch, capsys):
    write_plan(day, [item('HELD')])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'p1')
    turns(day, [(30, 'work', HUMAN)])
    planned(day, 'p1')
    answer(day, 'do not ship')
    assert idle(capsys)[0] == 0
    assert cli.main(['close']) == 0
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert 'do not ship' in resume(capsys)
    assert 'last session did not close' not in resume(capsys)


def test_planner_preview_then_pass_uses_all_stopped_holders(day, monkeypatch, capsys):
    write_plan(day, [item('FIRST', 4), item('SECOND'), item('RUNNING', 10)])
    planner_work(day, 'one', 'FIRST')
    planner_work(day, 'two', 'SECOND')
    planner_work(day, 'busy', 'RUNNING')
    claude_record(day, 'seat.stopped', {'session': 'busy', 'agent': 'a', 'role': 'builder'})
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'next')
    claude_record(day, 'plan.session', {'session': 'next'})
    assert 'continue FIRST' in opened(day, 'next')
    text = resume(capsys)
    assert 'choice-FIRST' in text and 'choice-SECOND' in text and 'RUNNING' not in text


def test_decision_limit_includes_the_last_character(day, monkeypatch, capsys):
    write_plan(day, [item('WORK', title='é' * 120)])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'own')
    planner_work(day, 'own', 'WORK', None)
    answer(day, '文' * 2000)
    text = resume(capsys)
    assert '文' * 2000 in text and 'é' * 120 in text and '[cut]' not in text
    assert 'claim' not in ws.ledger(day)[-1]['data']


@pytest.mark.parametrize('clone, winner', [('aaaa', 'one'), ('ffff', 'two')])
def test_same_second_claim_uses_ledger_order(day, monkeypatch, capsys, clone, winner):
    from wuwei import board
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now)
    write_plan(day, [item('WORK')])
    monkeypatch.setattr(ws, 'clone', lambda _: 'bbbb')
    planner_work(day, 'one', 'WORK')
    monkeypatch.setattr(ws, 'clone', lambda _: clone)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert 'continue WORK' in resume(capsys)
    assert ws.rows(day, 'plan.pass')[0]['data']['claim'] == 'WORK'
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', winner)
    assert 'WORK' in board.scope(day, ws.ledger(day))[0]


def test_hosted_builder_with_pr_keeps_its_item(day, fake, monkeypatch, capsys):
    write_plan(day, [item('LIVE', status='open', host='session', session='builder')])
    fake.prs['42'] = make_pr(body=footer('LIVE'))
    planner_work(day, 'old', 'LIVE')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    assert resume(capsys).startswith('Handover: waiting')
    assert 'claim' not in ws.ledger(day)[-1]['data']


def test_old_session_field_on_agent_item_is_not_a_running_builder(day, monkeypatch, capsys):
    write_plan(day, [item('FREE', status='open', host='agent', session='retired')])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    assert 'continue FREE' in resume(capsys)


def test_shared_reply_stays_separate_from_lane_answers(day, monkeypatch, capsys):
    write_plan(day, [item('OWN')])
    plan.owe(day, 'thread', 'send update', 'reader')
    with ws.calling(('claude', 'old')):
        answer(day, 'unrelated')
        ws.record(day, 'day.closed', {})
    planner_work(day, 'own', 'OWN', None)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'own')
    out = resume(capsys)
    assert 'continue OWN' in out and 'unrelated' in out and 'send update' not in out
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    assert 'send update' in resume(capsys)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'third')
    assert 'send update' not in resume(capsys)


def test_empty_direct_pass_leaves_start_unchanged(day, monkeypatch, capsys):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'empty')
    before = opened(day, 'empty')
    assert resume(capsys).startswith('plan pass recorded')
    assert opened(day, 'empty') == before and not note(day).exists()


def test_completed_holding_does_not_hide_lane_decision(day, monkeypatch, capsys):
    write_plan(day, [item('OLD'), item('FREE')])
    planner_work(day, 'one', 'OLD', None)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    assert cli.main(['plan', 'done', 'OLD', '--reason', 'finished']) == 0
    answer(day, 'hold until Friday')
    assert cli.main(['close']) == 0
    assert 'hold until Friday' in note(day).read_text(encoding='utf-8')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert 'hold until Friday' in resume(capsys)


def test_dated_decision_survives_transfer(day, monkeypatch, capsys):
    write_plan(day, [item('OLD'), item('NEW', 0)])
    planner_work(day, 'one', 'OLD')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert 'continue OLD' in resume(capsys)
    assert cli.main(['plan', 'done', 'OLD', '--reason', 'finished']) == 0
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'three')
    out = resume(capsys)
    assert 'continue NEW' in out and '- OLD ' not in out
    assert f'Owner {ws.now().date()}: scope: ship? -> choice-OLD' in out


def test_waiting_pass_recovers_answer_once_quiet(day, monkeypatch, capsys):
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=5))
    write_plan(day, [item('FREE', approved=False)])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    assert resume(capsys).startswith('Handover: waiting')
    answer(day, 'Only ship FREE in EU')
    monkeypatch.setattr(ws, 'now', lambda: now)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    out = resume(capsys)
    assert 'Only ship FREE in EU' in out and 'last session did not close' in out
    assert 'last session did not close' not in resume(capsys)


def test_seven_days_and_lane_specific_pass(day, monkeypatch, capsys):
    now = ws.now().replace(microsecond=0)
    write_plan(day, [item('WORK')])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(days=7, seconds=1))
    answer(day, 'expired')
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(days=7))
    answer(day, 'boundary')
    monkeypatch.setattr(ws, 'now', lambda: now)
    out = resume(capsys)
    assert 'expired' not in out and 'boundary' in out
    answer(day, 'default only')
    monkeypatch.setenv('WUWEI_LANE', 'blue')
    assert 'default only' not in resume(capsys)
    monkeypatch.delenv('WUWEI_LANE')
    assert 'default only' in resume(capsys)


def test_later_clean_close_supersedes_older_crash(day, monkeypatch, capsys):
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=5))
    write_plan(day, [item('CRASH'), item('CLEAN')])
    planner_work(day, 'old', 'CRASH', None)
    monkeypatch.setattr(ws, 'now', lambda: now)
    planner_work(day, 'new', 'CLEAN')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'next')
    out = resume(capsys)
    assert 'CRASH' in out and 'CLEAN' in out and 'last session did not close' not in out


@pytest.mark.parametrize('kind', ['pass', 'answer', 'holding'])
def test_last_lane_session_without_current_items(day, monkeypatch, capsys, kind):
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=5))
    write_plan(day, [item('FREE', approved=False)])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    if kind == 'pass':
        resume(capsys)
    elif kind == 'answer':
        answer(day, 'wait')
    else:
        claude_record(day, 'plan.session', {'session': 'one'})
        ws.record(day, 'item.added', {'id': 'FINISHED'})
    monkeypatch.setattr(ws, 'now', lambda: now)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert 'last session did not close' in resume(capsys)
    assert 'last session did not close' not in resume(capsys)


def test_stop_reminder_preserves_checkpoint(day, monkeypatch, capsys):
    from test_hook import stop
    monkeypatch.delenv('WUWEI_DAY_END', raising=False)
    write_plan(day, [item('ABC'), item('OTHER')])
    planner_work(day, 'two', 'OTHER', None)
    planner_work(day, 'one', 'ABC')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert 'continue OTHER' in resume(capsys)
    stop(day, session='one')
    assert ws.ledger(day)[-1]['kind'] == 'stop.reminded'
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'three')
    assert 'continue ABC' in resume(capsys)


def test_ignore_unanswered_prompt_and_other_lane(day, monkeypatch, capsys):
    write_plan(day, [item('FREE')])
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=5))
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    ws.record(day, 'prompt', {'answers': {}})
    monkeypatch.setenv('WUWEI_LANE', 'blue')
    resume(capsys)
    monkeypatch.delenv('WUWEI_LANE')
    monkeypatch.setattr(ws, 'now', lambda: now)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert resume(capsys).startswith('Handover: continue FREE\n')


def test_callers_close_does_not_hide_previous_interruption(day, monkeypatch, capsys):
    write_plan(day, [item('FREE')])
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=5))
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    claude_record(day, 'plan.session', {'session': 'one'})
    ws.record(day, 'item.updated', {'item': 'PAST'})
    monkeypatch.setattr(ws, 'now', lambda: now)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    answer(day, 'today')
    assert cli.main(['close']) == 0
    assert 'last session did not close' in resume(capsys)


@pytest.mark.parametrize('minutes', [30, 270])
def test_idle_without_visible_items_releases_decision(day, monkeypatch, capsys, minutes):
    then = ws.now() - datetime.timedelta(minutes=minutes)
    monkeypatch.setattr(ws, 'now', lambda: then)
    write_plan(day, [item('FREE', approved=False)])
    planner_work(day, 'one', 'FREE')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    turns(day, [(0, 'work', HUMAN)], 'two')
    assert resume(capsys).startswith('Handover: waiting')
    answer(day, 'Only ship FREE in EU')
    plan.approve(day, 'Approve')
    note(day).unlink()
    monkeypatch.setattr(ws, 'now', lambda: then + datetime.timedelta(minutes=30))
    assert idle(capsys)[0] == 0
    assert not note(day).exists()
    monkeypatch.setattr(ws, 'now', lambda: then + datetime.timedelta(minutes=minutes))
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'three')
    out = resume(capsys)
    assert out.startswith('Handover: continue FREE\n') and 'Only ship FREE in EU' in out


def test_empty_idle_has_no_visible_effect(day, monkeypatch, capsys):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    turns(day, [(30, 'work', HUMAN)], 'one')

    def visible():
        code = cli.main(['watch', '--due'])
        return code, capsys.readouterr().out, hook.closed(day), report.day(day), opened(day, 'one')

    before = visible()
    assert idle(capsys)[0] == 0
    assert visible() == before and not note(day).exists()
    assert ws.ledger(day)[-1]['kind'] == 'day.idle'


@pytest.mark.parametrize(('asked', 'confirmed', 'legacy'), [('blue', 'default', False), ('default', 'blue', False), ('default', 'blue', True)])
def test_stop_confirms_question_lane(day, monkeypatch, capsys, asked, confirmed, legacy):
    write_plan(day, [item('OWN'), item('BLUE', lane='blue')])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    monkeypatch.setenv('WUWEI_LANE', asked)
    payload = answered(day, ['scope: ship?'], {'scope: ship?': 'EU only'}, session='one')
    path = Path(payload['transcript_path'])
    transcript = path.read_text(encoding='utf-8')
    path.write_text(transcript.splitlines()[0] + '\n', encoding='utf-8')
    hook.handle(day, 'PostToolUse', payload)
    assert not ws.rows(day, 'prompt')
    if legacy:
        pending = next((day / ws.DIR / 'cache').glob('answer-*.json'))
        entry = json.loads(pending.read_text(encoding='utf-8'))
        entry.pop('lane', None)
        pending.write_text(json.dumps(entry), encoding='utf-8')
    monkeypatch.setenv('WUWEI_LANE', confirmed)
    path.write_text(transcript, encoding='utf-8')
    hook.handle(day, 'Stop', {'session_id': 'one', 'cwd': str(day)})
    expected = confirmed if legacy else asked
    assert ws.rows(day, 'prompt')[0]['data'].get('lane') == (None if expected == 'default' else expected)
    assert cli.main(['close']) == 0
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    for lane in ('default', 'blue'):
        monkeypatch.setenv('WUWEI_LANE', lane)
        out = resume(capsys)
        assert ('EU only' in out) == (lane == expected)


def change_timestamp(day, stamp):
    path = next((day / ws.DIR / 'ledger').glob('*.jsonl'))
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    if stamp is None:
        del rows[-1]['ts']
    else:
        rows[-1]['ts'] = stamp
    path.write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8')


@pytest.mark.parametrize('damage', [None, '\ud800', '\n', 'bad'])
def test_unusable_timestamp_is_neither_decision_nor_interruption(day, monkeypatch, capsys, damage):
    write_plan(day, [item('FREE')])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    answer(day, 'damaged')
    change_timestamp(day, '2026-12-2' + damage if damage is not None else None)
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime(2026, 12, 24, tzinfo=datetime.UTC))
    if damage != '\ud800':
        monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    out = resume(capsys)
    assert out.startswith('Handover: continue FREE\n') and 'damaged' not in out
    assert 'Owner ' not in note(day).read_text(encoding='utf-8') and ws.rows(day, 'plan.pass')


def test_four_hour_boundary(day, monkeypatch, capsys):
    then = ws.now().replace(microsecond=0)
    monkeypatch.setattr(ws, 'now', lambda: then)
    write_plan(day, [item('WORK')])
    planner_work(day, 'one', 'WORK', None)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    monkeypatch.setattr(ws, 'now', lambda: then + datetime.timedelta(hours=4))
    assert resume(capsys).startswith('plan pass recorded')
    monkeypatch.setattr(ws, 'now', lambda: then + datetime.timedelta(hours=4, seconds=1))
    assert 'continue WORK' in resume(capsys)


def test_owner_day_uses_parsed_date_even_with_unusual_separator(day, monkeypatch, capsys):
    write_plan(day, [item('FREE')])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    answer(day, 'confirmed')
    change_timestamp(day, ws.today().replace('-', '') + '\n000000')
    assert f'Owner {ws.today()}: scope: ship? -> confirmed' in resume(capsys)


def test_undated_holding_does_not_make_unrelated_activity_an_interruption(day, monkeypatch, capsys):
    write_plan(day, [item('FREE')])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=5))
    claude_record(day, 'plan.session', {'session': 'one'})
    ws.record(day, 'item.added', {'id': 'OLD'})
    change_timestamp(day, None)
    monkeypatch.setattr(ws, 'now', lambda: now)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert resume(capsys).startswith('Handover: continue FREE\n')


def test_invalid_activity_does_not_reopen_close(day, monkeypatch, capsys):
    write_plan(day, [item('FREE')])
    planner_work(day, 'one', 'FREE')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    ws.record(day, 'watch.pass', {})
    change_timestamp(day, 'invalid')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert resume(capsys).startswith('Handover: continue FREE\n')


def test_unknown_or_busy_idle_records_no_stop(day, monkeypatch, capsys):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    assert idle(capsys)[0] == 2
    turns(day, [(1, 'work', HUMAN)], 'one')
    assert idle(capsys)[0] == 1
    assert not ws.rows(day, 'day.idle')


def test_mixed_offsets_keep_active_planner_private(day, monkeypatch, capsys):
    write_plan(day, [item('FREE')])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime.fromisoformat('2026-12-24T13:00:00+06:00'))
    ws.record(day, 'plan.session', {'session': 'one'})
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime.fromisoformat('2026-12-24T10:00:00Z'))
    ws.record(day, 'item.added', {'id': 'FREE'})
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime.fromisoformat('2026-12-24T11:00:00Z'))
    answer(day, 'EU only')
    assert not ws.verify(day)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime.fromisoformat('2026-12-24T12:00:00Z'))
    assert resume(capsys) == 'plan pass recorded; the day is open\n'
    assert 'claim' not in ws.rows(day, 'plan.pass')[-1]['data']
    assert not note(day).exists()


def test_mixed_offsets_bound_answers_by_instant_and_keep_ties(day, monkeypatch, capsys):
    write_plan(day, [item('FREE')])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime.fromisoformat('2026-12-24T14:00:00+06:00'))
    answer(day, 'before')
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime.fromisoformat('2026-12-24T09:00:00Z'))
    assert 'before' in resume(capsys)
    answer(day, 'first choice')
    answer(day, 'second choice')
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime.fromisoformat('2026-12-24T07:00:00-03:00'))
    answer(day, 'last choice')
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime.fromisoformat('2026-12-24T12:00:00Z'))
    out = resume(capsys)
    assert 'before' not in out
    assert out.index('first choice') < out.index('second choice') < out.index('last choice')


def test_idle_after_close_leaves_checkpoint_summary_alone(day, monkeypatch, capsys):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    turns(day, [(30, 'work', HUMAN)], 'one')
    assert cli.main(['close']) == 0
    before = report.since_checkpoint(day, ws.local_day())
    assert before[-1] == 'nothing recorded'
    assert idle(capsys)[0] == 0
    assert report.since_checkpoint(day, ws.local_day()) == before
    assert cli.main(['watch', '--record', 'reviewed']) == 0
    assert report.since_checkpoint(day, ws.local_day())[-1] == 'watch.pass 1'


@pytest.mark.parametrize(('started', 'checked'), [('03:00:00-08:00', '12:00:00Z'), ('06:00:00Z', '12:00:00.900Z')])
def test_running_builder_keeps_item_through_cutoff_second(day, monkeypatch, capsys, started, checked):
    write_plan(day, [item('FREE')])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime.fromisoformat('2026-12-24T' + started))
    ws.record(day, 'seat.started', {'item': 'FREE', 'role': 'builder', 'agent': 'live'})
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime.fromisoformat('2026-12-24T' + checked))
    assert cli.main(['close']) == 0
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'two')
    assert 'continue FREE' not in resume(capsys)
    assert 'claim' not in ws.rows(day, 'plan.pass')[-1]['data']


def test_cp1252_pass_keeps_utf8_note(day):
    ws.write_config(day, ws.DEFAULTS)
    write_plan(day, [item('WORK', title='Café 東京', repo='')])
    env = dict(os.environ, PYTHONPATH=str(Path(cli.__file__).resolve().parents[1]), PYTHONIOENCODING='cp1252', CLAUDE_CODE_SESSION_ID='new')
    result = subprocess.run([sys.executable, '-X', 'warn_default_encoding', '-W', 'error::EncodingWarning', '-m', 'wuwei', 'plan', 'pass'],
                            env=env, capture_output=True, encoding='cp1252', check=False, timeout=30)
    assert result.returncode == 0, result.stderr
    assert r'Café \u6771\u4eac' in result.stdout
    assert 'Café 東京' in note(day).read_text(encoding='utf-8')
    assert ws.rows(day, 'plan.pass')[-1]['data']['claim'] == 'WORK'


def test_pass_prints_whole_note_without_stdout_encoding(day, monkeypatch):
    write_plan(day, [item('WORK', title='Café 東京')])
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    output = []
    monkeypatch.setattr(sys, 'stdout', SimpleNamespace(write=output.append, flush=lambda: None))
    assert cli.main(['plan', 'pass']) == 0
    saved = note(day).read_text(encoding='utf-8')
    assert 'Café 東京' in saved
    assert ''.join(output) == saved + 'plan pass recorded; the day is open\n'
    assert ws.rows(day, 'plan.pass')[-1]['data']['claim'] == 'WORK'


@pytest.mark.parametrize('forms', [('reason', 'reason'), ('reason', 'input'), ('input', 'input')])
@pytest.mark.parametrize('keys', [('A',), ('A', 'B')])
def test_concurrent_passes_claim_distinct_items(day, monkeypatch, forms, keys):
    write_plan(day, [item(key) for key in keys])
    with ws.calling(('claude', 'old')):
        ws.record(day, 'plan.session', {})
        for key in keys:
            ws.record(day, 'item.added', {'id': key})
        ws.record(day, 'day.idle', {})

    rows = board.rows
    ready = threading.Barrier(2)
    finished = threading.Event()
    output = {'first': io.StringIO(), 'second': io.StringIO()}

    def together(*args):
        found = rows(*args)
        ready.wait(timeout=10)
        # In a mixed pair let the file pass commit before the reason pass resumes.
        if forms == ('reason', 'input') and ws.caller()[1] == 'first':
            assert finished.wait(timeout=10)
        return found

    def run(session, form):
        value = session
        if form == 'input':
            value += '.json'
            (day / value).write_text(json.dumps({'reason': session}), encoding='utf-8')
        with ws.calling(('claude', session)):
            result = cli.main(['plan', 'pass', '--' + form, value])
            finished.set()
            return result

    monkeypatch.setattr(board, 'rows', together)
    monkeypatch.setattr(cli, 'print', lambda *a, **kw: print(*a, file=output[ws.caller()[1]], **kw), raising=False)
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(run, output, forms)) == [0, 0]
    passes = ws.rows(day, 'plan.pass')
    assert sorted(r['data']['claim'] for r in passes if 'claim' in r['data']) == list(keys)
    assert {r['session'] for r in passes} == set(output)
    for row in passes:
        claim = row['data'].get('claim')
        heading = output[row['session']].getvalue().splitlines()[0]
        assert heading == (f'Handover: continue {claim}' if claim else 'plan pass recorded; the day is open')


def test_closed_output_preserves_claim(day, monkeypatch, capsys):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'reader')
    write_plan(day, [item('WORK')])
    answer(day, 'unread decision')
    report.close(day)
    args = ['plan', 'pass', '--reason', 'resume']
    read, write = os.pipe()
    os.close(read)
    with io.TextIOWrapper(os.fdopen(write, 'wb', buffering=0), encoding='utf-8', write_through=True) as pipe, monkeypatch.context() as patch:
        patch.setattr(sys, 'stdout', pipe)
        with pytest.raises(OSError):
            cli.main(args)
    assert not hook.closed(day)
    row, = ws.rows(day, 'plan.pass')
    assert row['data']['claim'] == 'WORK'
    assert 'unread decision' in note(day).read_text(encoding='utf-8')
    assert cli.main(args) == 0
    out = capsys.readouterr().out
    assert 'Handover: continue WORK' in out and 'unread decision' not in out
    assert ws.rows(day, 'plan.pass')[1]['data'] == {'note': 'resume', 'lane': 'default'}
