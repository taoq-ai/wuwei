import pytest

from conftest import HEAD, make_pr
from test_evidence import attest, standard
from wuwei import __main__ as cli, board, gh, ws


@pytest.fixture
def merges(root, fake, monkeypatch):
    monkeypatch.chdir(root)
    standard(root)
    ws.set_config(root, 'allow', 'auto-merge')
    fake.prs['42'] = make_pr()
    attest(root, 'quality')
    calls = []

    def run(args, **kwargs):
        if 'PUT' in args:
            calls.append(args)
            if len(calls) > 1:
                pytest.fail('duplicate merge')
            if fake.refusal:
                raise gh.GhError(fake.refusal)
            return {'merged': True, 'sha': 'c' * 40}
        return fake(args, **kwargs)

    fake.refusal = ''
    monkeypatch.setattr(gh, 'run', run)
    return calls


def shepherd():
    assert cli.main(['watch', '--shepherd']) == 0


def test_only_the_opted_in_pass_merges_and_records_its_head(root, merges):
    assert board.compute(root)[0]['gaps'] == []
    ws.set_config(root, 'allow', '')
    shepherd()
    assert not merges
    ws.set_config(root, 'allow', 'auto-merge')
    shepherd()
    assert merges == [['api', '-X', 'PUT', 'repos/acme/app/pulls/42/merge', '-f', 'sha=' + HEAD, '-f', 'merge_method=squash']]
    data = ws.rows(root, 'auto.merge')[0]['data']
    assert (data['pr'], data['head'], data['gates'], data['gaps']) == ('acme/app#42', HEAD, ['quality'], [])
    assert data['merged'] is True and ws.verify(root) == []


@pytest.mark.parametrize('path', ['infra/main.tf', 'cli/wuwei/verdict.py', '.claude/wuwei/cli/wuwei/hook.py',
                                  'cli/wuwei/evidence.py', 'cli/wuwei/board.py', 'charters/shepherd.md'])
def test_owner_files_wait_even_after_review(root, fake, merges, path):
    fake.prs['42'] = make_pr(files=(path,), reviews=[('owner', 'APPROVED')])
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
        fake.prs['42'] = make_pr(files=('auth.py',))
    elif hold == 'edited':
        (root / ws.rows(root, 'attest')[0]['data']['path']).write_text('edited')
    elif hold == 'ESCALATE':
        attest(root, 'security', verdict=hold)
    else:
        fake.prs['42'] = make_pr(checks='FAILURE')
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
        fake.prs['42'] = make_pr(files=('auth.py',))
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
    from conftest import verdict_text
    fake.prs['42'] = make_pr(files=('auth.py',))
    path = root / ws.DIR / 'verdicts' / 'I-1' / 'security.md'
    path.write_text(verdict_text(gate='security'))
    shepherd()
    assert not merges
