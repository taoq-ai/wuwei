"""Owner review on owner_paths is owed only when a gate marks the change Breaking or a widened trust path, the path is
always-review, or the change edits the owner-review rule or a verdict shape (owner-review-scope)."""
import pytest

from conftest import footer, make_pr, verdict_text, write_plan
from test_evidence import attest, texts
from wuwei import evidence, report, verdict, ws

BODY = footer() + '\nRollback: revert the PR'
CARRIED = 'owner_paths carried by the gates (arch, quality, security, goal): infra/main.tf'
OWED = 'owner review needed (owner_paths: infra/main.tf)'


def full(root, fake, files=('infra/main.tf', 'tests/test_x.py'), **gates):
    write_plan(root, [{'id': 'I-1', 'title': 'c', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'full'}])
    fake.prs['42'] = make_pr(files=files, body=BODY)
    for gate in ('arch', 'quality', 'security', 'goal'):
        if gates.get(gate, True):
            attest(root, gate, **{k: v for k, v in gates.items() if k in ('breaking', 'trust') and gate == {'breaking': 'arch', 'trust': 'security'}[k]})


def test_all_gates_with_breaking_no_and_trust_none_carry_an_owner_path(root, fake):
    full(root, fake)
    found = evidence.gaps(root, 'acme/app', 42)
    assert texts(found) == [CARRIED] and found[0]['kind'] == 'process' and not evidence.blocking(found)


def test_the_day_report_lists_a_merge_the_gates_carried_with_its_gates(root, fake):
    ws.record(root, 'merge.checked', {'pr': 'acme/app#42', 'process': [CARRIED, 'specs/x/tasks.md has no checklist items']})
    text = report.day(root)
    assert f'- acme/app#42 merged on {CARRIED}' in text
    assert '- acme/app#42 merged with process gaps: specs/x/tasks.md has no checklist items' in text


@pytest.mark.parametrize('gates, owed', [
    ({'trust': 'widened: a token now reaches the webhook host'}, f'{OWED[:-1]}; security says Trust: widened: a token now reaches the webhook host)'),
    ({'trust': 'Widened'}, f'{OWED[:-1]}; security says Trust: widened)'),
    ({'breaking': 'yes: drops the --json flag'}, f'{OWED[:-1]}; arch says Breaking: yes: drops the --json flag)'),
    ({'trust': None}, OWED), ({'trust': 'maybe'}, OWED), ({'security': False}, OWED), ({'arch': False}, OWED)])
def test_breaking_a_widened_trust_path_or_an_unmeasured_one_owes_owner_review(root, fake, gates, owed):
    full(root, fake, **gates)
    found = evidence.gaps(root, 'acme/app', 42)
    assert owed in texts(found) and next(g for g in found if g['text'] == owed)['owner']
    assert CARRIED not in texts(found)


def test_an_owner_approval_still_clears_a_widened_trust_path(root, fake):
    full(root, fake, trust='widened: x')
    fake.prs['42']['reviews'] = [{'author': {'login': 'owner'}, 'state': 'APPROVED', 'commit': fake.prs['42']['headRefOid']}]
    assert evidence.gaps(root, 'acme/app', 42) == []


@pytest.mark.parametrize('first, then, owed', [('widened: x', 'none', False), ('none', 'widened: x', True)])
def test_the_latest_security_verdict_for_this_pr_decides(root, fake, first, then, owed):
    full(root, fake, security=False)
    attest(root, 'security', trust=first, verdict='FIX', name='security-1.md')
    attest(root, 'security', trust=then, name='security-2.md')
    attest(root, 'security', trust='widened: y', pr='acme/app#7', name='security-3.md')  # another PR of the item never counts
    assert any(t.startswith('owner review needed') for t in texts(evidence.gaps(root, 'acme/app', 42))) is owed


def test_an_always_review_entry_owes_owner_review_with_clean_gates(root, fake):
    ws.write_config(root, {**ws.config(root), 'owner_paths': ['always:infra/**']})
    full(root, fake)
    assert texts(evidence.gaps(root, 'acme/app', 42)) == ['owner review needed (owner_paths always-review: infra/main.tf)']


@pytest.mark.parametrize('path, owed', [('tests/fitness/test_budget.py', True), ('tests/test_x.py', False)])
def test_a_changed_fitness_check_owes_owner_review_after_every_gate_passed(root, fake, path, owed):
    ws.write_config(root, {**ws.config(root), 'owner_paths': ['always:tests/fitness/**']})
    full(root, fake, files=('src/app.py', path))
    assert texts(evidence.gaps(root, 'acme/app', 42)) == [f'owner review needed (owner_paths always-review: {path})'] * owed


RULE = 'owner review needed (the owner-review rule or a verdict shape changed: {})'


@pytest.mark.parametrize('path, patch, owed', [
    ('cli/wuwei/verdict.py', '@@ -1 +1 @@\n-x = 1\n+x = 2', True),
    ('.claude/wuwei/cli/wuwei/verdict.py', '@@ -1 +1 @@\n-x = 1\n+x = 2', True),
    ('cli/wuwei/evidence.py', '@@ -540,1 +540,1 @@ def owner_approved(root, repo, pr):\n-    a\n+    b', True),
    ('cli/wuwei/evidence.py', '@@ -1,1 +1,1 @@\n-    owners = owned(root, files)\n+    owners = []', True),
    ('cli/wuwei/evidence.py', None, True),
    ('cli/wuwei/evidence.py', '@@ -1,1 +1,1 @@ def lines(files):\n-    return 1\n+    return 2', False),
    ('src/verdict.py', '@@ -1 +1 @@\n-x = 1\n+x = 2', False)])
def test_a_change_to_the_owner_review_rule_or_a_verdict_shape_owes_owner_review_on_any_path(root, fake, path, patch, owed):
    full(root, fake, files=(path, 'tests/test_x.py'))
    if patch is not None:
        fake.prs['42']['files'][0]['patch'] = patch
    assert (RULE.format(path) in texts(evidence.gaps(root, 'acme/app', 42))) is owed


@pytest.mark.parametrize('line, trust', [('Trust: none', ''), ('Trust: no', ''), ('Trust: widened: the hook reads a new env key', 'widened: the hook reads a new env key'),
                                         ('Trust: widened', 'widened'), ('Trust: maybe', None), ('', None)])
def test_the_parser_reads_the_trust_line_and_strict_asks_a_security_verdict_for_it(line, trust):
    text = verdict_text(gate='security', trust=None).replace('Confidence: high\n', f'Confidence: high\n{line}\n')
    parsed = verdict.parse(text, strict=True)
    assert parsed['trust'] == trust
    assert any(e.startswith('Trust:') for e in parsed['errors']) is (trust is None)
    assert verdict.parse(verdict_text(gate='quality'), strict=True)['errors'] == []  # other gates need no Trust line
