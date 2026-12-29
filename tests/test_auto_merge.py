from pathlib import Path

import pytest

from conftest import HEAD, make_pr, verdict_text
from test_evidence import attest, standard
from wuwei import __main__ as cli, board, gh, hook, report, upgrade, ws


@pytest.fixture
def merges(root, fake, monkeypatch):
    monkeypatch.chdir(root)
    standard(root)
    ws.set_config(root, 'allow', 'auto-merge')
    fake.prs['42'] = dict(make_pr(), mergeableState='clean')
    attest(root, 'quality')
    calls = []

    def run(args, timeout=30):
        if 'PUT' in args:
            calls.append(args)
            if len(calls) > 1:
                pytest.fail('duplicate merge')
            if fake.refusal:
                raise gh.GhError(fake.refusal)
            return fake.result
        return fake(args, timeout)

    fake.result = {'merged': True, 'sha': 'c' * 40}
    fake.refusal = ''
    monkeypatch.setattr(gh, 'run', run)
    return calls


def shepherd():
    assert cli.main(['watch', '--shepherd']) == 0


def test_only_the_opted_in_pass_merges_and_records_its_head(root, fake, merges):
    assert board.compute(root)[0]['gaps'] == []
    ws.set_config(root, 'allow', '')
    fake.calls.clear()
    shepherd()
    assert not merges and not fake.calls
    ws.set_config(root, 'allow', 'auto-merge')
    shepherd()
    assert merges == [['api', '-X', 'PUT', 'repos/acme/app/pulls/42/merge', '-f', 'sha=' + HEAD, '-f', 'merge_method=squash']]
    data = ws.rows(root, 'auto.merge')[0]['data']
    assert (data['pr'], data['head'], data['gates'], data['gaps']) == ('acme/app#42', HEAD, ['quality'], [])
    assert data['ci'] == [dict(name='test', status='COMPLETED', conclusion='SUCCESS')]
    assert data['merged'] is True and ws.verify(root) == []


@pytest.mark.parametrize('path', [
    'infra/main.tf', 'cli/wuwei/verdict.py', '.claude/wuwei/cli/wuwei/hook.py',
    'cli/wuwei/evidence.py', 'cli/wuwei/board.py', 'charters/shepherd.md', 'bin/wuwei.cmd', '.claude/settings.json',
    'charters/_common.md', '.claude/wuwei/charters/_pr.md', 'charters/sentinel-security.md',
    'agents/sentinel-security.md', 'skills/wuwei-rules/SKILL.md', 'cli/wuwei/upgrade.py',
    'packages/tools/cli/wuwei/verdict.py'])
def test_owner_files_wait_even_after_review(root, fake, merges, path):
    fake.prs['42'] = dict(make_pr(files=(path, 'tests/test_app.py'), reviews=[('owner', 'APPROVED')]), mergeableState='clean')
    for gate in ('arch', 'security'):
        attest(root, gate)
    assert any(g['owner'] and path in g['text'] for g in board.compute(root)[0]['gaps'])
    shepherd()
    assert not merges


@pytest.mark.parametrize('hold', ['draft', 'security', 'edited', 'ESCALATE', 'red'])
def test_fresh_evidence_holds(root, fake, merges, hold):
    board.compute(root)
    if hold == 'draft':
        fake.prs['42']['isDraft'] = True
    elif hold == 'security':
        fake.prs['42'] = dict(make_pr(files=('auth.py', 'tests/test_auth.py')), mergeableState='clean')
    elif hold == 'edited':
        (root / ws.rows(root, 'attest')[0]['data']['path']).write_text('edited')
    elif hold == 'ESCALATE':
        attest(root, 'security', verdict=hold)
    else:
        fake.prs['42'] = dict(make_pr(checks='FAILURE'), mergeableState='clean')
    shepherd()
    assert not merges


def test_refusal_stays_with_owner(root, fake, merges):
    fake.refusal = 'review required'
    shepherd()
    shepherd()
    assert len(merges) == 1
    assert ws.rows(root, 'auto.merge')[0]['data']['reason'] == fake.refusal
    assert any(g['owner'] and fake.refusal in g['text'] for g in board.compute(root)[0]['gaps'])


def test_budget_held_even_with_every_gate_until_rate_falls(root, fake, merges):
    for gate in ('security', 'arch', 'goal'):
        attest(root, gate)
    for n in range(7):
        fake.prs[str(n)] = dict(make_pr(number=n, state='MERGED'), mergedAt=ws.now().isoformat(),
                                 title='revert bad change' if not n else 'change')
        if n == 5:
            shepherd()
            assert not merges
    shepherd()
    assert len(merges) == 1


def test_rename_out_of_an_owner_path_still_waits(root, fake, merges):
    fake.prs['42']['files'][0]['previous_filename'] = 'infra/private.tf'
    assert any(g['owner'] and 'infra/private.tf' in g['text'] for g in board.compute(root)[0]['gaps'])
    shepherd()
    assert not merges


@pytest.mark.parametrize('hold', ['blocked', 'skipped', 'incomplete', 'exception', 'unreadable'])
def test_unattended_merge_cannot_borrow_a_bypass(root, fake, merges, hold):
    if hold == 'blocked':
        ws.set_config(root, 'allow', 'auto-merge, admin-merge')
        fake.prs['42']['mergeableState'] = 'blocked'
    elif hold == 'exception':
        fake.prs['42'] = dict(make_pr(files=('auth.py', 'tests/test_auth.py')), mergeableState='clean')
        ws.record(root, 'ruling', {'kind': 'exception', 'approved': True, 'head': HEAD, 'pr': 'acme/app#42', 'gap': 'security'})
    elif hold == 'unreadable':
        fake.deployments = None
    else:
        fake.prs['42']['statusCheckRollup'].append({'name': 'sentinel-security', 'status': 'COMPLETED',
                                                   'conclusion': 'SKIPPED' if hold == 'skipped' else None})
    shepherd()
    assert not merges


@pytest.mark.parametrize('count,failures,expected', [(13, 2, 0), (20, 3, 1)])
def test_budget_uses_exact_rate(root, fake, merges, count, failures, expected):
    for gate in ('security', 'arch', 'goal'):
        attest(root, gate)
    for n in range(count):
        fake.prs[str(n)] = dict(make_pr(number=n, state='MERGED'), mergedAt=ws.now().isoformat(),
                                 title='revert bad change' if n < failures else 'change')
    shepherd()
    assert len(merges) == expected


def test_a_partial_file_list_cannot_clear_the_owner_check(fake, merges, monkeypatch):
    rest = fake.rest
    monkeypatch.setattr(fake, 'rest', lambda pr: dict(rest(pr), changed_files=len(pr['files']) + 1))
    shepherd()
    assert not merges


def test_a_file_without_an_attestation_cannot_complete_security(root, fake, merges):
    fake.prs['42'] = dict(make_pr(files=('auth.py', 'tests/test_auth.py')), mergeableState='clean')
    path = root / ws.DIR / 'verdicts' / 'I-1' / 'security.md'
    path.write_text(verdict_text(gate='security'))
    shepherd()
    assert not merges


def held(root, merges, capsys, reason):
    capsys.readouterr()
    assert cli.main(['evidence', 'acme/app#42']) == 1
    assert reason in capsys.readouterr().out
    assert any(reason in g['text'] for row in board.compute(root) if row['pr'] == 'acme/app#42' for g in row['gaps'])
    shepherd()
    assert reason in capsys.readouterr().out and not merges


@pytest.mark.parametrize('decision', ['FIX', 'ESCALATE', 'unattested', 'misfiled'])
def test_second_verdict_cannot_disappear(root, merges, capsys, decision):
    if decision in ('unattested', 'misfiled'):
        path = root / ws.DIR / 'verdicts' / ('I-1' if decision == 'unattested' else '') / 'second.md'
        path.write_text(verdict_text(verdict='ESCALATE'))
    else:
        attest(root, 'quality', verdict=decision, name='second.md').unlink()
    held(root, merges, capsys, 'second.md')


@pytest.mark.parametrize('source', ['import', 'missing Trust', 'exception'])
def test_security_requires_a_complete_pass(root, fake, merges, capsys, source):
    fake.prs['42'] = dict(make_pr(files=('auth.py', 'tests/test_auth.py')), mergeableState='clean')
    if source == 'import':
        path = root / ws.DIR / 'days/2026-01-01/decisions/gate-security-I-1.md'
        path.parent.mkdir(parents=True)
        path.write_text(f'Verdict: PASS\nHead: {HEAD}\n')
        assert upgrade.verdicts(root)
    elif source == 'missing Trust':
        attest(root, 'security', trust=None)
    else:
        ws.record(root, 'ruling', {'kind': 'exception', 'approved': True, 'head': HEAD, 'pr': 'acme/app#42', 'gap': 'security'})
    held(root, merges, capsys, 'security')


def test_requirements_refreshed_after_board_read(root, fake, merges, capsys):
    ws.set_config(root, 'allow', '')
    assert not board.compute(root)[0]['gaps']
    ws.set_config(root, 'allow', 'auto-merge')
    fake.protection['main'] = ['security']
    held(root, merges, capsys, 'security')


@pytest.mark.parametrize('last', ['pending', 'unread', 'duplicate'])
def test_every_check_page_counts(root, merges, monkeypatch, capsys, last):
    run = gh.run

    def pages(args, **kwargs):
        if '/check-runs?' not in args[1]:
            return run(args, **kwargs)
        if 'page=2' in args[1]:
            rows = [] if last == 'unread' else [dict(name='security', status='in_progress', id=1)]
        else:
            rows = [dict(name=str(i), status='completed', conclusion='success', id=i+2) for i in range(100)]
            if last == 'duplicate':
                rows[0]['name'] = 'security'
        return dict(check_runs=rows, total_count=101)

    monkeypatch.setattr(gh, 'run', pages)
    held(root, merges, capsys, 'unreadable' if last == 'unread' else 'CI running')


def test_full_deployment_window(root, fake, merges, capsys):
    for gate in ('security', 'arch', 'goal'):
        attest(root, gate)
    for n in range(6):
        fake.prs[str(n)] = dict(make_pr(number=n, state='MERGED'), mergedAt=ws.now().isoformat())
    for i in range(101):
        fake.deployments.append(dict(id=i, environment='production', created_at=ws.now().isoformat()))
        fake.statuses[str(i)] = ['success' if i else 'failure']
    held(root, merges, capsys, '15%')


def test_planner_runs_the_pass_through_the_hook(root, merges):
    command = 'wuwei watch --shepherd'
    payload = dict(tool_name='Bash', tool_input=dict(command=command), cwd=str(root), session_id='planner')
    seat = dict(payload, agent_type='wuwei:shepherd', agent_id='s')
    assert hook.handle(root, 'PreToolUse', seat)['hookSpecificOutput']['permissionDecision'] == 'deny'
    assert hook.handle(root, 'PreToolUse', payload) is None
    shepherd()
    assert len(merges) == 1
    assert 'planner session' in (ws.PLUGIN / 'charters/shepherd.md').read_text().split('## Merge')[1]
    for file in ('skills/wuwei-watch/SKILL.md', 'skills/wuwei-rules/SKILL.md', 'docs/design.md'):
        assert command in (Path(__file__).parents[1] / file).read_text()


@pytest.mark.parametrize('response', [None, {'merged': 'true'}, {'merged': False}])
def test_unconfirmed_merge_is_never_reported(root, fake, merges, capsys, response):
    fake.result = response
    shepherd()
    assert len(merges) == 1 and not ws.rows(root, 'merge.checked')
    assert 'merged at' not in capsys.readouterr().out


def test_confirmed_merge_keeps_process_notes(root, fake, merges, capsys):
    fake.prs['42'] = dict(make_pr(lines=260), mergeableState='clean')
    attest(root, 'arch')
    shepherd()
    assert 'merged at ' + HEAD in capsys.readouterr().out
    fake.prs['42'].update(state='MERGED', mergedAt=ws.now().isoformat())
    result = report.day(root)
    assert 'merged through WUWEI' in result and '520 changed lines' in result


@pytest.mark.parametrize('mode', ['unknown', 'closed', 'draft', 'count', 'status', 'checks', 'rate', 'missing date', 'missing environment'])
def test_unknown_or_ineligible_has_a_board_reason(root, fake, merges, monkeypatch, capsys, mode):
    if mode == 'unknown':
        fake.prs['42']['mergeableState'] = 'unknown'
    elif mode == 'draft':
        fake.prs['42']['isDraft'] = True
    elif mode == 'checks':
        fake.checks = gh.GhError('HTTP 403')
    elif mode == 'rate':
        fake.deployments = [dict(id=1, environment='production', created_at=ws.now().isoformat())]
        fake.statuses['1'] = []
    elif mode.startswith('missing'):
        d = dict(id=1, environment='production', created_at=ws.now().isoformat())
        del d['created_at' if mode == 'missing date' else 'environment']
        fake.deployments = [d]
    elif mode == 'status':
        fake.prs['42']['statusCheckRollup'][0]['conclusion'] = None
    else:
        board.compute(root)
        rest = fake.rest
        monkeypatch.setattr(fake, 'rest', lambda pr: dict(rest(pr), **({'state': 'closed'} if mode == 'closed' else {'changed_files': None})))
    held(root, merges, capsys, {'unknown': 'unknown', 'closed': 'CLOSED', 'draft': 'draft=True',
                                'count': 'complete file list', 'status': 'CI failing'}.get(mode, 'unreadable'))


def test_separate_watch_modes(merges):
    assert cli.main(['watch', '--shepherd', '--extend', '1h']) != 0
    assert not merges


def test_record_and_replay_hold_skipped_security(root, fake, merges, capsys, tmp_path, monkeypatch):
    import json
    from test_replay import replay_case
    fake.prs['42']['statusCheckRollup'].append(dict(name='sentinel-security', status='COMPLETED', conclusion='SKIPPED'))
    command = ['evidence', 'acme/app#42']
    assert cli.main([*command, '--json']) == 1
    live = json.loads(capsys.readouterr().out)
    assert 'CI failing' in live[0]['text']
    case = tmp_path / 'case'
    assert cli.main([*command, '--record', str(case)]) == 1
    found, saved = replay_case(case, tmp_path / 'scratch', monkeypatch)
    assert found == saved == live


def test_pending_commit_status_on_page_two(root, fake, merges, capsys):
    statuses = fake.prs['42']['statusCheckRollup']
    statuses.extend(dict(context=str(i), state='SUCCESS') for i in range(100))
    statuses.append(dict(context='security', state='PENDING'))
    held(root, merges, capsys, 'CI failing: security')


@pytest.mark.parametrize('bad', [None, '', '1999-02-30T00:00:00Z'])
def test_unreadable_revert_date(root, fake, merges, monkeypatch, capsys, bad):
    rest = fake.rest

    def closed(pr):
        row = rest(pr)
        if pr['number'] == 0:
            if bad is None:
                del row['merged_at']
            else:
                row['merged_at'] = bad
        return row

    for n in range(6):
        fake.prs[str(n)] = dict(make_pr(number=n, state='MERGED'), mergedAt=ws.now().isoformat(),
                                 title='revert bad change' if not n else 'change')
    monkeypatch.setattr(fake, 'rest', closed)
    assert cli.main(['evidence', 'acme/app#42']) == 1
    assert 'unreadable' in capsys.readouterr().out
    shepherd()
    assert not merges


@pytest.mark.parametrize('position,bad', [(99, ''), (99, '1999-02-30T00:00:00Z'), (100, '')])
def test_invalid_deployment_date_holds(root, fake, merges, capsys, position, bad):
    for n in range(6):
        fake.prs[str(n)] = dict(make_pr(number=n, state='MERGED'), mergedAt=ws.now().isoformat())
    for i in range(101):
        fake.deployments.append(dict(id=i, environment='production', created_at=bad if i == position else ws.now().isoformat()))
        fake.statuses[str(i)] = ['failure' if i == 100 else 'success']
    held(root, merges, capsys, 'unreadable')


def test_status_survives_missing_deployment_date(root, fake, merges, capsys):
    ws.set_config(root, 'allow', '')
    fake.deployments = [dict(id=1, environment='production')]
    assert cli.main(['status']) == 0
    assert 'I-1' in capsys.readouterr().out


def test_closed_without_merge_is_not_a_missing_date(fake, merges):
    fake.prs['8'] = make_pr(number=8, state='CLOSED')
    shepherd()
    assert len(merges) == 1


def test_merge_at_the_window_boundary_counts(fake):
    cutoff = '2026-01-01T00:00:00Z'
    fake.prs['8'] = dict(make_pr(number=8, state='MERGED'), mergedAt=cutoff)
    assert [pr['number'] for pr in gh.merged_prs('acme/app', cutoff)] == [8]


@pytest.mark.parametrize('head,count', [(HEAD[:7], 2), (HEAD, 0), (HEAD, 3000)])
def test_requires_full_head_and_bounded_file_list(root, fake, merges, monkeypatch, capsys, head, count):
    pr = gh.pr('acme/app', 42, strict=True)
    pr.update(headRefOid=head, changedFiles=count, files=pr['files'] * (count // 2))
    monkeypatch.setattr(gh, 'pr', lambda *args: pr)
    held(root, merges, capsys, 'complete file list')


@pytest.mark.parametrize('pr,head', [('acme/app#43', HEAD), ('acme/app#42', 'b' * 40)])
def test_refusal_only_holds_one_pr_and_head(root, merges, pr, head):
    ws.record(root, 'auto.merge', dict(pr=pr, head=head, merged=False, reason='review required'))
    shepherd()
    assert len(merges) == 1


def test_private_shepherd_only_merges_held_pr(root, merges):
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'item.added', {'id': 'I-1'})
    with ws.calling(('claude', 'b')):
        shepherd()
        assert not merges
    with ws.calling(('claude', 'a')):
        shepherd()
        assert len(merges) == 1


def test_stamp_shepherd(root, merges, stamp, capsys, monkeypatch):
    ws.record(root, 'item.added', {'id': 'I-1'})
    args = ['watch', '--shepherd']
    assert cli.main(args) == 2 and not merges and capsys.readouterr().err.count('doors are OFF') == 1
    token = stamp(*args)
    assert cli.main(args) == 0 and merges
    monkeypatch.setenv('WUWEI_CALL', token)
    assert cli.main(args) == 2 and capsys.readouterr().err.count('doors are OFF') == 1


def test_require_approval_holds_shepherd(root, merges, capsys):
    ws.set_config(root, 'allow', 'auto-merge, require-approval')
    shepherd()
    assert not merges and 'approval needed at aaaaaaa' in capsys.readouterr().out
