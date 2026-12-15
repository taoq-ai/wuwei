"""A PR the team raises is put in front of reviewers where the team asks for reviews (#884)."""

from conftest import make_pr, write_plan
from wuwei import __main__ as cli, board, evidence, gh, hook, ws

PLACE = 'Slack #eng-reviews'


def standards(root):
    (root / ws.DIR / 'standards.md').write_text(f'# Standards\n\nReview requests: {PLACE}\n')


def planned(root):
    write_plan(root, [{'id': 'I-1', 'title': 'c', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'status': 'open'}])


def duty(root):
    return [g for g in evidence.gaps(root, 'acme/app', 42) if g['text'].startswith('review not requested')]


def test_an_unannounced_pr_owes_a_review_request_that_shows_but_does_not_hold_the_merge(root, fake):
    standards(root)
    planned(root)
    fake.prs['42'] = make_pr()
    [found] = duty(root)
    assert PLACE in found['text'] and found['kind'] == 'duty' and found['actionable']
    assert found not in evidence.blocking(evidence.gaps(root, 'acme/app', 42))
    assert any(g['text'] == found['text'] for row in board.compute(root) for g in row['gaps'])


def test_a_send_naming_the_pr_meets_the_duty(root, fake):
    standards(root)
    planned(root)
    fake.prs['42'] = make_pr()
    hook.handle(root, 'PostToolUse', {'session_id': 's1', 'cwd': str(root), 'tool_name': 'mcp__slack__slack_send_message',
                                      'tool_input': {'channel_id': 'C1', 'text': 'Review please: https://github.com/acme/app/pull/42'},
                                      'tool_response': {'ok': True, 'ts': '1700000000.000100'}})
    assert duty(root) == []


def test_a_post_made_outside_the_session_is_recorded_with_its_link(root, fake, monkeypatch):
    standards(root)
    planned(root)
    fake.prs['42'] = make_pr()
    monkeypatch.chdir(root)
    assert cli.main(['sent', 'acme/app#42', 'https://acme.slack.com/archives/C1/p1700000000000100']) == 0
    assert duty(root) == []


def test_no_place_named_or_a_review_already_in_means_no_duty(root, fake):
    planned(root)
    fake.prs['42'] = make_pr()
    assert duty(root) == []
    standards(root)
    fake.prs['42'] = make_pr(reviews=(('alice', 'COMMENTED'),))
    assert duty(root) == []


def test_a_pr_raised_by_hand_is_adopted_by_the_board(root, fake):
    standards(root)
    fake.prs['51'] = make_pr(number=51, body='quick fix', author='owner')
    fake.prs['52'] = make_pr(number=52, body='not ours', author='someone-else')
    rows = [r for r in board.compute(root) if r['item'] == 'unplanned']
    assert [r['pr'] for r in rows] == ['acme/app#51']
    assert any(g['text'].startswith('review not requested') for g in rows[0]['gaps'])


def test_the_old_item_line_shows_on_the_full_board_only(root, fake):
    planned(root)
    fake.prs['42'] = make_pr(body='WUWEI-Item: I-1')
    old = 'PR names its item by the old WUWEI-Item line: end the body with the WUWEI footer'
    shown = lambda everything: [g['text'] for row in board.compute(root, everything) if row['item'] == 'I-1' for g in row['gaps']]  # noqa: E731
    assert old in shown(True) and old not in shown(False)


def test_an_unlinked_draft_by_the_session_login_shows_as_unplanned(root, fake):
    fake.prs['53'] = {**make_pr(number=53, body='wip', author='owner'), 'isDraft': True, 'headRefName': 'wip-thing'}
    fake.prs['54'] = {**make_pr(number=54, body='wip', author='someone-else'), 'isDraft': True, 'headRefName': 'other'}
    assert [r['pr'] for r in board.compute(root) if r['item'] == 'unplanned'] == ['acme/app#53']


def refuse(monkeypatch, fake, *reads):
    """The reads (GET /user, the GraphQL viewer query) refused, as for a GitHub App installation token (#1332)."""
    def run(args, timeout=30):
        if args[:2] == ['api', 'user'] and 'user' in reads or 'query={viewer{login}}' in args and 'viewer' in reads:
            raise gh.GhError('HTTP 403: Resource not accessible by integration')
        return fake(args, timeout)
    monkeypatch.setattr(gh, 'run', run)


def test_an_app_token_refused_get_user_reads_its_login_from_the_graphql_viewer(root, fake, monkeypatch):
    refuse(monkeypatch, fake, 'user')
    fake.viewer = 'weft-rnd[bot]'
    fake.prs['51'] = make_pr(number=51, body='quick fix', author='weft-rnd[bot]')
    assert gh.login() == 'weft-rnd[bot]'
    assert [r['pr'] for r in board.compute(root) if r['item'] == 'unplanned'] == ['acme/app#51']


def test_an_unreadable_login_adopts_nothing_and_the_board_and_idle_still_run(root, fake, monkeypatch, capsys):
    refuse(monkeypatch, fake, 'user', 'viewer')
    monkeypatch.chdir(root)
    planned(root)
    ws.write_config(root, {**ws.config(root), 'repos': ['acme/app', 'acme/lib']})
    fake.prs['42'] = make_pr(body='WUWEI-Item: I-1', reviews=(('', 'APPROVED'),))  # a ghost review never reads as the unknown owner's
    fake.prs['51'] = {**make_pr(number=51, body='quick fix', author='owner'), 'headRefName': 'fix'}
    fake.prs['52'] = {**make_pr(number=52, body='ghost', author=''), 'headRefName': 'ghost'}  # a deleted account's PR is not adopted either
    assert cli.main(['status', '--all']) == 0 and 'acme/app#42' in (out := capsys.readouterr().out)
    said = [line for line in out.splitlines() if 'adopted PRs not shown' in line]  # one line naming why, however many repositories
    assert len(said) == 1 and 'Resource not accessible by integration' in said[0] and '[waiting]' in said[0], out
    assert [r['pr'] for r in board.compute(root, True) if r.get('pr')] == ['acme/app#42']
    assert not evidence.owner_approved(root, 'acme/app', fake.prs['42'])
    assert cli.main(['idle']) == 2 and capsys.readouterr().out.startswith('unknown:')  # no planner transcript: its normal rule
    assert ws.cache_get(root, 'login', 86400) is None  # a failure is never cached as a login


def test_the_bot_login_is_never_the_owner_when_both_identity_reads_are_refused(root, fake, monkeypatch):
    refuse(monkeypatch, fake, 'user', 'viewer')
    monkeypatch.setenv('WUWEI_BOT_LOGIN', 'ci-app[bot]')  # WUWEI_OWNER unset: the bot's own approval must not count (#1344)
    fake.prs['42'] = make_pr(reviews=(('ci-app[bot]', 'APPROVED'),))
    assert evidence.owner_login(root) == '(unknown)' and not evidence.owner_approved(root, 'acme/app', fake.prs['42'])
