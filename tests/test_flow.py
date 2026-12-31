"""In-progress work flows as a Kanban board (flow-order): class of service, then closest to done, then age."""

import datetime
import sys

import pytest

from conftest import claude_record, planned, footer, make_pr, write_plan
from wuwei import __main__ as cli, board, evidence, gh, hook, plan, ws


def ago(**delta):
    return (ws.now() - datetime.timedelta(**delta)).isoformat(timespec='seconds')


def items(root, *ids, **extra):
    write_plan(root, [{'id': i, 'title': 'change', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'status': 'open',
                       'approved': True, **extra.get(i.replace('-', '_'), {})} for i in ids])


def pr(number, item, created=None, updated=None, **given):
    found = make_pr(number=number, head=str(number % 10) * 40, body=footer(item), created=created, **given)
    return {**found, 'updatedAt': updated} if updated else found


def order(root):
    return [row['item'] for row in board.compute(root) if row['item'] != 'team']


def stop(root, session='s1'):
    claude_record(root, 'plan.session', {'session': session})  # a planner session (#1276)
    return hook.handle(root, 'Stop', {'session_id': session, 'cwd': str(root)})


def test_the_item_closest_to_done_lists_first_and_age_orders_ties(root, fake):
    items(root, 'I-1', 'I-2', 'I-3')
    fake.prs['41'] = {**pr(41, 'I-1', created=ago(days=5), updated=ago(hours=3), files=('src/app.py',)), 'isDraft': True}
    fake.prs['42'] = pr(42, 'I-2')  # just got its CI result; its gates are next
    fake.prs['43'] = pr(43, 'I-3', created=ago(hours=1))  # the same column, older
    assert order(root) == ['I-3', 'I-2', 'I-1']
    shown = board.text(board.compute(root), root)
    assert 'I-1 change (acme/app#41) [standard, last event 3h ago]' in shown
    assert 'I-3 change (acme/app#43) [standard, last event 1h ago]' in shown
    planned(root)
    reason = stop(root)['reason']
    assert reason.index('I-3') < reason.index('I-2') < reason.index('I-1')


def test_an_expedite_item_lists_above_every_class_and_a_second_is_sent_back(root, fake):
    (root / ws.DIR / 'goals.md').write_text('# Goals\n\n## G-1\nOutcome: x\n\n## G-2\nOutcome: y\nDate: 2026-12-01\n')
    items(root, 'I-1', 'I-2', 'I-3', 'I-4', I_2={'class': 'expedite'}, I_3={'goal': 'G-2'}, I_4={'class': 'intangible'})
    fake.prs['41'] = pr(41, 'I-1', created=ago(days=3))
    fake.prs['44'] = pr(44, 'I-4', created=ago(days=4))
    assert order(root) == ['I-2', 'I-3', 'I-1', 'I-4']
    assert [row.get('class') for row in board.compute(root) if row['item'] != 'team'] == ['expedite', 'fixed-date', 'standard', 'intangible']
    with pytest.raises(ValueError, match='I-2 is already expedite'):
        plan.add(root, 'I-5', 'urgent too', 'G-1', 'acme/app', 'light', {'value': 1, 'time': 1, 'risk': 1, 'size': 1},
                 cls='expedite')
    with pytest.raises(ValueError, match='class of service'):
        plan.add(root, 'I-5', 'x', 'G-1', 'acme/app', 'light', {'value': 1, 'time': 1, 'risk': 1, 'size': 1}, cls='urgent')
    assert plan.add(root, 'I-2', 'still urgent', 'G-1', 'acme/app', 'light', {'value': 1, 'time': 1, 'risk': 1, 'size': 1},
                    cls='expedite')['class'] == 'expedite'  # the expedite item itself may be re-added


def test_an_item_that_waits_shows_waiting_and_adds_its_cost_of_delay_to_what_it_waits_on(root, fake):
    plan.add(root, 'I-1', 'base', 'G-1', 'acme/app', 'light', {'value': 8, 'time': 5, 'risk': 3, 'size': 2})
    plan.add(root, 'I-2', 'on top', 'G-1', 'acme/app', 'light', {'value': 5, 'time': 3, 'risk': 2, 'size': 1}, after=['i-1'])
    plan.approve(root, 'yes')
    assert plan.find(root, 'I-1')['score'] == 13.0  # (16 + 10) / 2
    rows = {row['item']: row for row in board.compute(root)}
    assert rows['I-2']['gaps'][0] == {**rows['I-2']['gaps'][0], 'text': 'waiting on I-1', 'actionable': False}
    assert rows['I-1']['score'] == 13.0 and rows['I-2']['score'] == 10.0
    planned(root)
    reason = stop(root)['reason']
    assert 'I-1: no pull request yet' in reason and 'I-2' not in reason
    plan.mark(root, 'I-1', 'done', 'merged')
    ws.cache_put(root, 'board', None)
    assert not any(g['text'].startswith('waiting on') for row in board.compute(root) for g in row['gaps'])
    with pytest.raises(ValueError, match='I-9 is not in the plan'):
        plan.add(root, 'I-3', 'x', 'G-1', 'acme/app', 'light', {'value': 1, 'time': 1, 'risk': 1, 'size': 1}, after=['I-9'])


def test_time_criticality_rises_one_fibonacci_step_per_day_in_progress(root, fake):
    plan.add(root, 'I-1', 'slow', 'G-1', 'acme/app', 'light', {'value': 8, 'time': 5, 'risk': 3, 'size': 2})
    plan.approve(root, 'yes')
    item = plan.find(root, 'I-1')
    assert [plan.cost(item, [item], {'I-1': d}) for d in (0, 1, 2, 9)] == [8.0, 9.5, 12.0, 15.5]  # 5, 8, 13, then 20 at most
    fake.prs['42'] = pr(42, 'I-1', created=ago(days=2, hours=1))
    assert next(row for row in board.compute(root) if row['item'] == 'I-1')['score'] == 12.0


def test_in_progress_work_idle_four_hours_with_no_live_seat_shows_stale_at_the_top_of_its_class(root, fake):
    items(root, 'I-1', 'I-2')
    fake.prs['41'] = pr(41, 'I-1', created=(idle := ago(hours=5)), files=('src/app.py',))  # a fix round, idle 5 hours
    fake.prs['42'] = pr(42, 'I-2', created=ago(minutes=5))  # its gates are next
    rows = {row['item']: row for row in board.compute(root)}  # a slow runner may cross a minute: the expected time is the PR's own
    assert rows['I-1']['gaps'][0]['text'] == f'stale: no event since {idle[:16]}, no live seat'
    assert order(root) == ['I-1', 'I-2']
    assert 'last event 5h ago' in board.text(board.compute(root), root)
    ws.cache_put(root, 'board', None)
    with pytest.MonkeyPatch.context() as patch:  # a seat started on I-1 more than 4 hours ago, still running
        patch.setattr(board, 'running', lambda root, hours=6, hosted=False, book=None: [{'role': 'builder', 'agent': 'b1', 'session': 's2', 'item': 'i-1'}])
        assert not any(g['text'].startswith('stale') for row in board.compute(root) for g in row['gaps'])
        assert order(root) == ['I-2', 'I-1']
    ws.record(root, 'seat.started', {'role': 'builder', 'agent': 'b1', 'session': 's9', 'item': 'i-1'})  # an event
    ws.cache_put(root, 'board', None)
    assert order(root) == ['I-2', 'I-1'] and 'last event 0h ago' in board.text(board.compute(root), root)


def test_a_host_session_builder_keeps_its_idle_item_from_stale(root, fake):
    """builder-host: a session builder writes no seat.started row; its recorded session is the live seat flow reads."""
    items(root, 'I-1', I_1={'host': 'session', 'session': 'session_01ABC'})
    fake.prs['41'] = pr(41, 'I-1', created=ago(hours=5), files=('src/app.py',))
    assert not any(g['text'].startswith('stale') for row in board.compute(root) for g in row['gaps'])
    items(root, 'I-1', I_1={'host': 'agent', 'session': 'session_01ABC'})  # an agent item's session field is no seat
    ws.cache_put(root, 'board', None)
    assert [g['text'] for row in board.compute(root) if row['item'] == 'I-1' for g in row['gaps']][0] == f'stale: no event since {ago(hours=5)[:16]}, no live seat'


def test_a_session_builder_with_no_pr_after_four_hours_shows_stale_so_a_dead_session_surfaces(root, fake):
    """builder-host arch FIX: a recorded session never holds its item unseen; idle STALE_HOURS with no PR, the row says so."""
    items(root, 'I-1', 'I-2', 'I-3', I_1={'host': 'session', 'session': 's-old', 'added': ago(hours=5)[:10]}, I_2={'host': 'session', 'session': 's-new'},
          I_3={'host': 'session', 'added': ago(hours=5)[:10]})  # I-3: queued, its session builder not started yet
    first = lambda: {row['item']: row['gaps'][0]['text'] for row in board.compute(root) if row['item'] != 'team'}  # noqa: E731
    with pytest.MonkeyPatch.context() as patch:  # the record was made five hours ago, and nothing since
        patch.setattr(ws, 'now', lambda: datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=5))
        ws.record(root, 'item.open', {'id': 'I-1', 'reason': 'builder session s-old'})
        ws.record(root, 'item.open', {'id': 'I-3', 'reason': 'approved'})
    ws.record(root, 'item.open', {'id': 'I-2', 'reason': 'builder session s-new'})
    rows = first()
    assert rows['I-1'].startswith('stale: no event since') and rows['I-1'].endswith(', no PR from builder session s-old')
    assert rows['I-2'] == rows['I-3'] == 'no pull request yet' and order(root)[0] == 'I-1'
    items(root, 'I-1', I_1={'host': 'agent', 'session': 's-old'})  # an agent item with no PR is a start, never stale
    ws.cache_put(root, 'board', None)
    assert first()['I-1'] == 'no pull request yet'


def test_an_item_never_waits_on_itself(root):
    plan.add(root, 'I-1', 'base', 'G-1', 'acme/app', 'light', {'value': 1, 'time': 1, 'risk': 1, 'size': 1})
    with pytest.raises(ValueError, match='i-1 is not in the plan, or is this item or waits on it'):
        plan.add(root, 'I-1', 'base', 'G-1', 'acme/app', 'light', {'value': 1, 'time': 1, 'risk': 1, 'size': 1}, after=['i-1'])
    assert plan.find(root, 'I-1').get('after') == []


def test_the_cli_and_the_lead_file_name_a_class_and_what_an_item_waits_on(root, monkeypatch, capsys, tmp_path):
    import json
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    wsjf = ['--goal', 'G-1', '--repo', 'acme/app', '--value', '5', '--time', '3', '--risk', '2', '--size', '1']
    assert cli.main(['plan', 'add', 'I-1', 'base', *wsjf, '--class', 'expedite']) == 0
    assert cli.main(['plan', 'add', 'I-2', 'on top', *wsjf, '--after', 'I-1', '--class', 'intangible']) == 0
    assert (plan.find(root, 'I-1')['class'], plan.find(root, 'I-2')['after']) == ('expedite', ['I-1'])
    assert cli.main(['plan', 'add', 'I-3', 'urgent', *wsjf, '--class', 'expedite']) == 2
    assert 'I-1 is already expedite' in capsys.readouterr().err
    lead = tmp_path / 'lead.json'
    lead.write_text(json.dumps([{'id': 'I-4', 'title': 't', 'goal': 'G-1', 'repo': 'acme/app', 'class': 'fixed-date',
                                 'after': 'I-2', 'scores': {'value': 1, 'time': 1, 'risk': 1, 'size': 1}}]))
    [item] = plan.add_from(root, lead)
    assert (item['class'], item['after'], plan.find(root, 'I-2')['score']) == ('fixed-date', ['I-2'], 13.0)


def test_a_hand_edited_class_date_or_score_never_breaks_the_board(root, fake):
    items(root, 'I-1', 'I-2', I_1={'class': 'urgent', 'added': 'yesterday', 'scores': {'value': 4}, 'score': 3},
          I_2={'after': ['I-1'], 'added': ''})
    rows = {row['item']: row for row in board.compute(root)}
    assert (rows['I-1']['class'], rows['I-1']['last'], rows['I-1']['score']) == ('standard', None, 3)
    assert rows['I-2']['gaps'][0]['text'] == 'waiting on I-1' and 'I-1 change [standard]' in board.text(list(rows.values()))


ONE = {'value': 1, 'time': 1, 'risk': 1, 'size': 1}


def test_a_wait_that_would_close_a_cycle_is_refused(root):
    for item, after in (('A', ()), ('B', ['A']), ('C', ['b'])):
        plan.add(root, item, item, 'G-1', 'acme/app', 'light', ONE, after=after)
    for item, after in (('A', 'B'), ('A', 'c'), ('B', 'C')):
        with pytest.raises(ValueError, match=f'{after} is not in the plan, or is this item or waits on it'):
            plan.add(root, item, item, 'G-1', 'acme/app', 'light', ONE, after=[after])
    assert [plan.find(root, i).get('after') for i in 'ABC'] == [[], ['A'], ['B']]
    assert plan.add(root, 'C', 'C', 'G-1', 'acme/app', 'light', ONE, after=['A'])['after'] == ['A']  # no cycle: A waits on nothing


def test_a_wait_on_a_merged_cycle_with_forks_is_checked_in_linear_time(root):
    """A sync merge or a hand edit can bring in X after Y and Z, each after X; a walk without a seen set forks 2^99 times."""
    for item in 'XYZ':
        plan.add(root, item, item, 'G-1', 'acme/app', 'light', ONE)
    rows = plan.items(root)
    for row in rows:
        row['after'] = {'X': ['Y', 'Z'], 'Y': ['X'], 'Z': ['X']}[row['id']]
    plan.save(root, rows)
    walks = []

    def count(frame, event, arg):  # each call of the cycle walk is counted; a walk with no seen set would make 2^99 and never end
        if event == 'call' and frame.f_code.co_name == 'reaches':
            walks.append(1)
            if len(walks) > 1000:
                raise AssertionError('the cycle walk visits an item more than once')
    sys.setprofile(count)
    try:
        assert plan.add(root, 'W', 'W', 'G-1', 'acme/app', 'light', ONE, after=['X'])['after'] == ['X']
        with pytest.raises(ValueError, match='is not in the plan, or is this item or waits on it'):
            plan.add(root, 'X', 'X', 'G-1', 'acme/app', 'light', ONE, after=['Y', 'Z'])
    finally:
        sys.setprofile(None)
    assert len(walks) < 20, len(walks)


@pytest.mark.parametrize('closed', ['done', 'dropped', 'parked'])
def test_a_closed_waiter_stops_adding_its_cost_of_delay(root, closed):
    plan.add(root, 'I-1', 'base', 'G-1', 'acme/app', 'light', {'value': 8, 'time': 5, 'risk': 3, 'size': 2})
    plan.add(root, 'I-2', 'on top', 'G-1', 'acme/app', 'light', {'value': 5, 'time': 3, 'risk': 2, 'size': 1}, after=['I-1'])
    assert plan.find(root, 'I-1')['score'] == 13.0
    plan.mark(root, 'I-2', closed, 'closed')
    assert plan.find(root, 'I-1')['score'] == 8.0


def test_a_done_expedite_item_frees_the_class_and_a_restore_is_held_to_one(root):
    plan.add(root, 'E-1', 'urgent', 'G-1', 'acme/app', 'light', ONE, cls='expedite')
    plan.mark(root, 'E-1', 'done', 'merged')
    assert plan.add(root, 'E-2', 'next urgent', 'G-1', 'acme/app', 'light', ONE, cls='expedite')['class'] == 'expedite'
    with pytest.raises(ValueError, match='E-2 is already expedite'):
        plan.mark(root, 'E-1', 'open', 'restored')
    with pytest.raises(ValueError, match='E-2 is already expedite'):
        plan.add(root, 'E-1', 'urgent again', 'G-1', 'acme/app', 'light', ONE)  # a re-add reopens it as expedite
    assert plan.find(root, 'E-1')['status'] == 'done'
    plan.mark(root, 'E-2', 'parked', 'later')
    assert plan.mark(root, 'E-1', 'open', 'restored')['status'] == 'open'
    assert plan.add(root, 'E-2', 'edited', 'G-1', 'acme/app', 'light', ONE)['status'] == 'parked'
    with pytest.raises(ValueError, match='E-1 is already expedite'):
        plan.mark(root, 'E-2', 'open', 'restored')
    plan.mark(root, 'E-1', 'open', 'run evidence')  # an open item marked open again is no second start


def test_a_rescore_never_stamps_an_item_so_another_clones_edit_wins_the_merge(root, tmp_path):
    import shutil
    plan.add(root, 'A', 'a', 'G-1', 'acme/app', 'light', ONE, promise='old promise')
    plan.add(root, 'B', 'b', 'G-1', 'acme/app', 'light', ONE, after=['A'])
    shutil.copytree(root, other := tmp_path / 'clone-y')
    plan.add(other, 'A', 'a', 'G-1', 'acme/app', 'light', ONE, promise='new promise from Y')  # the owner edits A on Y
    before = plan.find(root, 'A')['changed']
    plan.mark(root, 'B', 'done', 'merged')  # later on X: A's score drops, nothing a person edits
    assert (plan.find(root, 'A')['changed'], plan.find(root, 'A')['score']) == (before, 3.0)
    assert plan.merge(other, (root / ws.DIR / 'plan.json').read_bytes())
    assert (plan.find(other, 'A')['promise'], plan.find(other, 'A')['score'], plan.find(other, 'B')['status']) == (
        'new promise from Y', 3.0, 'done')


def test_the_stage_is_read_from_the_rows_own_gaps_before_waiting_or_stale_text(root, fake):
    items(root, 'I-1', 'I-2', 'I-3', I_2={'after': ['I-1']})
    fake.prs['42'] = pr(42, 'I-2', checks='FAILURE')  # waits on I-1, and its CI is red: a fix round, not ready to merge
    fake.prs['43'] = pr(43, 'I-3')  # its gates are next
    assert order(root) == ['I-3', 'I-2', 'I-1']
    items(root, 'I-4', 'I-5')
    fake.prs.clear()
    fake.prs['44'] = pr(44, 'I-4', created=ago(hours=5))  # stale at gates
    fake.prs['45'] = pr(45, 'I-5', created=ago(hours=6), files=('src/app.py',))  # stale in a fix round, older
    ws.cache_put(root, 'board', None)
    assert order(root) == ['I-4', 'I-5']


def test_time_in_progress_counts_from_the_items_first_pr(root, fake):
    items(root, 'I-1', I_1={'scores': {'value': 8, 'time': 5, 'risk': 3, 'size': 2}, 'framework': 'wsjf'})
    fake.prs['41'] = pr(41, 'I-1', created=ago(days=2, hours=1))
    fake.prs['42'] = pr(42, 'I-1')
    assert {row['score'] for row in board.compute(root) if row['item'] == 'I-1'} == {12.0}


def test_private_status_and_full_status(root, fake, monkeypatch, capsys):
    from wuwei.__main__ import main
    monkeypatch.chdir(root)
    items(root, 'ONE', 'TWO', 'THREE', THREE=dict(lane='away'))
    for session in ('a', 'b'):
        claude_record(root, 'plan.session', dict(session=session))
    for i in ('ONE', 'TWO', 'THREE'):
        claude_record(root, 'item.added', dict(id=i, session='a' if i != 'TWO' else 'b'))
    with ws.calling(('claude', 'a')):
        assert main(['status']) == 0
        text = capsys.readouterr().out
        assert 'ONE' in text and '--all' in text and 'TWO' not in text and 'THREE' not in text
        assert main(['status', '--all']) == 0
        text = capsys.readouterr().out
        assert all(i in text for i in ('ONE', 'TWO', 'THREE'))


@pytest.mark.parametrize('limit', [0, 1])
def test_private_queue_is_silent(root, fake, limit):
    items(root, 'BUSY', 'QUEUED')
    (root / ws.DIR / 'standards.md').write_text(f'WIP limit: {limit}')
    fake.prs['42'] = pr(42, 'BUSY')
    claude_record(root, 'item.added', dict(id='BUSY', session='other'))
    claude_record(root, 'item.added', dict(id='QUEUED', session='s1'))
    assert stop(root) is None
    with ws.calling(('claude', 's1')):
        text = board.text(board.personal(root, board.rows(root), status=True))
        assert 'WIP limit' in text and '1 items in progress' not in text
        assert ('over the WIP limit' in text) == (limit == 0)


def test_private_dependency_and_queue_counts(root, fake):
    items(root, 'HIDDEN', 'WAIT', 'NEXT', WAIT=dict(after=['HIDDEN']))
    fake.prs['42'] = pr(42, 'HIDDEN')
    (root / ws.DIR / 'standards.md').write_text('WIP limit: 1')
    planned(root)
    claude_record(root, 'plan.session', dict(session='peer'))
    claude_record(root, 'item.updated', dict(session='peer', id='HIDDEN'))
    claude_record(root, 'plan.session', dict(session='s1'))
    text = hook.handle(root, 'SessionStart', dict(session_id='s1'))['hookSpecificOutput']['additionalContext']
    assert 'WAIT' in text and 'NEXT' in text
    assert 'HIDDEN' not in text and '1 items in progress' not in text


@pytest.mark.parametrize('source', ['seat', 'job'])
def test_warm_stop_rechecks_capacity(root, fake, source):
    items(root, 'NEXT', 'BUSY', NEXT=dict(score=9), BUSY=dict(score=1, promise='ready', acceptance=['works']))
    (root / ws.DIR / 'standards.md').write_text('WIP limit: 1')
    planned(root)
    claude_record(root, 'plan.session', dict(session='peer'))
    assert 'no pull request yet' in str(board.rows(root))
    with ws.calling(('claude', 'peer')):
        if source == 'seat':
            ws.record(root, 'seat.started', dict(role='builder', item='BUSY', agent='child'))
        else:
            (root / 'job.json').write_text('{"status":"running"}')
            plan.mark(root, 'BUSY', 'open', job='job.json')
    assert stop(root) is None


def test_status_json_stays_whole(root, fake, monkeypatch, capsys):
    import json
    from wuwei.__main__ import main
    monkeypatch.chdir(root)
    items(root, 'ONE', 'TWO', 'THREE', THREE=dict(lane='away'))
    planned(root)
    claude_record(root, 'plan.session', dict(session='s1'))
    with ws.calling(('claude', 's1')):
        assert main(['status', '--json']) == 0
        assert json.loads(capsys.readouterr().out) == board.compute(root)


def test_warm_stop_releases_a_freed_slot(root, fake):
    items(root, 'NEXT', 'BUSY', NEXT=dict(score=9), BUSY=dict(score=1))
    (root / ws.DIR / 'standards.md').write_text('WIP limit: 1')
    planned(root)
    claude_record(root, 'seat.started', dict(session='peer', item='BUSY', agent='agent', role='builder'))
    assert 'queued:' in str(board.rows(root))
    claude_record(root, 'seat.stopped', dict(session='peer', agent='agent'))
    assert 'NEXT' in stop(root)['reason']


@pytest.mark.parametrize('change', ['seat', 'job', 'gh -R acme/app pr create', 'gh pr create -R acme/app', 'gh pr create -R Acme/App',
                                    'watch', 'own job', 'park'])
def test_warm_stop_matches_fresh_board(root, fake, change, monkeypatch, capsys):
    from test_hook import plan_pass
    from wuwei import __main__ as cli, evidence
    monkeypatch.chdir(root)
    ready = dict(promise='ready', acceptance=['works'])
    items(root, 'NEXT', 'BUSY', NEXT=dict(score=9, **ready), BUSY=dict(score=1, **ready))
    (root / ws.DIR / 'standards.md').write_text('WIP limit: 1')
    planned(root)
    plan_pass(root)
    plan_pass(root, 'peer')
    claude_record(root, 'item.updated', dict(session='peer', id='BUSY'))
    assert 'no pull request yet' in str(board.rows(root))
    with ws.calling(('claude', 's1' if change in ('own job', 'park') else 'peer')):
        if change == 'seat':
            event = dict(session_id='peer', tool_name='Agent', tool_input=dict(subagent_type='builder', prompt='Item: BUSY'))
            hook.handle(root, 'PostToolUse', dict(event, tool_response=dict(agentId='one')))
        elif change.endswith('job'):
            job = root / 'job.json'
            job.write_text('{"status":"running"}')
            assert cli.main(['plan', 'run', 'NEXT' if change == 'own job' else 'BUSY', '--job', str(job)]) == 0
        elif change == 'park':
            assert cli.main(['plan', 'park', 'NEXT', '--reason', 'later']) == 0
        else:
            if change == 'watch':
                assert cli.main(['watch', '--record', 'baseline']) == 0
            fake.prs['71'] = pr(71, 'BUSY')
            if change == 'watch':
                assert cli.main(['watch', '--due']) == 0 and '#71' in capsys.readouterr().out
            else:
                plan_pass(root, 'peer', change, f'https://github.com/{"Acme/App" if "Acme" in change else "acme/app"}/pull/71')
                assert ws.rows(root, 'pr.raised')
    actual = stop(root)
    warm = board.rows(root)
    ws.cache_put(root, evidence.pr_key('acme/app'), None)
    fresh = board.compute(root)
    monkeypatch.setattr(board, 'rows', lambda *args, **kwargs: fresh)
    with ws.calling(('claude', 's1')):
        ws.cache_put(root, 'stop-' + ws.session_key(), None)
    assert actual == stop(root)
    assert warm == fresh


def test_board_signature_precedes_compute(root, fake, monkeypatch):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    compute = board.compute
    calls = []

    def during(root):
        rows = compute(root)
        calls.append(True)
        if len(calls) == 1:
            assert cli.main(['owe', 'thread', 'question', '--who', 'reader']) == 0
        return rows

    monkeypatch.setattr(board, 'compute', during)
    assert not board.rows(root)
    assert 'reply owed' in stop(root)['reason']
    assert stop(root) is None
    assert len(calls) == 2


@pytest.fixture
def declined(root, fake, monkeypatch):
    items(root, 'I-1', 'I-2', I_1={'added': '2025-01-01', 'class': 'expedite'})
    closed = [dict(fake.rest(pr(41, 'I-1', state='CLOSED')), closed_at=ago(seconds=10))]
    issues = []

    def read(args, **kwargs):
        if 'state=closed' in args[1]:
            return [*closed, *fake(args, **kwargs)]
        if '/issues/' in args[1]:
            issues.append(args[1])
            return {'closed_by': {'login': 'reviewer[bot]' if args[1].endswith('/42') else 'reviewer'}}
        return fake(args, **kwargs)

    monkeypatch.setattr(gh, 'run', read)
    return closed, issues


def starts(root):
    return {r['item']: r['gaps'] for r in board.compute(root, refs_only=True)}


def test_declined_waits_without_writing_or_taking_a_slot(root, declined, monkeypatch):
    (root / ws.DIR / 'standards.md').write_text('WIP limit: 1')
    monkeypatch.setattr(evidence, 'uncounted', lambda *_: [evidence.gap('uncounted')])
    path = root / ws.DIR / 'plan.json'
    before = path.read_bytes(), list(ws.ledger(root))
    for _ in range(2):
        rows = starts(root)
        gap = rows['I-1'][0]
        assert gap['owner'] and all(s in gap['text'] for s in ('declined', 'acme/app#41', 'reviewer', 'wuwei plan restore I-1'))
        assert not any(g['actionable'] for g in rows['I-1'])
        assert rows['I-2'][0]['text'] == 'no pull request yet'
    assert declined[1] == ['repos/acme/app/issues/41']
    assert before == (path.read_bytes(), list(ws.ledger(root)))


def test_declined_restore_while_open(root, declined, monkeypatch):
    monkeypatch.chdir(root)
    assert 'declined' in starts(root)['I-1'][0]['text']
    assert cli.main(['plan', 'restore', 'I-1']) == 0
    assert starts(root)['I-1'][0]['text'] == 'no pull request yet'
    declined[0][0]['closed_at'] = ws.rows(root, 'item.open')[-1]['ts']
    assert starts(root)['I-1'][0]['text'] == 'no pull request yet'
    declined[0].append(dict(declined[0][0], number=None))  # the restore still clears this unreadable PR
    declined[0][0]['closed_at'] = ago(seconds=-10)
    assert 'declined' in starts(root)['I-1'][0]['text']
    assert len(declined[1]) == 2


@pytest.mark.parametrize('case', ['self', 'open', 'merged', 'footer', 'old', 'old merge', 'approval', 'run', 'unlinked', 'tie', 'reversed tie'])
def test_declined_precedence(root, fake, declined, case, monkeypatch):
    closed, issues = declined
    if case.endswith('tie'):
        monkeypatch.setattr(gh, 'login', lambda: 'REVIEWER[bot]')
        closed.append(dict(closed[0], number=42))
        if case.startswith('reversed'):
            closed.reverse()
    elif case == 'old merge':
        closed[0]['merged_at'] = '2024-12-31T23:59:59Z'
    elif case == 'approval':
        items(root, 'I-1', I_1={'approved': False})
    elif case == 'run':
        items(root, 'I-1', I_1={'kind': 'run'})
    elif case == 'unlinked':
        closed.extend([None, {'merged_at': None}])
        closed[0].update(body=[], head=None)
    elif case == 'self':
        monkeypatch.setattr(gh, 'login', lambda: 'REVIEWER[bot]')
        closed.append(dict(closed[0], number=42, closed_at=ago(seconds=2)))
    elif case == 'footer':
        closed[0]['body'] = footer('I-3')
    elif case == 'old':
        closed[0]['closed_at'] = '2024-12-31T23:59:59Z'
    else:
        fake.prs['42'] = pr(42, 'I-1', state=case.upper())
        if case == 'merged':
            fake.prs['42']['mergedAt'] = '2025-01-01T00:00:00Z'
    rows = starts(root)
    if case == 'merged':
        assert 'I-1' not in rows
    elif case in ('approval', 'run'):
        assert ('awaiting plan approval' if case == 'approval' else 'run:') in rows['I-1'][0]['text']
    elif case == 'open':
        assert rows['I-1'] == []
    else:
        assert rows['I-1'][0]['text'] == 'no pull request yet'
    assert issues == (['repos/acme/app/issues/42'] if case == 'self' or case.endswith('tie') else [])


@pytest.mark.parametrize('login,expected', [('reviewer', 'no pull request yet'), ('builder', 'declined by reviewer')])
def test_declined_null_body_uses_branch(root, declined, monkeypatch, login, expected):
    closed, issues = declined
    closed[0].update(body=None, head={'ref': 'I-1-fix'})
    monkeypatch.setattr(gh, 'login', lambda: login)
    assert expected in starts(root)['I-1'][0]['text']
    assert issues == ['repos/acme/app/issues/41']


@pytest.mark.parametrize('field,value', [
    (field, value) for field, values in {
        'acting': [None, ' ', 7],
        'closer': [None, ' ', 7, 'offline', 'missing'],
        'number': [None, 'missing', True, '41', 'tie', 'merged'],
        'body': [[], 7, 'recorded'],
        'head': ['missing', 7, {'ref': 7}, {'ref': ' '}],
        'close time': ['bad', None, 'missing', 20241231, '2024-12-31T12:00:00'],
        'merge time': ['missing', 'bad', 20241231, '2024-12-31T12:00:00'],
    }.items() for value in values])
def test_declined_unreadable(root, declined, monkeypatch, field, value):
    closed, issues = declined
    row = closed[0]
    read = gh.run

    def broken(args):
        if '/issues/' in args[1]:
            if value == 'offline':
                raise gh.GhError('offline')
            return {} if value == 'missing' else {'closed_by': {'login': value}}
        return read(args)

    if field == 'acting':
        monkeypatch.setattr(gh, 'login', lambda: value)
    elif field == 'closer':
        monkeypatch.setattr(gh, 'run', broken)
    elif value == 'tie':
        monkeypatch.setattr(gh, 'login', lambda: 'reviewer')
        closed.append(row.copy())
        del closed[-1]['number']
    elif value == 'merged':
        row['merged_at'] = row['closed_at']
        del row['number']
    elif value == 'recorded':
        items(root, 'I-1', 'I-2', I_1={'prs': ['acme/app#41']})
        row.update(body=7, head={'ref': 'other'})
    else:
        key = {'merge time': 'merged_at', 'close time': 'closed_at'}.get(field, field)
        if value == 'missing':
            del row[key]
        else:
            row[key] = value
    if field == 'close time':
        closed.append(dict(row, number=42, closed_at=ago(seconds=1)))
    rows = starts(root)
    gap = rows['I-1'][0]
    assert gap['owner'] and not gap['actionable']
    assert field in gap['text'] and 'unreadable' in gap['text']
    if field != 'number':
        assert '#41' in gap['text']
    if field == 'close time':
        assert 'GitHub' in gap['text'] and 'restore' not in gap['text']
    else:
        assert 'wuwei plan restore I-1' in gap['text']
    assert rows['I-2'][0]['actionable'] and not issues


def test_declined_default_merged_summary(fake):
    fake.prs['41'] = pr(41, 'I-1', state='CLOSED')
    fake.prs['42'] = dict(pr(42, 'I-2', state='MERGED'), mergedAt=ago(seconds=1))
    merged, = gh.merged_prs('acme/app', '2025-01-01')
    assert merged['number'] == 42
    assert set(merged) == {'number', 'title', 'body', 'state', 'isDraft', 'headRepository', 'headRefName',
                           'headRefOid', 'baseRefName', 'baseRefOid', 'author', 'url', 'mergedAt', 'createdAt', 'updatedAt'}
