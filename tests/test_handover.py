import test_day_end
from conftest import claude_record, footer, make_pr, planned, write_plan
from test_day_end import HUMAN, idle, turns
from test_hook import start
from wuwei import __main__ as cli
from wuwei import report, ws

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
    saved = note(day).read_text()
    assert saved.startswith('Handover: continue HIGH\n')
    assert all(t in saved for t in ('LOW', 'acme/app#42', 'acme/app#43', 'ASK', '[owner] waiting on owner: choose now', 'first choice'))
    assert 'x' * 200 not in saved and ': no pull request yet' in saved
    assert resume(capsys).startswith(saved)
    answer(day, 'second')
    report.close(day)
    assert 'second' in note(day).read_text() and 'first choice' not in note(day).read_text()


def test_idle_and_interrupted_pass(day, capsys):
    write_plan(day, [item('A'), item('B', 5), item('BLOCK', 10, after=['A']), item('OTHER', 20, lane='red')])
    turns(day, [(30, 'work', HUMAN)])
    assert idle(capsys)[0] == 0
    saved = note(day).read_text()
    assert saved.startswith('Handover: continue B\n') and '[waiting] waiting on A' in saved and 'OTHER' not in saved
    assert resume(capsys).startswith(saved)
    answer(day, 'ship')
    out = resume(capsys)
    assert 'last session did not close' in out and 'ship' in out


def test_start_scope_and_empty(day, monkeypatch, capsys):
    before = start(day)
    assert not note(day).exists() and resume(capsys).startswith('plan pass recorded')
    assert start(day) == before and not note(day).exists()
    write_plan(day, [item('MINE'), item('THEIRS'), item('ELSEWHERE', lane='red')])
    planned(day)
    claude_record(day, 'plan.session', {'session': 'other'})
    claude_record(day, 'item.added', {'session': 'other', 'id': 'THEIRS'})
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')
    assert 'last session did not close' in start(day)
    for text in (note(day).read_text(), resume(capsys)):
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
    target.write_text('planted')
    path.symlink_to(target)
    out = resume(capsys)
    assert 'OLD' in out and 'planted' not in out and target.read_text() == 'planted'


def test_lane_decisions_and_second_close(day, monkeypatch, capsys):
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
    assert text.startswith('Handover: continue GO') and 'last session did not close' in text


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
    saved = note(day).read_text()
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
    from test_hook import opened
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
    import datetime

    from test_hook import opened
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


def test_latest_idle_in_lane_and_own_work_first(day, monkeypatch, capsys):
    write_plan(day, [item('OLDER', 8), item('LAST'), item('RED', lane='red'), item('FREE', 0)])
    planner_work(day, 'old', 'OLDER')
    planner_work(day, 'last', 'LAST', 'day.idle')
    planner_work(day, 'red', 'RED', lane='red')
    monkeypatch.setenv('CODEX_THREAD_ID', 'next')
    out = resume(capsys)
    assert out.startswith('Handover: continue LAST\n') and 'choice-LAST' in out and 'FREE' in out
    assert 'OLDER' not in out and 'RED' not in out
    planner_work(day, 'old', 'OLDER')
    out = resume(capsys)
    assert 'continue LAST' in out and 'choice-LAST' not in out and 'OLDER' not in out


def test_active_or_reopened_planner_never_hands_over(day, monkeypatch, capsys):
    write_plan(day, [item('BUSY'), item('FREE')])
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
    import datetime
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=5))
    write_plan(day, [item('BUSY'), item('READY')])
    planner_work(day, 'busy', 'BUSY', None)
    monkeypatch.setattr(ws, 'now', lambda: now)
    claude_record(day, 'watch.pass', {'session': 'busy'})
    claude_record(day, 'day.closed', {'session': 'other'})
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    assert resume(capsys).startswith('plan pass recorded')


def test_same_id_on_different_hosts_and_no_claim_when_waiting(day, monkeypatch, capsys):
    write_plan(day, [item('WAIT', approved=False)])
    planner_work(day, 'same', 'WAIT')
    monkeypatch.setenv('CODEX_THREAD_ID', 'same')
    assert resume(capsys).startswith('Handover: waiting\n')
    assert 'item' not in ws.ledger(day)[-1]['data']


def test_older_claims_stay_with_their_planner(day, monkeypatch, capsys):
    write_plan(day, [item('FIRST', 9), item('SECOND')])
    planner_work(day, 'one', 'FIRST')
    planner_work(day, 'two', 'SECOND')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'three')
    assert 'continue SECOND' in resume(capsys)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'four')
    assert resume(capsys).startswith('plan pass recorded')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'one')
    assert 'continue FIRST' in resume(capsys)


def test_stale_planner_with_only_unclaimed_work(day, monkeypatch, capsys):
    import datetime
    write_plan(day, [item('FREE')])
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=6))
    claude_record(day, 'plan.session', {'session': 'old'})
    monkeypatch.setattr(ws, 'now', lambda: now)
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    assert resume(capsys).startswith('Handover: continue FREE (last session did not close)')


def test_checkpoint_cannot_take_over_or_include_a_foreign_decision(day, monkeypatch, capsys):
    write_plan(day, [item('WORK')])
    planner_work(day, 'old', 'WORK')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'new')
    report.close(day)
    assert not note(day).exists()
    assert 'choice-WORK' in resume(capsys)
