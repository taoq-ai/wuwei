import datetime

import pytest

from conftest import answered, make_pr, write_plan
from wuwei import __main__ as cli, evidence, gh, report, ws


def test_the_report_lists_the_day_and_what_slipped(root, fake):
    write_plan(root, [{'id': 'I-1', 'title': 'change', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light',
                       'status': 'open', 'score': 3}])
    fake.prs['42'] = make_pr(files=('src/app.py',))
    merged = make_pr(number=40, state='MERGED')
    merged['mergedAt'] = ws.today() + 'T10:00:00Z'
    fake.prs['40'] = merged
    ws.record(root, 'refused', {'tool': 'Bash', 'reason': 'force push refused: history'})
    ws.record(root, 'prompt', {'questions': ['owner review: acme/app#41 at aaaaaaa'], 'answers': {}})
    text = report.day(root)
    assert '# WUWEI report' in text
    assert 'I-1' in text and 'no test in the diff' in text
    assert 'acme/app#40 merged without WUWEI reading its evidence' in text
    assert 'force push refused' in text
    assert 'Owner prompts: 1' in text
    assert 'Ledger: intact' in text


def test_the_report_lists_each_auto_approval_with_its_time_items_and_view_line(root, fake):
    """#1291: the owner reads what auto-approve approved without asking."""
    from wuwei import plan
    plan.add(root, 'I-1', 'a', 'G-1', 'acme/app', 'light', {'value': 1, 'time': 1, 'risk': 1, 'size': 1})
    plan.approve(root, 'auto-approve', '1 items on 1 goals, about 1 build hours; the plan is shown above.', {'G-1'})
    plan.approve(root, 'Approve')
    at = ws.rows(root, 'plan.approved')[0]['ts'][11:16]
    text = report.day(root)
    assert f'## Auto-approved\n- {at} UTC: I-1 (1 items on 1 goals, about 1 build hours; the plan is shown above.)\n' in text


def test_close_is_a_checkpoint_the_next_pass_reopens(root, fake):
    path = report.close(root)
    assert path.is_file() and ws.rows(root, 'day.closed')
    assert report.close(root) == path


def test_close_writes_the_report_with_the_github_app_pr(root, fake, monkeypatch):
    def run(args):
        if args[:2] == ['api', 'user']:
            raise gh.GhError('gh: Resource not accessible by integration (HTTP 403)')
        return fake(args)

    fake.graphql = False
    fake.prs['51'] = make_pr(number=51, body='App change', author='ci-app[bot]')
    monkeypatch.setattr(gh, 'run', run)
    monkeypatch.setenv('WUWEI_BOT_LOGIN', 'ci-app[bot]')
    monkeypatch.chdir(root)
    assert cli.main(['close']) == 0
    path = root / '.wuwei' / 'days' / ws.local_day() / 'report.md'
    board_text = path.read_text(encoding='utf-8').split('## Board\n', 1)[1].split('\n## Merges', 1)[0]
    assert '(acme/app#51)' in board_text


def merged(fake, number, title, at, created=None):
    pr = make_pr(number=number, state='MERGED', body='')
    pr.update(title=title, createdAt=created or at, mergedAt=at, updatedAt=at)
    fake.prs[str(number)] = pr


REVERTS = ['revert(infra/TIN-817): drop the issuer', 'revert: x', 'Revert "y"', 'fix: a revert-proof parser']


def test_dora_reads_the_code_host(root, fake):
    merged(fake, 2, 'Revert "feat: a"', '2026-10-02T02:00:00Z', '2026-10-02T00:00:00Z')
    merged(fake, 1, 'feat: a', '2026-10-01T10:00:00Z', '2026-10-01T00:00:00Z')
    fake.deployments = [{'created_at': '2026-10-03T00:00:00Z'}]
    table = report.dora(root, window=28, today='2026-10-15')
    assert table['acme/app'] == {'lead_time_hours': 6.0, 'deploys': 1, 'deploy_source': 'deployments',
                                 'change_failure_rate': 0.5, 'merged': 2, 'time_to_restore': 'unmeasured'}


def test_dora_counts_a_revert_by_its_first_word_in_any_case(root, fake):
    for number, title in enumerate(REVERTS, 1):
        merged(fake, number, title, '2026-10-01T00:00:00Z')
    table = report.dora(root, window=28, today='2026-10-15')['acme/app']
    assert (table['change_failure_rate'], table['merged']) == (0.75, 4)


@pytest.mark.parametrize('source', ['deployments', 'releases'])
def test_dora_counts_every_deploy_in_the_window_past_the_first_page(root, fake, source):
    rows = [{'created_at': f'2026-{day}T00:00:00Z', 'published_at': f'2026-{day}T00:00:00Z'}
            for day in ['10-10'] * 150 + ['09-01'] * 150]
    setattr(fake, source, rows)
    table = report.dora(root, window=28, today='2026-10-15')['acme/app']
    assert (table['deploys'], table['deploy_source'], table['time_to_restore']) == (150, source, 'unmeasured')
    assert len([args for args in fake.calls if f'/{source}?' in args[1]]) == 2  # the page that leaves the window is the last


def deploy(fake, number, environment, at, *states):
    fake.deployments.insert(0, {'id': number, 'environment': environment, 'created_at': at})  # newest first
    fake.statuses[str(number)] = list(states)


def test_a_failed_production_deploy_is_a_change_failure_restored_by_the_next_green_one(root, fake):
    """ai-stacks on 2026-10-19: two failed deploys of a new certificate, a revert, green about 4 hours later (#1177)."""
    day = (ws.now() - datetime.timedelta(days=2)).date().isoformat()
    for number, title in enumerate(['feat: a', 'feat: b', 'feat: c', 'feat: d', 'revert(infra/TIN-817): drop the issuer'], 1):
        merged(fake, number, title, f'{day}T07:00:00Z')
    deploy(fake, 1, 'Tinuiti Production', f'{day}T06:00:00Z', 'inactive', 'success')
    deploy(fake, 2, 'Tinuiti Production', f'{day}T08:00:00Z', 'failure', 'in_progress')
    deploy(fake, 3, 'staging', f'{day}T08:30:00Z', 'error')  # not production: no change failure
    deploy(fake, 4, 'Tinuiti Production', f'{day}T09:00:00Z', 'failure')  # the rerun: the same failure
    deploy(fake, 5, 'Tinuiti Production', f'{day}T12:06:00Z', 'success')
    deploy(fake, 6, 'Other Production', f'{day}T13:00:00Z', 'error')  # not yet restored: a failure without a restore time
    table = report.dora(root, window=28, today=ws.today())['acme/app']
    assert (table['change_failure_rate'], table['time_to_restore'], table['deploys']) == (0.6, 4.1, 6)
    assert evidence.budget(root, 'acme/app') == {'cfr': 0.6, 'merged': 5, 'raised': True}


def runs(fake, *rows):
    """evidence.failures over deploys an hour apart, oldest first: (environment, statuses newest first)."""
    for number, (environment, states) in enumerate(rows, 1):
        deploy(fake, number, environment, (datetime.datetime(2026, 10, 10) + datetime.timedelta(hours=number)).isoformat() + 'Z', *states)
    return evidence.failures('acme/app', [], fake.deployments)


def test_a_green_deploy_a_later_one_superseded_still_ends_the_failed_run(fake):
    found = runs(fake, ('Tinuiti Production', ['failure']), ('Tinuiti Production', ['inactive', 'success']),
                 ('Tinuiti Production', ['success']))
    assert found == (1, [('2026-10-10T01:00:00Z', '2026-10-10T02:00:00Z')])


@pytest.mark.parametrize('state', ['in_progress', 'queued', 'pending'])
def test_a_rerun_not_yet_finished_restores_nothing(fake, state):
    assert runs(fake, ('production', ['failure']), ('production', [state])) == (1, [])


def test_a_success_in_another_production_environment_leaves_the_run_open(fake):
    assert runs(fake, ('eu Production', ['failure']), ('us Production', ['success'])) == (1, [])


@pytest.mark.parametrize('environment', ['preprod', 'pre-prod', 'Pre-Production', 'pre_prod', 'nonprod', 'non-prod',
                                         'non-production', 'productivity-sandbox', 'reproduce', 'staging', ''])
def test_a_deploy_outside_production_is_no_change_failure_and_costs_no_status_read(fake, environment):
    assert runs(fake, (environment, ['failure'])) == (0, [])
    assert not [args for args in fake.calls if '/statuses' in args[1]]


@pytest.mark.parametrize('environment', ['production', 'Tinuiti Production', 'PROD-eu', 'prod', 'prod_eu', 'eu-prod'])
def test_a_failed_deploy_to_a_production_environment_is_a_change_failure(fake, environment):
    assert runs(fake, (environment, ['failure'])) == (1, [])


def test_github_s_production_flag_marks_production_whatever_the_name(fake):
    deploy(fake, 1, 'live', '2026-10-10T01:00:00Z', 'failure')
    fake.deployments[0]['production_environment'] = True
    assert evidence.failures('acme/app', [], fake.deployments) == (1, [])


@pytest.mark.parametrize('title', ['revertible: x', 'reverting x', 'fix: revert x'])
def test_a_title_that_only_starts_with_the_letters_of_revert_is_no_revert(title):
    assert evidence.failures('acme/app', [{'title': title}], []) == (0, [])


@pytest.mark.parametrize('refused', ['deployments', 'a status'])
def test_a_refused_deploy_read_still_counts_the_reverts_and_raises_the_tier(root, fake, refused):
    """A token without Deployments read dropped the whole rate, so the tier was not raised for a day (CWE-636)."""
    at = (ws.now() - datetime.timedelta(days=1)).isoformat(timespec='seconds')
    for number in range(1, 11):
        merged(fake, number, 'Revert "x"' if number < 3 else f'feat: {number}', at)
    deploy(fake, 1, 'production', at, 'failure')
    if refused == 'deployments':
        fake.deployments = None
    else:
        del fake.statuses['1']
    assert evidence.budget(root, 'acme/app') == {'cfr': 0.2, 'merged': 10, 'raised': True}


def test_the_rate_is_at_most_one_when_failed_runs_outnumber_merges(root, fake):
    at = (ws.now() - datetime.timedelta(days=1)).isoformat(timespec='seconds')
    merged(fake, 1, 'feat: a', at)
    for number in range(1, 4):
        deploy(fake, number, f'production {number}', at, 'failure')
    assert report.dora(root, window=28, today=ws.today())['acme/app']['change_failure_rate'] == 1.0
    assert evidence.budget(root, 'acme/app')['cfr'] == 1.0


def test_only_the_newest_hundred_production_deploys_cost_a_status_read(fake):
    found = runs(fake, *[('production', ['failure'] if n == 1 else ['success']) for n in range(1, 151)])
    assert found == (0, []) and len([args for args in fake.calls if '/statuses' in args[1]]) == 100


def test_budget_and_dora_count_every_merge_in_the_window_and_stop_past_it(root, fake):
    inside, before = ((ws.now() - datetime.timedelta(days=days)).isoformat(timespec='seconds') for days in (1, 60))
    for number in range(1, 401):
        merged(fake, number, 'Revert "x"' if number % 50 == 0 else f'feat: {number}', inside if number <= 250 else before)
    reads = lambda: len([args for args in fake.calls if 'state=closed' in args[1]])  # noqa: E731
    table = report.dora(root, window=28, today=ws.today())['acme/app']
    assert (table['merged'], table['change_failure_rate'], reads()) == (250, 0.02, 3)
    fake.calls.clear()
    assert evidence.budget(root, 'acme/app') == {'cfr': 0.02, 'merged': 250, 'raised': False}
    assert reads() == 3  # the third page holds the first PR updated before the window


def test_the_report_learns_from_what_shipped(root, fake):
    write_plan(root, [{'id': 'I-1', 'title': 'change', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light',
                       'status': 'open', 'score': 3}])
    now = ws.now().isoformat(timespec='seconds')
    for number, title in ((40, 'feat: login'), (41, 'Revert "feat: login"')):
        pr = make_pr(number=number, state='MERGED')
        pr.update(title=title, mergedAt=now)
        fake.prs[str(number)] = pr
    fake.prs['43'] = make_pr(number=43, body='a human fix')
    fake.prs['43']['headRefName'] = 'hotfix-cache'
    ws.record(root, 'attest', {'pr': 'acme/app#40', 'gate': 'quality', 'verdict': 'PASS', 'confidence': 'high'})
    ws.record(root, 'attest', {'pr': 'acme/app#40', 'gate': 'arch', 'verdict': 'FIX', 'confidence': 'low'})
    ws.record(root, 'seat.stopped', {'role': 'builder', 'tokens': 320})
    ws.record(root, 'ruling', {'kind': 'exception', 'pr': 'acme/app#42', 'head': 'aaaaaaa',
                               'gap': 'no test in the diff', 'approved': True})
    text = report.day(root)
    assert 'acme/app#40 reverted by #41; it passed: quality (high)' in text
    assert 'gate yield quality: 1 verdicts, 0 FIX' in text and 'gate yield arch: 1 verdicts, 1 FIX (100%)' in text
    assert 'builder 320' in text
    assert 'Unplanned: acme/app#43' in text
    assert 'acme/app: change failure rate 50% over 28 days' in text
    assert 'Sample for you this week: acme/app#4' in text
    assert 'acme/app#42 at aaaaaaa: no test in the diff' in text


def test_a_second_checkpoint_reports_what_changed_since_the_first(root, fake):
    report.close(root)
    ws.record(root, 'item.added', {'id': 'I-9'})
    ws.record(root, 'refused', {'tool': 'Bash', 'reason': 'force push refused'})
    text = report.day(root)
    assert '## Since the last checkpoint' in text
    assert 'item.added 1' in text and 'refused 1' in text


def test_the_report_lists_process_gaps_merged_past(root, fake):
    ws.record(root, 'merge.checked', {'pr': 'acme/app#42', 'process': ['specs/x/tasks.md has no checklist items']})
    assert 'acme/app#42 merged with process gaps: specs/x/tasks.md has no checklist items' in report.day(root)


def test_a_finding_written_after_the_merge_is_an_escape(root, fake):
    merged = make_pr(number=40, state='MERGED')
    import datetime
    merged['mergedAt'] = (ws.now() - datetime.timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
    fake.prs['40'] = merged
    ws.record(root, 'attest', {'pr': 'acme/app#40', 'gate': 'quality', 'verdict': 'PASS', 'head': 'a' * 40})
    ws.record(root, 'attest', {'pr': 'acme/app#40', 'gate': 'quality', 'verdict': 'FIX', 'head': 'a' * 40})
    assert 'merged before quality PASS' not in report.day(root)
    assert '- escaped (post-merge): acme/app#40 merged before quality FIX' in report.day(root)


def test_the_report_lists_the_goals_the_owner_ruled_met(root, fake):
    from wuwei import hook
    (root / ws.DIR / 'goals.md').write_text(''.join(f'## {g}\nOutcome: o\n\n' for g in ('G-1', 'G-2', 'G-4', 'G-5')))
    assert 'Met goals: none.' in report.day(root)
    for question, reply in (('owner review: acme/app#42 at aaaaaaa. Merge it?', 'Yes'), ('goal: G-2 met? 100 percent.', 'Yes'), ('goal: G-1 met? 40 percent.', 'No'),
                            ('goal: G-4 met? done.', 'Yes'), ('goal: G-4 met? reopened.', 'No'), ('goal: G-5 met? done.', 'Yes')):
        hook.handle(root, 'PostToolUse', answered(root, [question], {question: reply}))
    ws.record(root, 'ruling', {'kind': 'goal.other', 'goal': 'G-1', 'outcome': 'o', 'approved': True})  # another kind never counts
    assert 'Met goals: G-2, G-5.' in report.day(root)


def test_fix_rounds_count_across_an_items_gate_launches_and_tokens_per_merged_item(root, fake):
    write_plan(root, [{'id': i, 'title': 'change', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'status': status, 'score': 3,
                       'reason': reason} for i, status, reason in (('I-1', 'done', 'merged as acme/app#40'), ('I-2', 'done', 'merged as acme/app#41'),
                                                                   ('I-3', 'done', 'answered by the owner on the PR'), ('I-4', 'open', ''))])
    for agent, role, model, item, tokens in (('q1', 'sentinel-quality', 'claude-opus-5-5', 'I-1', 100), ('q2', 'sentinel-quality', 'claude-sonnet-5-5', 'I-1', 100),
                                             ('b1', 'builder', 'claude-opus-5-5', 'I-1', 100), ('b2', 'builder', 'claude-opus-5-5', 'i-2', 500),
                                             ('b3', 'builder', 'claude-opus-5-5', 'I-3', 900), ('b4', 'builder', 'claude-opus-5-5', 'I-4', 900),
                                             ('b5', 'builder', 'claude-opus-5-5', 'I-2', 0)):  # a builder relaunch is no gate round
        ws.record(root, 'seat.started', {'role': role, 'agent': agent, 'model': model, 'effort': 'high', 'item': item})
        ws.record(root, 'seat.stopped', {'role': role, 'agent': agent, 'tokens': tokens})
    text = report.day(root)
    assert '- fix rounds per item: 1.0 over 1 gated items' in text
    assert '- tokens per merged item: 400 over 2 items' in text
    assert 'fix rounds per item, ' not in text  # never per model group


def test_no_gate_launch_and_no_merged_item_read_unmeasured(root, fake):
    ws.record(root, 'seat.started', {'role': 'builder', 'agent': 'b1', 'item': 'I-1'})
    text = report.day(root)
    assert '- fix rounds per item: unmeasured' in text and '- tokens per merged item: unmeasured' in text
    assert '- departures from the model table: 0 with a Model reason: line, 0 without, over 0 departures (1 launches unmeasured)' in text


def test_the_report_counts_seat_feedback_by_role_and_sign_and_lists_the_costs(root, fake):
    ws.record(root, 'seat.stopped', {'role': 'builder', 'feedback': ['sentinel-goal -: finding 1 restated the promise',
                                                                   'planner -: the brief named the wrong file']})
    ws.record(root, 'seat.stopped', {'role': 'sentinel-quality', 'feedback': ['builder +: the PR named its red run']})
    ws.record(root, 'seat.stopped', {'role': 'lead', 'feedback': ['planner -: no tier']})
    text = report.day(root)
    assert 'Feedback: planner - 2, sentinel-goal - 1, builder + 1.' in text
    assert '- builder (?) on sentinel-goal -: finding 1 restated the promise' in text
    assert '- lead (?) on planner -: no tier' in text and 'on builder +' not in text


def test_the_report_says_feedback_none_when_no_seat_gave_any(root, fake):
    ws.record(root, 'seat.stopped', {'role': 'builder', 'tokens': 3})
    assert 'Feedback: none.' in report.day(root)


def test_the_report_lists_at_most_ten_costs_and_counts_an_unnamed_line(root, fake):
    ws.record(root, 'seat.stopped', {'role': 'builder', 'feedback': [f'lead -: cost {n}' for n in range(11)] + ['the brief was fine']})
    text = report.day(root)
    assert 'Feedback: lead - 11, unnamed 1.' in text and '- builder (?) on lead -: cost 9' in text and 'cost 10' not in text


def test_a_seat_that_stops_twice_with_the_same_feedback_counts_once(root, fake):
    for _ in range(2):
        ws.record(root, 'seat.stopped', {'role': 'sentinel-quality', 'agent': 'q1', 'session': 's1', 'feedback': ['builder -: no red run']})
    ws.record(root, 'seat.stopped', {'role': 'sentinel-arch', 'agent': 'r1', 'session': 's1', 'feedback': ['builder -: no red run']})
    text = report.day(root)
    assert 'Feedback: builder - 2.' in text and text.count('- sentinel-quality (q1) on builder -: no red run') == 1
    assert '- sentinel-arch (r1) on builder -: no red run' in text


def test_feedback_is_deduplicated_within_each_host(root, fake, monkeypatch):
    for marker in ('CLAUDE_CODE_SESSION_ID', 'CODEX_THREAD_ID', 'OPENCODE_SESSION_ID'):
        with monkeypatch.context() as env:
            env.setenv(marker, 'same')
            ws.record(root, 'seat.stopped', {'role': 'lead', 'agent': 'a', 'session': 'same', 'feedback': ['builder -: missing test']})
    assert 'Feedback: builder - 3.' in report.day(root)


def test_feedback_uses_planner_session(root, fake):
    for session in ('one', 'two'):
        with ws.calling(('claude', session)):
            ws.record(root, 'seat.stopped', {'role': 'lead', 'agent': 'a', 'session': 'other', 'feedback': ['builder -: missing test']})
    assert 'Feedback: builder - 2.' in report.day(root)
