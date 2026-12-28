import json
import re

import pytest

from conftest import answered
from wuwei import plan, ws


def scores(value=8, time=5, risk=3, size=2):
    return {'value': value, 'time': time, 'risk': risk, 'size': size}


def test_wsjf_ranks_the_queue(root):
    plan.add(root, 'I-1', 'small win', 'G-1', 'acme/app', 'light', scores(size=1))
    plan.add(root, 'I-2', 'big job', 'G-1', 'acme/app', 'standard', scores(size=13))
    assert [item['id'] for item in plan.items(root)] == ['I-1', 'I-2']
    assert plan.items(root)[0]['score'] == 16.0


def test_rice_when_configured(root):
    ws.set_config(root, 'prioritisation', 'rice')
    item = plan.add(root, 'I-1', 't', 'G-1', 'acme/app', 'light',
                    {'reach': 100, 'impact': 2, 'confidence': 0.8, 'effort': 4})
    assert item['score'] == 40.0


@pytest.mark.parametrize('bad', [scores(value=4), scores(size=0), {'value': 1}])
def test_scores_outside_the_scale_are_refused(root, bad):
    with pytest.raises(ValueError):
        plan.add(root, 'I-1', 't', 'G-1', 'acme/app', 'light', bad)


def test_parked_items_sink_and_are_recorded(root):
    plan.add(root, 'I-1', 'a', 'G-1', 'acme/app', 'light', scores(size=1))
    plan.add(root, 'I-2', 'b', 'G-1', 'acme/app', 'light', scores(size=2))
    plan.mark(root, 'I-1', 'parked', 'two fix rounds without a pass')
    assert [item['id'] for item in plan.items(root)] == ['I-2', 'I-1']
    assert ws.rows(root, 'item.parked')[0]['data']['reason'] == 'two fix rounds without a pass'


def test_adding_an_id_again_rescores_it_and_reopens_a_dropped_item(root):
    plan.add(root, 'I-1', 'a', 'G-1', 'acme/app', 'light', scores())
    plan.mark(root, 'I-1', 'dropped', 'wrong scores')
    item = plan.add(root, 'i-1', 'a better title', 'G-1', 'acme/app', 'standard', scores(value=13))
    assert (item['id'], item['title'], item['tier'], item['status'], item['score']) == ('I-1', 'a better title', 'standard', 'open', 10.5)
    assert len(plan.items(root)) == 1 and ws.rows(root, 'item.updated')


def test_restore_reopens_a_parked_or_dropped_item(root, monkeypatch, capsys):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    plan.add(root, 'I-1', 'a', 'G-1', 'acme/app', 'light', scores())
    plan.mark(root, 'I-1', 'parked', 'later')
    assert cli.main(['plan', 'restore', 'i-1']) == 0
    assert capsys.readouterr().out == 'I-1 open again\n'
    assert (plan.find(root, 'I-1')['status'], plan.find(root, 'I-1')['reason']) == ('open', 'restored')
    assert ws.rows(root, 'item.open')[-1]['data'] == {'id': 'I-1', 'reason': 'restored'}
    assert cli.main(['plan', 'restore', 'I-9']) == 2
    assert capsys.readouterr().err == 'wuwei: I-9 is not in the plan\n'


def test_candidates_are_added_from_the_lead_file_with_its_own_field_names(root, tmp_path):
    import json
    lead = tmp_path / 'lead.json'
    lead.write_text(json.dumps({'candidates': [
        {'id': 'TIN-1', 'title': 'routing', 'goal': 'G-1', 'repository': 'acme/app', 'tier': 'standard',
         'scores': {'business_value': 8, 'time_criticality': 5, 'risk_reduction': 3, 'job_size': 2},
         'why': 'every call routes wrong', 'promise': 'calls route to their client',
         'acceptance': ['given a Gong call, when it arrives, then it lands with its client']}]}))
    [item] = plan.add_from(root, lead)
    assert (item['repo'], item['score'], item['promise']) == ('acme/app', 8.0, 'calls route to their client')
    assert item['acceptance'] == ['given a Gong call, when it arrives, then it lands with its client']
    assert item['host'] == 'agent'
    lead.write_text(json.dumps([{'id': 'TIN-2', 'title': 'long', 'scores': scores(), 'host': 'session'}]))
    assert plan.add_from(root, lead)[0]['host'] == 'session'


def test_a_seat_reads_its_item_promise_from_the_plan(root, monkeypatch, capsys):
    import json
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    assert cli.main(['plan', 'add', 'I-7', 'mid-day item', '--goal', 'G-1', '--repo', 'acme/app', '--value', '5',
                     '--time', '3', '--risk', '2', '--size', '2', '--promise', 'one route per client',
                     '--accept', 'given A, when B, then C']) == 0
    capsys.readouterr()
    assert cli.main(['plan', 'show', 'I-7']) == 0
    item = json.loads(capsys.readouterr().out)
    assert (item['promise'], item['acceptance']) == ('one route per client', ['given A, when B, then C'])


def test_auto_approve_approves_each_added_item_with_a_goal_but_not_one_without(root, fake, tmp_path, monkeypatch, capsys):
    """#1291: with allow = ["auto-approve"], plan add and --from approve a new item with a goal in its own auto row."""
    from wuwei import __main__ as cli, board
    monkeypatch.chdir(root)
    (root / ws.DIR / 'goals.md').write_text('## G-1\nOutcome: a\n\n## G-2\nOutcome: b\n')
    ws.record(root, 'ruling', {'kind': 'goal.met', 'goal': 'G-2', 'outcome': 'b', 'approved': True})  # G-2 is met: no new items
    add = ['--repo', 'acme/app', '--value', '5', '--time', '3', '--risk', '2', '--size', '2']
    assert cli.main(['plan', 'add', 'I-1', 'before', '--goal', 'G-1', *add]) == 0 and not plan.find(root, 'I-1')['approved']
    assert board.rows(root)[0]['gaps'][0]['text'] == 'awaiting plan approval'  # the cached board, dropped by the approval
    ws.set_config(root, 'allow', 'auto-approve')
    assert cli.main(['plan', 'add', 'I-2', 'mid-day', '--goal', 'G-1', *add]) == 0
    assert {r['item']: r['gaps'][0]['text'] for r in board.rows(root)}['I-1'] == 'no pull request yet'
    lead = tmp_path / 'lead.json'
    lead.write_text(json.dumps([{'id': 'I-3', 'title': 'lead', 'goal': 'G-1', 'repo': 'acme/app', 'scores': scores()},
                                {'id': 'I-4', 'title': 'no goal', 'repo': 'acme/app', 'scores': scores()}]))
    assert cli.main(['plan', 'add', '--from', str(lead)]) == 0
    waits = ['unplanned', 'none', 'n/a', '-', ' ', 'G-99', 'G-2']  # labels the planner types that are no open goal of goals.md
    for n, goal in enumerate(waits, 5):
        assert cli.main(['plan', 'add', f'I-{n}', goal, '--goal', goal, *add]) == 0
    assert cli.main(['plan', 'add', 'I-20', 'any case', '--goal', 'g-1', *add]) == 0
    rows = [r['data'] for r in ws.rows(root, 'plan.approved')]
    assert [sorted(r['items']) for r in rows] == [['I-1', 'I-2'], ['I-3'], ['I-20']] and all(r['auto'] and r['line'] for r in rows)
    assert sorted(i['id'] for i in plan.items(root) if not i['approved']) == sorted(f'I-{n}' for n in range(4, 12))
    gaps = {r['item']: r['gaps'][0]['text'] for r in board.compute(root)}
    assert gaps['I-2'] == 'no pull request yet' and gaps['I-4'] == gaps['I-5'] == gaps['I-11'] == 'awaiting plan approval'


@pytest.mark.parametrize('said, met', [('Met', True), ('Met (Recommended)', True), ('met.', True), ('Yes', True),
                                       ('Not met', False), ('Met, but keep it open for the docs', False)])
def test_a_goal_answered_met_is_met_and_its_new_items_wait_for_the_owner(root, fake, monkeypatch, said, met):
    """#1350: plan pass offers Met and Not met; Met counts as met, so auto-approve skips the goal's new items."""
    from wuwei import __main__ as cli, view
    monkeypatch.chdir(root)
    (root / ws.DIR / 'goals.md').write_text('## G-1\nOutcome: ship\n')
    ws.set_config(root, 'allow', 'auto-approve')
    answer_goal(root, 'goal: G-1 met? 3 of 3 merged.', said)
    assert view.goal_status(root)[1] == ['G-1'] * met
    assert cli.main(['plan', 'add', 'I-1', 'x', '--goal', 'G-1', '--repo', 'acme/app', '--value', '5', '--time', '3', '--risk', '2', '--size', '2']) == 0
    assert plan.find(root, 'I-1')['approved'] is not met


def test_auto_approve_matches_no_heading_for_a_missing_goal_and_fails_closed_on_an_unreadable_goals_file(root, fake, monkeypatch, capsys):
    """1291 round 2: a `## None` heading never matches an item with no goal; a goals.md that is not UTF-8 approves nothing, crashing nothing."""
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    ws.set_config(root, 'allow', 'auto-approve')
    (root / ws.DIR / 'goals.md').write_text('## None\nOutcome: x\n\n## G-1\nOutcome: a\n')
    plan.add(root, 'I-1', 'no goal', None, 'acme/app', 'light', scores())
    assert cli.main(['plan', 'view']) == 0 and not plan.find(root, 'I-1')['approved']
    (root / ws.DIR / 'goals.md').write_bytes(b'## G-1\nOutcome: \xff\n')
    add = ['--goal', 'G-1', '--repo', 'acme/app', '--value', '5', '--time', '3', '--risk', '2', '--size', '2']
    for argv in (['plan', 'add', 'I-2', 'x', *add], ['plan', 'show', 'I-2'], ['plan'], ['plan', 'done', 'I-1'], ['plan', 'view']):
        assert cli.main(argv) == 0, argv
    assert not plan.find(root, 'I-2')['approved'] and not ws.rows(root, 'plan.approved')


def test_an_operations_item_shows_its_run_evidence_not_a_missing_pr(root, fake, monkeypatch):
    from wuwei import __main__ as cli, board
    monkeypatch.chdir(root)
    plan.add(root, 'G1-RESPLIT', 'Slack windows re-split', 'G-1', 'acme/app', 'light', scores())
    plan.approve(root, 'Approve')
    assert cli.main(['plan', 'run', 'G1-RESPLIT', '--reason', '63 of 65 windows terminal; 2 re-driven in run r-42']) == 0
    rows = [r for r in board.compute(root) if r['item'] == 'G1-RESPLIT']
    assert [g['text'] for g in rows[0]['gaps']] == ['run: 63 of 65 windows terminal; 2 re-driven in run r-42']
    cli.main(['plan', 'done', 'G1-RESPLIT', '--reason', 'r-42 done: 65 of 65 terminal'])
    assert not [r for r in board.compute(root) if r['item'] == 'G1-RESPLIT']


@pytest.mark.parametrize('data', [{'items': [{'id': 'I-1', 'title': 't'}]}, 'I-1', {'candidates': 'I-1'},
                                  [{'id': 'I-1', 'title': 't', 'scores': scores()}, {'title': 'no id'}],
                                  [{'id': 'I-1'}], ['I-1']])
def test_a_wrong_shape_candidates_file_is_refused_and_adds_nothing(root, tmp_path, monkeypatch, capsys, data):
    import json
    from wuwei import __main__ as cli
    lead = tmp_path / 'lead.json'
    lead.write_text(json.dumps(data))
    monkeypatch.chdir(root)
    assert cli.main(['plan', 'add', '--from', str(lead)]) == 2
    assert '{"candidates": [{"id", "title", ...}]}' in capsys.readouterr().err
    assert plan.items(root) == []


def test_a_changed_promise_or_acceptance_needs_approval_again(root, fake):
    from wuwei import board
    plan.add(root, 'A', 'a', 'G-1', 'acme/app', 'light', scores(), promise='one route', acceptance=['given A'])
    plan.approve(root, 'Approve')
    plan.add(root, 'A', 'a', 'G-1', 'acme/app', 'light', scores(), promise='one route', acceptance=['given A'])
    assert plan.find(root, 'A')['approved']
    plan.add(root, 'A', 'a', 'G-1', 'acme/app', 'light', scores(), promise='two routes', acceptance=['given A'])
    assert not plan.find(root, 'A')['approved']
    assert board.compute(root)[0]['gaps'][0]['text'] == 'awaiting plan approval'
    plan.approve(root, 'Approve')
    plan.add(root, 'A', 'a', 'G-1', 'acme/app', 'light', scores(), acceptance=['given B'])
    assert not plan.find(root, 'A')['approved']


@pytest.mark.parametrize('change', [{'repo': 'acme/other'}, {'goal': 'G-2'}])
def test_a_changed_repo_or_goal_needs_approval_again(root, change):
    """#1349: with auto-approve off, an approved item moved to another repository or goal waits for the owner again."""
    item = {'item_id': 'A', 'title': 'a', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'scores': scores(), 'promise': 'one route'}
    plan.add(root, **item)
    plan.approve(root, 'Approve')
    plan.add(root, **{**item, **change})
    assert not plan.find(root, 'A')['approved']


def test_plan_run_refuses_without_a_reason(root, monkeypatch, capsys):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    plan.add(root, 'A', 'a', 'G-1', 'acme/app', 'light', scores())
    assert cli.main(['plan', 'run', 'A']) == 2
    assert '--reason' in capsys.readouterr().err
    assert plan.find(root, 'A').get('kind') is None and not ws.rows(root, 'item.open')
    assert cli.main(['plan', 'run', 'A', '--reason', 'ran X, it showed Y']) == 0
    assert plan.find(root, 'A')['reason'] == 'ran X, it showed Y'


def test_plan_help_gives_each_action_its_own_line(capsys):
    from wuwei import __main__ as cli
    with pytest.raises(SystemExit):
        cli.main(['plan', '--help'])
    lines = capsys.readouterr().out.splitlines()
    for action in ('show', 'add', 'park', 'drop', 'done', 'run', 'restore', 'pass', 'view'):
        assert len([line for line in lines if line.lstrip().startswith(action + ' ')]) == 1, action


def test_candidates_keep_acceptance_written_under_the_cli_flag_name(root, tmp_path):
    import json
    lead = tmp_path / 'lead.json'
    lead.write_text(json.dumps([{'id': 'A-1', 'title': 't', 'scores': {'value': 3, 'time': 3, 'risk': 3, 'size': 1},
                                 'accept': ['given x, when y, then z']}]))
    [item] = plan.add_from(root, lead)
    assert item['acceptance'] == ['given x, when y, then z']


def goals_md(root, dates):
    (root / ws.DIR / 'goals.md').write_text('# Goals\n\n' + ''.join(
        f'## {name}\nOutcome: o\nMeasure: m\nDate: {date}\n\n' for name, date in dates.items()))


def plan_pass(capsys):
    from wuwei import __main__ as cli
    assert cli.main(['plan', 'pass', '--reason', 'morning']) == 0
    return capsys.readouterr().out


def answer_goal(root, question, reply):
    from wuwei import hook
    return hook.handle(root, 'PostToolUse', answered(root, [question], {question: reply}))


def test_a_plan_pass_offers_each_goal_whose_date_passed_once(root, monkeypatch, capsys):
    import datetime
    monkeypatch.chdir(root)
    day = lambda n: (ws.now() + datetime.timedelta(days=n)).date().isoformat()  # noqa: E731
    goals_md(root, {'G-1': day(-1), 'G-2': day(1), 'G-3': day(0), 'G-4': '', 'G-5': 'end of Q4', 'G-6': day(-9),
                    'G-7': day(-1), 'Release': day(-1), 'G-8': '1 October 2026', 'G-9': day(-3), 'g-10': day(-1),
                    'g-11': day(-1), 'G-12': day(-40)[:7]})
    answer_goal(root, 'goal: G-6 met? 100 percent at 2026-10-01.', 'Yes')
    answer_goal(root, 'goal: g-10 met? done.', 'Yes')  # a lowercase heading, ruled met in lowercase
    real = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: real - datetime.timedelta(days=5))  # met early, before its date
    answer_goal(root, 'goal: G-7 met? shipped early.', 'Yes')
    monkeypatch.setattr(ws, 'now', lambda: real - datetime.timedelta(days=3))  # a no on the goal's own date
    answer_goal(root, 'goal: G-9 met? not yet.', 'No')
    monkeypatch.setattr(ws, 'now', lambda: real)
    out = plan_pass(capsys)
    assert out.count(f"goal G-1 dated {day(-1)}: ask the owner 'goal: G-1 met? <evidence>'") == 1
    assert [line for line in out.splitlines() if line.startswith('goal ')] == [
        f"goal G-1 dated {day(-1)}: ask the owner 'goal: G-1 met? <evidence>'",
        f"goal G-11 dated {day(-1)}: ask the owner 'goal: G-11 met? <evidence>'"]
    assert ws.rows(root, 'plan.pass')


def test_a_no_keeps_the_goal_quiet_until_its_date_moves(root, monkeypatch, capsys):
    import datetime
    monkeypatch.chdir(root)
    day = lambda n: (ws.now() + datetime.timedelta(days=n)).date().isoformat()  # noqa: E731
    goals_md(root, {'G-2': day(-1)})
    out = answer_goal(root, 'goal: G-2 met? 80 percent against 100.', 'No, keep it open')
    assert 'goal G-2 recorded as open' in out['hookSpecificOutput']['additionalContext']
    assert [r['data']['approved'] for r in ws.rows(root, 'ruling')] == [False]
    assert 'goal G-2' not in plan_pass(capsys)
    assert 'goal G-2' not in plan_pass(capsys)
    real = ws.now()
    goals_md(root, {'G-2': day(-1), 'G-3': day(-6)})
    monkeypatch.setattr(ws, 'now', lambda: real - datetime.timedelta(days=5))  # a no given five days ago
    answer_goal(root, 'goal: G-3 met? not yet.', 'No')
    monkeypatch.setattr(ws, 'now', lambda: real)
    assert 'goal G-3' not in plan_pass(capsys)
    goals_md(root, {'G-2': day(-1), 'G-3': day(-5)})  # moved to the day of the no: still held
    assert 'goal G-3' not in plan_pass(capsys)
    goals_md(root, {'G-2': day(-1), 'G-3': day(-2)})  # the owner moved the date past the day of the no
    assert f"goal G-3 dated {day(-2)}: ask the owner 'goal: G-3 met? <evidence>'" in plan_pass(capsys)


def test_a_goal_the_owner_rewrites_in_place_is_a_new_goal(root, monkeypatch, capsys):
    import datetime
    from wuwei import report
    monkeypatch.chdir(root)
    day = lambda n: (ws.now() + datetime.timedelta(days=n)).date().isoformat()  # noqa: E731
    goals = root / ws.DIR / 'goals.md'
    goals.write_text(f'# Goals\n\n## G-1\nOutcome: ship 3.0\nDate: {day(-3)}\n')
    answer_goal(root, 'goal: G-1 met? 3.0 shipped.', 'Yes')
    assert [r['data']['outcome'] for r in ws.rows(root, 'ruling')] == ['ship 3.0']
    assert 'goal G-1' not in plan_pass(capsys)
    assert 'Met goals: G-1.' in report.day(root)
    goals.write_text(f'# Goals\n\n## G-1\nOutcome: halve review latency\nDate: {day(-1)}\n')
    assert f"goal G-1 dated {day(-1)}: ask the owner 'goal: G-1 met? <evidence>'" in plan_pass(capsys)
    assert 'Met goals: none.' in report.day(root)


def codex_job(folder, status, said=''):
    """A fixture copy of the Codex companion's job file shape (state/<workspace>/jobs/<id>.json), read 2026-10-20."""
    import json
    path = folder / 'task-mukx4f0u-z6hz7v.json'
    path.write_text(json.dumps({'id': 'task-mukx4f0u-z6hz7v', 'kind': 'task', 'status': status, 'phase': 'done',
                                'pid': None, 'logFile': str(folder / 'task-mukx4f0u-z6hz7v.log'),
                                'result': {'status': 0, 'threadId': 't', 'rawOutput': said, 'touchedFiles': []}}))
    return path


def test_job_refusal_leaves_approved_item_and_log_unchanged(root, monkeypatch, capsys):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    plan.add(root, 'A', 'a', 'G-1', '', 'light', scores(), promise='Count')
    plan.approve(root, 'Approve')
    before = plan.find(root, 'A')
    assert before['approved']
    assert cli.main(['plan', 'run', 'A', '--job', 'job.json']) != 0
    assert capsys.readouterr().err.splitlines() == [
        'wuwei: item A missing acceptance in the plan. Run wuwei plan add A ... --promise "<outcome>" --accept "<measurable result>"']
    assert plan.find(root, 'A') == before
    assert not ws.rows(root, 'item.open')
    assert cli.main(['plan', 'run', 'A', '--reason', 'checked count']) == 0


@pytest.mark.parametrize('status, said, shown', [
    ('running', '', 'job running'),
    ('queued', '', 'job queued'),
    ('completed', 'Done. Handoff in [HANDOFF.md](/wt/i-1/HANDOFF.md).', 'job completed, handoff /wt/i-1/HANDOFF.md'),
    ('completed', 'Pushed; see `/wt/i-1/HANDOFF.md`', 'job completed, handoff /wt/i-1/HANDOFF.md'),
    ('completed', 'Pushed and opened the draft.', 'job completed'),
    ('failed', 'turn failed', 'job failed'),
    ('cancelled', '', 'job cancelled'),
    ('completed', 'Should FR-026 hold the old rule or the new one?\n', 'job asked a question'),
    ('failed', 'turn failed: why did the build break?', 'job failed'),
    ('cancelled', 'Should I keep going?', 'job cancelled'),
])
def test_a_registered_codex_job_shows_its_state_on_the_board(root, fake, monkeypatch, tmp_path, status, said, shown):
    from wuwei import __main__ as cli, board
    monkeypatch.chdir(root)
    plan.add(root, 'A', 'a', 'G-1', 'acme/app', 'light', scores(), promise='Count', acceptance=['returns 2'])
    plan.approve(root, 'Approve')
    assert cli.main(['plan', 'run', 'A', '--job', str(codex_job(tmp_path, status, said))]) == 0
    assert [g['text'] for r in board.compute(root) if r['item'] == 'A' for g in r['gaps']] == [f'run: {shown}']


@pytest.mark.parametrize('content', [None, 'not json', '[1]', '{}', '{"status": null}', '{"status": "running", "result": "x"}',
                                     pytest.param('[' * 100000 + ']' * 100000, id='nested-200KB'), '{"status": ["running"]}',
                                     pytest.param('{"status": ' + '[' * 100000 + ']' * 100000 + '}', id='nested-status'),
                                     pytest.param('{"status": "running", "result": {"rawOutput": ' + '[' * 100000 + ']' * 100000 + '}}',
                                                  id='nested-rawOutput')])
def test_an_unreadable_codex_job_file_never_reads_done(root, fake, monkeypatch, tmp_path, content):
    from wuwei import __main__ as cli, board
    monkeypatch.chdir(root)
    plan.add(root, 'A', 'a', 'G-1', 'acme/app', 'light', scores(), promise='Count', acceptance=['returns 2'])
    plan.approve(root, 'Approve')
    job = tmp_path / 'job.json'
    content is None or job.write_text(content)
    assert cli.main(['plan', 'run', 'A', '--reason', 'Codex builder in /wt/a', '--job', str(job)]) == 0
    try:  # Python 3.14 parses arrays nested 100,000 deep; 3.13 does not
        parsed = json.loads(content or '')
    except (ValueError, RecursionError):
        parsed = None
    shown = 'job running' if isinstance(parsed, dict) and parsed.get('status') == 'running' else 'job state unreadable'
    assert [g['text'] for r in board.compute(root) if r['item'] == 'A' for g in r['gaps']] == [f'run: Codex builder in /wt/a; {shown}']
    assert cli.main(['plan', 'run', 'A', '--reason', 'job done, HANDOFF read']) == 0
    assert plan.find(root, 'A')['job'] == str(job)


def test_the_plan_list_shows_an_item_with_no_goal(root, monkeypatch, capsys):
    """#1209: an owe-style item kept with "goal": null is listed with a blank goal, never a TypeError."""
    from conftest import write_plan
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    write_plan(root, [{'id': 'R-10', 'title': 'reply owed', 'goal': None, 'tier': None, 'status': None, 'repo': None, 'score': 0}])
    assert cli.main(['plan']) == 0
    [row] = [line for line in capsys.readouterr().out.splitlines() if 'R-10' in line]
    assert 'None' not in row and row.split() == ['0', 'R-10', 'open', 'reply', 'owed']  # a null status reads open, its default


def test_a_job_file_read_while_the_companion_writes_it_is_read_again(root, fake, monkeypatch, tmp_path):
    """#1212: a read that meets the companion's half-written job file shows the job's state, never state unreadable."""
    from wuwei import __main__ as cli, board
    monkeypatch.chdir(root)
    plan.add(root, 'A', 'a', 'G-1', 'acme/app', 'light', scores(), promise='Count', acceptance=['returns 2'])
    plan.approve(root, 'Approve')
    path = codex_job(tmp_path, 'running')
    whole = path.read_text()
    assert cli.main(['plan', 'run', 'A', '--job', str(path)]) == 0
    path.write_text(whole[:40])  # the companion truncated the file and has not finished writing it

    def written(seconds):
        path.write_text(whole)
    monkeypatch.setattr(board.time, 'sleep', written)
    assert [g['text'] for r in board.compute(root) if r['item'] == 'A' for g in r['gaps']] == ['run: job running']


def test_plan_add_stores_the_builder_host_and_refuses_any_other(root, monkeypatch, capsys):
    """builder-host: --host session|agent, agent by default; any other value is refused at the CLI and in add."""
    import json
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    add = ['plan', 'add', 'I-1', 'long item', '--goal', 'G-1', '--repo', 'acme/app', '--value', '5', '--time', '3', '--risk', '2', '--size', '2']
    assert cli.main(add) == 0 and plan.find(root, 'I-1')['host'] == 'agent'
    assert cli.main(add + ['--host', 'session']) == 0
    capsys.readouterr()
    assert cli.main(['plan', 'show', 'I-1']) == 0 and json.loads(capsys.readouterr().out)['host'] == 'session'
    with pytest.raises(SystemExit):
        cli.main(add + ['--host', 'codex'])
    with pytest.raises(ValueError, match='host must be one of agent, session'):
        plan.add(root, 'I-2', 't', 'G-1', 'acme/app', 'light', scores(), host='Session')
    assert plan.find(root, 'I-1')['host'] == 'session' and plan.find(root, 'I-2') is None
    assert cli.main(add) == 0 and plan.find(root, 'I-1')['host'] == 'agent'  # a re-add without --host resets it, as it resets the tier


def test_plan_session_records_a_host_session_builder_and_refuses_an_agent_item(root, monkeypatch, capsys):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    plan.add(root, 'I-1', 'a', 'G-1', 'acme/app', 'standard', scores(), host='session')
    plan.add(root, 'I-2', 'b', 'G-1', 'acme/app', 'standard', scores())
    assert cli.main(['plan', 'session', 'i-1', 'session_01ABC']) == 0
    assert capsys.readouterr().out == 'I-1 builder session session_01ABC recorded\n'
    assert (plan.find(root, 'I-1')['session'], plan.find(root, 'I-1')['status']) == ('session_01ABC', 'open')
    assert cli.main(['plan', 'session', 'I-2', 'session_02']) == 2
    assert '(I-2: host agent, open)' in capsys.readouterr().err and 'session' not in plan.find(root, 'I-2')
    assert cli.main(['plan', 'session', 'I-1']) == 2 and plan.find(root, 'I-1')['session'] == 'session_01ABC'
    capsys.readouterr()
    for status in ('done', 'parked', 'dropped'):  # a closed item stays closed: a session record never reopens it
        plan.mark(root, 'I-1', status, 'closed')
        assert cli.main(['plan', 'session', 'I-1', 'session_09']) == 2 and f'(I-1: host session, {status})' in capsys.readouterr().err
        assert (plan.find(root, 'I-1')['status'], plan.find(root, 'I-1')['session']) == (status, 'session_01ABC')
    assert cli.main(['plan', 'session', 'I-9', 'session_09']) == 2 and capsys.readouterr().err == 'wuwei: I-9 is not in the plan\n'
    assert cli.main(['plan', 'session', 'I-9']) == 2 and capsys.readouterr().err == 'wuwei: I-9 is not in the plan\n'  # no session id: still a refusal


def test_a_second_expedite_is_refused_naming_the_holder_and_the_commands_that_free_it(root):
    plan.add(root, 'E-1', 'urgent', 'G-1', 'acme/app', 'light', scores(), cls='expedite')
    with pytest.raises(ValueError) as refused:
        plan.add(root, 'E-2', 'urgent too', 'G-1', 'acme/app', 'light', scores(), cls='expedite')
    assert str(refused.value).startswith('E-1 is already expedite')
    assert 'wuwei plan done E-1 --reason' in str(refused.value) and 'wuwei plan park E-1 --reason' in str(refused.value)
    assert plan.find(root, 'E-2') is None


@pytest.mark.parametrize('writer', ['owe', 'merge', 'approve', 'upgrade', 'add', 'followup'])
def test_two_writers_in_one_workspace_keep_both_changes(root, monkeypatch, writer):  # #1351: a park and a second writer, in turn
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from wuwei import upgrade
    plan.add(root, 'I-1', 'a', 'G-1', 'acme/app', 'light', scores())
    plan.add(root, 'I-2', 'b', 'G-1', 'acme/app', 'light', scores())
    ready, attempted = threading.Event(), threading.Event()
    write, lock = ws.atomic_write, ws._locked

    def held(path, data, *rest):
        if not ready.is_set():
            ready.set()
            assert attempted.wait(5)
        return write(path, data, *rest)

    def contend(handle, **options):
        if ready.is_set() and handle.name.endswith('plan.lock'):
            attempted.set()
        return lock(handle, **options)
    monkeypatch.setattr(ws, 'atomic_write', held)
    monkeypatch.setattr(ws, '_locked', contend)
    draws = iter([7, 8])
    monkeypatch.setattr(plan.random, 'randrange', lambda a, b: next(draws))
    second = {'add': lambda: plan.add(root, 'I-3', 'c', 'G-1', 'acme/app', 'light', scores()),
              'followup': lambda: plan.followup(root, 'close it', 'acme/app', 'G-1', 'why'),
              'owe': lambda: plan.owe(root, 'https://example.com/t/1', 'a question', 'owner'),
              'merge': lambda: plan.merge(root, json.dumps({'items': [{'id': 'I-9', 'title': 'theirs', 'status': 'open'}]})),
              'approve': lambda: plan.approve(root, 'yes'), 'upgrade': lambda: upgrade._add(root, upgrade._item('I-3', 't', {}, 'wsjf', 'why'))}
    with ThreadPoolExecutor(1) as pool:
        if writer == 'followup':  # the first draw must see the ID the other writer just took
            first = pool.submit(plan.add, root, 'X-7', 'first', 'G-1', 'acme/app', 'light', scores())
        else:
            first = pool.submit(plan.mark, root, 'I-1', 'parked', 'later')
        assert ready.wait(5)
        try:
            second[writer]()
        finally:
            attempted.set()
        first.result()
    found = {r['id']: r for r in plan.items(root)}
    if writer == 'followup':
        assert found['X-7']['title'] == 'first' and found['X-8']['approved']
        return
    assert found['I-1']['status'] == 'parked' and ws.rows(root, 'item.parked')
    assert {'owe': lambda: [r['status'] for r in found.values() if r.get('kind') == 'reply'] == ['open'] and ws.rows(root, 'reply.owed'), 'merge': lambda: 'I-9' in found,
            'approve': lambda: found['I-2']['approved'], 'upgrade': lambda: 'I-3' in found, 'add': lambda: 'I-3' in found}[writer]()


def test_a_followup_is_approved(root):
    item = plan.followup(root, 'close it', 'acme/app', 'G-1', 'why')
    assert plan.find(root, item['id'])['approved'] is True


def test_a_drawn_id_already_in_the_plan_is_drawn_again(root, monkeypatch):  # #1353: a repeat would be lost at the merge by id
    import types
    draws, bounds = iter([7, 7, 8, 5, 5, 9]), set()
    monkeypatch.setattr(plan, 'random', types.SimpleNamespace(randrange=lambda a, b: bounds.add((a, b)) or next(draws)))
    made = [plan.owe(root, 'https://x/1', 'q', 'Ana')['id'], plan.owe(root, 'https://x/2', 'q', 'Bo')['id'],
            plan.followup(root, 'one', 'acme/app', 'G-1', 'why')['id'], plan.followup(root, 'two', 'acme/app', 'G-1', 'why')['id']]
    assert made == ['R-7', 'R-8', 'X-5', 'X-9'] and sorted(r['id'] for r in plan.items(root)) == sorted(made)
    assert bounds == {(1, 10 ** 6)}


@pytest.mark.parametrize('bad', [b'{"items": [', b'not json', b'{}', b'{"items":{}}', b'{"items":[{"id":42}]}', b'{"items": [{"id": "X"}, {}]}', b'[]', b'\xff\xfe'])
def test_a_plan_that_cannot_be_read_is_never_replaced(root, bad):
    from wuwei import upgrade
    path = root / ws.DIR / 'plan.json'
    path.write_bytes(bad)
    writers = [lambda: plan.add(root, 'I-1', 'a', 'G-1', 'acme/app', 'light', scores()),
               lambda: plan.mark(root, 'I-1', 'parked', 'later'), lambda: plan.approve(root, 'yes'),
               lambda: plan.owe(root, 'https://example.com/t/1', 'a question', 'owner'),
               lambda: plan.followup(root, 'close it', 'acme/app', 'G-1', 'why'),
               lambda: upgrade._add(root, upgrade._item('I-2', 't', {}, 'wsjf', 'why'))]
    for writer in writers:
        with pytest.raises(ValueError, match='not a readable plan'):
            writer()
        assert path.read_bytes() == bad
    assert not plan.merge(root, json.dumps({'items': [{'id': 'I-9', 'title': 'theirs'}]})) and path.read_bytes() == bad  # sync keeps or takes it whole
    assert not ws.rows(root, 'item.added') and not ws.rows(root, 'reply.owed')


def test_a_missing_plan_starts_empty(root):
    item = plan.owe(root, 'https://example.com/t/1', 'a question', 'owner')
    assert [r['id'] for r in plan.items(root)] == [item['id']] and re.fullmatch(r'R-[0-9]+', item['id'])


def test_a_slow_sync_fetch_never_holds_up_a_mark(root, monkeypatch):
    import threading
    from wuwei import sync
    plan.add(root, 'I-1', 'a', 'G-1', 'acme/app', 'light', scores())
    done = []

    def fetch(top, state):  # another session marks while this sync waits on the network
        other = threading.Thread(target=lambda: done.append(plan.mark(root, 'I-1', 'parked', 'later')))
        other.start()
        other.join(5)
    monkeypatch.setattr(sync, '_top', lambda root: root)
    monkeypatch.setattr(sync, '_fetch', fetch)
    sync.pull(root)
    assert done and plan.find(root, 'I-1')['status'] == 'parked'


def test_save_refuses_numeric_id(root):
    with pytest.raises(ValueError, match='item ID'):
        plan.save(root, [dict(id=42)])
    assert not (root / ws.DIR / 'plan.json').exists()


@pytest.mark.parametrize('command,hint', [('sent', 'owner/repo#number'), ('owe', 'the thread link or id')])
def test_positional_help(command, hint, capsys):
    from wuwei import __main__ as cli
    with pytest.raises(SystemExit) as exit:
        cli.main([command, '--help'])
    assert exit.value.code == 0 and hint in ' '.join(capsys.readouterr().out.split())


@pytest.mark.parametrize('stage', ['nested add', 'save', 'approval'])
def test_a_failed_plan_reread_stops_the_writer(root, monkeypatch, stage):
    from pathlib import Path
    path = root / ws.DIR / 'plan.json'
    path.write_text(json.dumps({'items': [{'id': 'I-1'}]}))
    read, reads = Path.read_bytes, 0

    def fail_once(file):
        nonlocal reads
        if file == path:
            reads += 1
            fail = ws.rows(root, 'item.added') if stage == 'approval' else reads == 2
            if fail:
                monkeypatch.setattr(Path, 'read_bytes', read)
                raise OSError('read failed')
        return read(file)
    monkeypatch.setattr(Path, 'read_bytes', fail_once)
    with pytest.raises(ValueError, match='not a readable plan'):
        if stage == 'save':
            plan.owe(root, 'thread', 'question', 'owner')
        else:
            plan.followup(root, 'close it', 'acme/app', 'G-1', 'why')
    assert plan.find(root, 'I-1') is not None
    assert len(plan.items(root)) == (2 if stage == 'approval' else 1)


@pytest.mark.parametrize('host', ['opencode', 'claude', 'codex'])
def test_stamp_approval(root, stamp, monkeypatch, capsys, fake, host):
    from wuwei import __main__ as cli
    (root / ws.DIR / 'goals.md').write_text('## G-1\nOutcome: win\n', encoding='utf-8')
    ws.set_config(root, 'allow', 'auto-approve')
    if host != 'opencode':
        monkeypatch.delenv('OPENCODE_SESSION_ID')
        monkeypatch.setenv('CODEX_THREAD_ID' if host == 'codex' else 'CLAUDE_CODE_SESSION_ID', 'root')
        monkeypatch.setenv('WUWEI_CALL', 'junk')
    (root / 'lead.json').write_text(json.dumps([{'id': 'B', 'title': 'batch', 'goal': 'G-1', 'repo': 'acme/app', 'scores': scores()}]), encoding='utf-8')
    add = ['plan', 'add', 'A', 'one', '--goal', 'G-1', '--repo', 'acme/app', '--value', '5', '--time', '3', '--risk', '2', '--size', '2']
    for args in (add, ['plan', 'add', '--from', 'lead.json'], ['plan', 'view']):
        assert cli.main(args) == 0
        assert capsys.readouterr().err.count('doors are OFF') == int(host == 'opencode')
        assert all(bool(i['approved']) == (host != 'opencode') for i in plan.items(root))
    if host == 'opencode':
        stamp('plan', 'view')
        assert cli.main(['plan', 'view']) == 0 and all(i['approved'] for i in plan.items(root))
        add[2] = 'C'
        stamp(*add)
        assert cli.main(add) == 0 and plan.find(root, 'C')['approved']


def test_goal_limit_queues_in_score_order_until_room(root, fake, monkeypatch, capsys):
    from wuwei import __main__ as cli, board
    monkeypatch.chdir(root)
    goals = root / ws.DIR / 'goals.md'
    goals.write_text('## G-1\nLimit: 2\n')
    ws.set_config(root, 'allow', 'auto-approve')
    path = root / 'lead.json'
    path.write_text(json.dumps([dict(id=f'I-{n}', title='work', goal='g-1', repo='acme/app', scores=scores(value=n))
                                for n in (1, 2, 3, 5, 8)]))
    assert cli.main(['plan', 'add', '--from', str(path)]) == 0
    assert [i['id'] for i in plan.items(root) if i['approved']] == ['I-8', 'I-5']
    queued = [g for r in board.rows(root) for g in r['gaps'] if g['text'] == 'queued: goal limit 2']
    assert len(queued) == 3 and all(not g['owner'] and not g['actionable'] for g in queued)
    assert 'awaiting plan approval' not in board.text(board.rows(root))
    assert cli.main(['plan', 'view']) == 0 and 'Ask:' not in capsys.readouterr().out
    assert '<b>0</b><span>awaiting approval' in (root / ws.DIR / 'plan.html').read_text()
    assert 'queued: goal limit 2' in (root / ws.DIR / 'plan.html').read_text()
    plan.mark(root, 'I-8', 'done')
    assert cli.main(['plan', 'view']) == 0 and plan.find(root, 'I-3')['approved']
    plan.add(root, 'I-1', 'work', 'g-1', 'acme/app', 'smart', scores(value=13))
    assert cli.main(['plan', 'view']) == 0 and not plan.find(root, 'I-1')['approved']
    goals.write_text('## G-1\nLimit: 1\n')
    assert cli.main(['plan', 'view']) == 0
    assert [i['id'] for i in plan.items(root) if i['approved'] and i['status'] == 'open'] == ['I-5', 'I-3']
    for name in ('I-5', 'I-3'):
        plan.mark(root, name, 'parked')
    assert cli.main(['plan', 'view']) == 0 and plan.find(root, 'I-1')['approved']


@pytest.mark.parametrize('bad', ['2.5', '-1', '', '2\nLimit: 3'])
def test_goal_limits_are_independent(root, fake, monkeypatch, bad):
    from wuwei import __main__ as cli, board
    monkeypatch.chdir(root)
    (root / ws.DIR / 'goals.md').write_text(f'## G-1\n## G-2\nLimit: {bad}\n## G-3\nLimit: 0\n')
    ws.set_config(root, 'allow', 'auto-approve')
    for n in '123':
        plan.add(root, n, 'work', f'G-{n}', 'acme/app', 'light', scores())
    assert cli.main(['plan', 'view']) == 0
    assert [i['id'] for i in plan.items(root) if i['approved']] == ['1']
    text = board.text(board.rows(root))
    assert 'invalid Limit' in text and 'G-2' in text and 'queued: goal limit 0' in text
    assert set(plan.approve(root, 'Approve', shown=plan.digest(plan.items(root)))) == set('123')


def test_duplicate_link_skips_only_other_ids(root, monkeypatch, capsys):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    path = root / 'lead.json'
    link = 'https://example.org/1'
    path.write_text(json.dumps([dict(id='A', title='one', scores=scores(), link=link)]))
    assert cli.main(['plan', 'add', '--from', str(path)]) == 0
    assert plan.find(root, 'A').get('link') == link
    assert cli.main(['plan', 'add', 'a', 'one', '--link', link, '--value', '5', '--time', '3', '--risk', '2', '--size', '2']) == 0
    assert cli.main(['plan', 'show', 'A']) == 0 and link in capsys.readouterr().out
    plan.mark(root, 'A', 'dropped', 'already fixed')
    path.write_text(json.dumps([dict(id=k, title=k, scores=scores(), link=link + suffix)
                                for k, suffix in [('B', '/'), ('C', '0'), ('D', '')]]))
    assert cli.main(['plan', 'add', '--from', str(path)]) != 0
    errors = capsys.readouterr().err.splitlines()
    assert len(errors) == 2 and all('A' in e and 'dropped' in e and 'already fixed' in e for e in errors)
    assert {i['id'] for i in plan.items(root)} == {'A', 'C'}


def test_two_goal_limits_and_unlimited_view(root, monkeypatch, capsys):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    goals = root / ws.DIR / 'goals.md'
    goals.write_text('## G-1\nLimit: 1\n## G-2\nLimit: 2\n')
    ws.set_config(root, 'allow', 'auto-approve')
    for goal in ('G-1', 'G-2'):
        for value in (1, 2, 3):
            plan.add(root, f'{goal}-{value}', 'work', goal, 'acme/app', 'light', scores(value=value))
    assert cli.main(['plan', 'view']) == 0
    assert {i['id'] for i in plan.items(root) if i['approved']} == {'G-1-3', 'G-2-3', 'G-2-2'}
    assert 'Every open item is approved' not in capsys.readouterr().out
    goals.write_text('## G-1\n## G-2\n')
    assert cli.main(['plan', 'view']) == 0
    assert 'Every open item is approved: ask no plan: question.' in capsys.readouterr().out


@pytest.mark.parametrize('status', ['parked', 'dropped', 'done'])
@pytest.mark.parametrize('limited', [True, False])
def test_reopened_approval(root, monkeypatch, status, limited):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    (root / ws.DIR / 'goals.md').write_text('## G-1\n' + 'Limit: 1\n' * limited)
    ws.set_config(root, 'allow', 'auto-approve')
    for key in 'AB':
        plan.add(root, key, key, 'g-1', 'acme/app', 'light', scores())
    cli.main(['plan', 'view'])
    assert plan.find(root, 'A')['approved']
    plan.mark(root, 'A', status, 'declined')
    cli.main(['plan', 'view'])
    assert plan.find(root, 'B')['approved']
    if status == 'parked':
        assert cli.main(['plan', 'restore', 'A']) == 0
    else:
        plan.add(root, 'A', 'A', 'g-1', 'acme/app', 'light', scores())
    assert plan.find(root, 'A')['status'] == 'open'
    assert plan.find(root, 'A')['approved'] is not limited
    if limited:
        cli.main(['plan', 'view'])
        assert not plan.find(root, 'A')['approved']
        plan.mark(root, 'B', 'done')
        cli.main(['plan', 'view'])
        assert plan.find(root, 'A')['approved']


def test_reimport_keeps_parked_reason(root):
    plan.add(root, 'A', 'old', '', '', 'smart', scores())
    plan.mark(root, 'A', 'parked', 'declined')
    path = root / 'lead.json'
    path.write_text(json.dumps([dict(id='A', title='new', scores=scores())]))
    [item] = plan.add_from(root, path)
    assert (item['title'], item['status'], item['reason']) == ('new', 'parked', 'declined')
    with pytest.raises(ValueError, match='parked.*declined.*plan restore A'):
        plan.mark(root, 'A', 'open', 'run evidence', kind='run')


def test_mixed_import_keeps_each_refusal(root, monkeypatch, capsys):
    from wuwei import __main__ as cli
    monkeypatch.chdir(root)
    (root / ws.DIR / 'goals.md').write_text('## G-1\n')
    ws.set_config(root, 'allow', 'auto-approve')
    path = root / 'batch.json'
    path.write_text(json.dumps([dict(id=k, title=k, scores=scores(), goal='G-1', **fields) for k, fields in
                                zip('ABCDE', [dict(link='x'), dict(link='x'), dict(after=['B']), dict(after=['missing']), {}])]))
    assert cli.main(['plan', 'add', '--from', str(path)]) != 0
    errors = capsys.readouterr().err.splitlines()
    assert len(errors) == 3 and 'A' in errors[0] and 'B' in errors[1] and 'missing' in errors[2]
    assert {i['id'] for i in plan.items(root) if i['approved']} == {'A', 'E'}


def test_direct_link_errors(root):
    for link in (1, [], None):
        with pytest.raises(ValueError, match='link'):
            plan.add(root, 'A', 'a', '', '', 'smart', scores(), link=link)
    plan.add(root, 'A', 'a', '', '', 'smart', scores(), link='x')
    with pytest.raises(ValueError, match='A'):
        plan.add(root, 'B', 'b', '', '', 'smart', scores(), link='x/')
    path = root / 'batch.json'
    path.write_text(json.dumps([dict(id='B', title='b', scores=scores(), link='x')]))
    with pytest.raises(ValueError, match='A'):
        plan.add_from(root, path)


def test_no_queue_for_manual_or_met(root, fake):
    from wuwei import board
    (root / ws.DIR / 'goals.md').write_text('## G-1\nLimit: 0\nOutcome: ready\n')
    plan.add(root, 'A', 'a', 'G-1', 'acme/app', 'smart', scores())
    assert 'awaiting plan approval' in board.text(board.compute(root))
    ws.set_config(root, 'allow', 'auto-approve')
    ws.record(root, 'ruling', dict(kind='goal.met', approved=True, goal='G-1', outcome='ready'))
    assert 'awaiting plan approval' in board.text(board.compute(root))
