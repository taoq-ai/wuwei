"""gh-ask-out: with allow = ["owner-on-github"], owner questions go to GitHub through wuwei ask and their item parks."""

import json
import re
import threading
import time

import pytest

from conftest import HEAD, footer, make_pr, write_plan
from wuwei import __main__ as cli
from wuwei import board, gh, guards, hook, plan, ws


@pytest.fixture
def posted(root, fake, monkeypatch):
    """Issue and comment writes answered as GitHub's REST API would; every other call goes to the fake. posted.fail = True
    plays a comment GitHub refuses (a 502)."""
    out = Posted()

    def run(args, timeout=30):
        if args[0] == 'api' and re.fullmatch(r'repos/[^/]+/[^/]+/issues(/[0-9]+/comments)?', args[1]):
            if out.fail and args[1].endswith('/comments'):
                raise gh.GhError('HTTP 502: Bad Gateway')
            out.append((args[1], {args[i + 1].split('=', 1)[0]: args[i + 1].split('=', 1)[1] for i in range(2, len(args) - 1) if args[i] == '-f'}))
            return {'number': 900 + len(out), 'html_url': f'https://github.com/{args[1]}#c{len(out)}'}
        if args[:2] == ['issue', 'pin']:
            out.append(('pin', args[2]))
            return ''
        return fake(args, timeout)
    monkeypatch.setattr(gh, 'run', run)
    monkeypatch.chdir(root)
    monkeypatch.setenv('WUWEI_OWNER', 'the-owner')
    ws.set_config(root, 'allow', 'owner-on-github')
    write_plan(root, [{'id': 'A', 'title': 'a', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'standard', 'approved': True},
                      {'id': 'B', 'title': 'port other/lib#12 fix (#77)', 'promise': 'same as acme/app#13', 'goal': 'G-1', 'repo': 'acme/app',
                       'tier': 'standard', 'approved': True},
                      {'id': '77', 'title': 'c', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'standard', 'approved': True},
                      {'id': 'D', 'title': 'd', 'issue': 88, 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'standard', 'approved': True},
                      {'id': 'E', 'title': 'e', 'goal': 'G-1', 'repo': 'other/lib', 'tier': 'standard', 'approved': True}])
    return out


class Posted(list):
    fail = False


def ask(*words):
    return cli.main(['ask', *words])


def test_a_scope_question_goes_on_the_items_pr_and_parks_it(root, fake, posted, capsys):
    fake.prs['42'] = make_pr(body=footer('A'))
    assert ask('A', ' scope: also cover B? Recommend Approve. ', '--option', 'Approve', '--option', 'Change', '--recommend', 'Approve') == 0
    [(path, fields)] = posted
    row = ws.rows(root, 'ask.posted')[-1]['data']
    assert path == 'repos/acme/app/issues/42/comments'
    assert all(t in fields['body'] for t in ('@the-owner', 'scope:', row['id'], f'`Approve {row["id"]}`', f'`Change {row["id"]}`', 'Recommendation: Approve'))
    url = 'https://github.com/repos/acme/app/issues/42/comments#c1'
    assert row == {'id': row['id'], 'class': 'scope:', 'question': 'scope: also cover B? Recommend Approve.', 'labels': ['Approve', 'Change'],
                   'recommend': 'Approve', 'url': url, 'repo': 'acme/app', 'item': 'A'}  # the question is ours: gh-ask-in never reads it back from GitHub
    assert plan.find(root, 'A')['status'] == 'parked' and plan.find(root, 'A')['reason'] == f'owner: scope: {url}'
    assert plan.find(root, 'B').get('status', 'open') == 'open' and url in capsys.readouterr().out  # B starts in the same turn
    plan.mark(root, 'D', 'parked', 'waits on a date')
    shown = {r['item']: r for r in board.compute(root)}
    assert shown['A']['gaps'][0] == {'text': f'waiting on owner: scope: {url}', 'actionable': False, 'owner': True, 'kind': 'safety'}
    assert 'D' not in shown  # parked for another reason: off the board, as before


def test_an_exception_question_is_kept_whole_in_the_ledger(root, fake, posted):
    question = f'exception: acme/app#42 at {HEAD[:7]}: no test in the diff. Accept?'
    assert ask('A', question, '--option', 'Accept', '--option', 'Fix', '--recommend', 'Fix') == 0
    assert ws.rows(root, 'ask.posted')[-1]['data']['question'] == question


@pytest.mark.parametrize('item, where', [('77', 'repos/acme/app/issues/77/comments'), ('D', 'repos/acme/app/issues/88/comments'),
                                         ('B', 'repos/acme/app/issues')])  # B names #77, acme/app#13 and other/lib#12 in prose: none counts
def test_without_a_pr_the_question_goes_on_the_items_own_issue_else_the_workspace_issue(root, posted, item, where):
    assert ask(item, 'goal: move it to G-2? Recommend Yes.', '--option', 'Yes', '--option', 'No', '--recommend', 'Yes') == 0
    assert posted[0][0] == where


def test_a_plan_question_goes_to_one_pinned_workspace_issue_created_once(root, posted):
    for question in ('plan: approve this plan? 2 items', 'goal: G-1 met? 3 of 3 merged.'):
        assert ask(question, '--option', 'Approve', '--option', 'Change', '--recommend', 'Approve') == 0
    assert [p for p, _ in posted] == ['repos/acme/app/issues', 'pin', 'repos/acme/app/issues/901/comments', 'repos/acme/app/issues/901/comments']
    assert [r['data'] for r in ws.rows(root, 'ask.pinned')] == [{'repo': 'acme/app', 'issue': 901}]


def test_a_comment_refused_after_the_issue_is_made_never_makes_a_second_issue(root, posted):
    posted.fail = True
    assert ask('plan: approve this plan? 2 items', '--option', 'Approve', '--recommend', 'Approve') == 2
    assert not ws.rows(root, 'ask.posted') and ws.rows(root, 'ask.pinned')[-1]['data']['issue'] == 901
    posted.fail = False
    assert ask('plan: approve this plan? 2 items', '--option', 'Approve', '--recommend', 'Approve') == 0
    assert [p for p, _ in posted] == ['repos/acme/app/issues', 'pin', 'repos/acme/app/issues/901/comments']


def test_the_workspace_issue_of_one_repository_is_never_reused_for_another(root, posted):
    assert ask('plan: approve this plan? 2 items', '--option', 'Approve', '--recommend', 'Approve') == 0
    assert ask('E', 'scope: widen E? Recommend Yes.', '--option', 'Yes', '--recommend', 'Yes') == 0
    assert [p for p, _ in posted if p != 'pin'] == ['repos/acme/app/issues', 'repos/acme/app/issues/901/comments',
                                                    'repos/other/lib/issues', 'repos/other/lib/issues/904/comments']


def test_a_one_way_question_asks_for_an_approving_review_at_the_head(root, fake, posted, capsys):
    assert ask('A', 'one-way: drop the v1 API? Recommend Approve.', '--recommend', 'Approve') == 2  # no PR: nowhere to approve
    assert "approving review at the head of the item's open PR, and A has none" in capsys.readouterr().err and not posted
    fake.prs['42'] = make_pr(body=footer('A'))
    assert ask('A', 'one-way: drop the v1 API? Recommend Approve.', '--recommend', 'Approve') == 0
    assert f'approve this PR at {HEAD}' in posted[-1][1]['body'] and ws.rows(root, 'ask.posted')[-1]['data']['head'] == HEAD


@pytest.mark.parametrize('words', [['A', 'Should I continue?', '--option', 'Y', '--recommend', 'Y'],  # no class
                                   ['A', 'scope: x?', '--recommend', 'Y'],  # no labels
                                   ['A', 'scope: x?', '--option', 'Y', '--recommend', 'Z'],  # recommends no label
                                   ['Q', 'scope: x?', '--option', 'Y', '--recommend', 'Y'],  # no such item
                                   ['A', 'scope: ghp_' + 'a' * 36, '--option', 'Y', '--recommend', 'Y']])  # a secret
def test_a_malformed_ask_posts_nothing_and_parks_nothing(root, posted, words):
    assert ask(*words) == 2 and not posted and plan.find(root, 'A').get('status', 'open') == 'open'


def test_without_the_allow_entry_or_an_owner_login_ask_posts_nothing(root, posted, monkeypatch):
    ws.set_config(root, 'allow', '')
    assert ask('A', 'scope: x?', '--option', 'Y', '--recommend', 'Y') == 2
    ws.set_config(root, 'allow', 'owner-on-github')
    monkeypatch.delenv('WUWEI_OWNER')
    assert ask('A', 'scope: x?', '--option', 'Y', '--recommend', 'Y') == 2 and not posted


def ask_tool(question):
    return {'tool_name': 'AskUserQuestion', 'cwd': '/w', 'session_id': 's1',
            'tool_input': {'questions': [{'question': question, 'header': 'h', 'options': [], 'multiSelect': False}]}}


@pytest.mark.parametrize('question', ['scope: widen I-1? Recommend yes.', 'one-way: drop v1?', 'plan: approve this plan?',
                                      'goal: G-1 met? 3 of 3.', 'owner review: acme/app#4 at aaaaaaa. Merge?'])
def test_with_the_entry_every_owner_question_is_refused_naming_wuwei_ask(root, question):
    assert guards.pre_tool(root, ask_tool(question)) is None
    ws.set_config(root, 'allow', 'owner-on-github')
    decision = guards.pre_tool(root, ask_tool(question))
    assert decision['decision'] == 'deny' and 'wuwei ask' in decision['reason']


@pytest.mark.parametrize('command', ['tofu apply', 'terraform destroy', 'kubectl apply -f x.yaml', 'helm upgrade app ./c'])
def test_with_the_entry_infrastructure_is_refused_as_an_owner_run_step(root, command):
    payload = {'tool_name': 'Bash', 'tool_input': {'command': command}, 'cwd': '/repo', 'session_id': 's1'}
    assert guards.pre_tool(root, payload)['decision'] == 'ask'
    ws.set_config(root, 'allow', 'owner-on-github')
    decision = guards.pre_tool(root, payload)
    assert decision['decision'] == 'deny' and 'owner-run' in decision['reason'] and 'wuwei plan park' in decision['reason']


def test_the_goal_met_line_names_the_github_route_with_the_entry(root, monkeypatch, capsys):
    import datetime
    monkeypatch.chdir(root)
    day = (ws.now() - datetime.timedelta(days=1)).date().isoformat()
    (root / ws.DIR / 'goals.md').write_text(f'# Goals\n\n## G-1\nOutcome: o\nMeasure: m\nDate: {day}\n')
    assert cli.main(['plan', 'pass']) == 0 and "ask the owner 'goal: G-1 met?" in capsys.readouterr().out
    ws.set_config(root, 'allow', 'owner-on-github')
    assert cli.main(['plan', 'pass']) == 0 and 'wuwei ask "goal: G-1 met? <evidence>"' in capsys.readouterr().out


def test_with_the_entry_a_question_the_guard_cannot_read_is_still_refused(root, monkeypatch):
    def broken(root):
        raise OSError('ledger unreadable')
    monkeypatch.setattr(ws, 'answers', broken)
    with pytest.raises(OSError):  # without the entry the hook fails open, as before
        guards.pre_tool(root, ask_tool('scope: widen I-1?'))
    ws.set_config(root, 'allow', 'owner-on-github')
    decision = guards.pre_tool(root, ask_tool('scope: widen I-1?'))
    assert decision['decision'] == 'deny' and 'wuwei ask' in decision['reason']


def test_a_seat_running_wuwei_ask_is_told_so(root):
    payload = {'tool_name': 'Bash', 'tool_input': {'command': 'wuwei ask plan: --recommend Y'}, 'cwd': '/repo', 'session_id': 's1', 'agent_type': 'wuwei:builder'}
    decision = guards.pre_tool(root, payload)
    assert decision['decision'] == 'deny' and 'wuwei ask' in decision['reason']


PLAN_Q = ('plan: approve this plan? 2 items', '--option', 'Approve', '--option', 'Change', '--recommend', 'Approve')


def test_an_item_less_question_with_repo_lands_there_whatever_the_order_of_repos(root, posted, capsys):
    ws.set_config(root, 'repos', 'acme/app, other/lib')
    assert ask(*PLAN_Q, '--repo', 'other/lib') == 0
    assert [p for p, _ in posted if p != 'pin'] == ['repos/other/lib/issues', 'repos/other/lib/issues/901/comments']
    assert ws.rows(root, 'ask.posted')[-1]['data']['repo'] == 'other/lib'
    assert ask(*PLAN_Q, '--repo', 'stranger/app') == 2 and 'stranger/app' in capsys.readouterr().err  # never an unconfigured repository
    assert len(posted) == 3


def test_without_key_or_repo_ask_posts_and_prints_as_before(root, posted, capsys):
    ws.set_config(root, 'repos', 'acme/app, other/lib')
    assert ask(*PLAN_Q) == 0 and ask(*PLAN_Q) == 0  # no key: each call posts, on the first repository
    assert [p for p, _ in posted if p != 'pin'] == ['repos/acme/app/issues', 'repos/acme/app/issues/901/comments', 'repos/acme/app/issues/901/comments']
    first, second = [r['data'] for r in ws.rows(root, 'ask.posted')]
    assert 'key' not in first and capsys.readouterr().out.splitlines() == [f'posted plan: question {d["id"]} at {d["url"]}' for d in (first, second)]


def test_a_key_posts_once_and_a_second_call_prints_the_first_url(root, posted, capsys):
    assert ask(*PLAN_Q, '--key', 'tool:digest:2026-12-07') == 0
    url = ws.rows(root, 'ask.posted')[-1]['data']['url']
    assert ask(*PLAN_Q, '--key', 'tool:digest:2026-12-07') == 0
    assert len([p for p, _ in posted if p.endswith('/comments')]) == 1 and len(ws.rows(root, 'ask.posted')) == 1
    out = capsys.readouterr().out.splitlines()
    assert url in out[0] and out[1] == f'already asked tool:digest:2026-12-07 at {url}; nothing posted'
    assert ask(*PLAN_Q, '--key', 'other') == 0 and len(ws.rows(root, 'ask.posted')) == 2
    assert ask(*PLAN_Q, '--key', ' ') == 2 and len(ws.rows(root, 'ask.posted')) == 2  # a blank key never posts unkeyed


def test_two_concurrent_calls_with_one_key_post_exactly_once_and_both_print_its_url(root, posted, monkeypatch, capsys):
    slow = gh.run
    monkeypatch.setattr(gh, 'run', lambda args, timeout=30: (time.sleep(0.2), slow(args, timeout))[1])  # widen the check-then-post window
    codes = []
    threads = [threading.Thread(target=lambda: codes.append(ask(*PLAN_Q, '--key', 'k'))) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    [row] = ws.rows(root, 'ask.posted')
    assert codes == [0, 0] and len([p for p, _ in posted if p.endswith('/comments')]) == 1
    assert [row['data']['url'] in line for line in capsys.readouterr().out.splitlines()] == [True, True]


def test_answers_prints_each_item_less_question_with_the_owners_answer_or_none(root, fake, posted, capsys):
    fake.prs['42'] = make_pr(body=footer('A'))
    assert ask('A', 'scope: also cover B?', '--option', 'Yes', '--recommend', 'Yes') == 0  # an item's question: not listed
    assert ask(*PLAN_Q, '--key', 'k1') == 0 and ask('goal: G-1 met? 3 of 3.', '--option', 'Met', '--option', 'Not met', '--recommend', 'Met') == 0
    d, e = [r['data'] for r in ws.rows(root, 'ask.posted') if 'item' not in r['data']]
    hook._answers(root, {'id': d['id'], 'questions': [d['question']], 'answers': {d['question']: 'Change'}, 'url': 'https://x/c9', 'author': 'the-owner'})
    answered = ws.rows(root, 'prompt')[-1]['ts']  # the row wuwei watch writes for a GitHub answer (gh-ask-in)
    capsys.readouterr()
    assert cli.main(['answers', '--json']) == 0
    assert json.loads(capsys.readouterr().out) == [
        {'id': d['id'], 'key': 'k1', 'question': d['question'], 'url': d['url'], 'repo': 'acme/app', 'options': ['Approve', 'Change'],
         'recommendation': 'Approve', 'answer': {'label': 'Change', 'time': answered, 'author': 'the-owner', 'url': 'https://x/c9'}},
        {'id': e['id'], 'key': None, 'question': 'goal: G-1 met? 3 of 3.', 'url': e['url'], 'repo': 'acme/app',
         'options': ['Met', 'Not met'], 'recommendation': 'Met', 'answer': None}]
    assert cli.main(['answers', '--json', '--key', 'k1']) == 0 and [q['key'] for q in json.loads(capsys.readouterr().out)] == ['k1']
    assert cli.main(['answers']) == 0 and capsys.readouterr().out.splitlines() == [f'k1 Change {d["url"]}', f'{e["id"]} none {e["url"]}']


def test_credit_in_question_never_posts(fake, posted, capsys):
    fake.prs['42'] = make_pr(body=footer('A'))
    assert ask('A', 'scope: expand?\nGenerated with Codex', '--option', 'Yes', '--option', 'No', '--recommend', 'Yes') == 2
    assert not posted and 'Generated with' in capsys.readouterr().err


def test_codex_ask_needs_the_owner_login_and_claude_still_needs_opt_in(root, posted, monkeypatch, capsys):
    ws.set_config(root, 'allow', '')
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'session')
    words = ('A', 'scope: x?', '--option', 'Y', '--recommend', 'Y')
    assert ask(*words) == 2 and 'owner-on-github' in capsys.readouterr().err
    monkeypatch.delenv('CLAUDE_CODE_SESSION_ID')
    monkeypatch.setenv('CODEX_THREAD_ID', 'thread')
    monkeypatch.delenv('WUWEI_OWNER')
    assert ask(*words) == 2 and not posted
    error = capsys.readouterr().err
    assert 'WUWEI_OWNER' in error and 'owner-on-github' not in error
