from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import HEAD, OLD, answered
from wuwei import gh, guards, hook, ws

QUESTION = f'infra: Create tag v1 in o/r at {HEAD}?'
CREATE = f'gh api -X POST repos/o/r/git/refs -f ref=refs/tags/v1 -f sha={HEAD}'


@pytest.fixture
def history(monkeypatch):
    replies = {'repos/o/r': 'release', 'repos/o/r/branches/release': OLD,
               f'repos/o/r/compare/{HEAD}...{OLD}': {'status': 'ahead', 'base_commit': {'sha': HEAD}}}

    replies[f'repos/o/r/compare/{OLD}...{OLD}'] = {'status': 'identical', 'base_commit': {'sha': OLD}}
    replies.update({key.replace('o/r', 'o/other'): value for key, value in replies.items()})

    def run(args):
        if args[1] not in replies:
            raise gh.GhError('offline')
        return replies[args[1]]

    monkeypatch.setattr(gh, 'run', run)
    return replies


def answer(root, reply='Yes', question=QUESTION):
    payload = answered(root, [question], {question: reply})
    assert guards.pre_tool(root, payload) is None
    hook.handle(root, 'PostToolUse', payload)


def judge(root, command=CREATE):
    return hook.handle(root, 'PreToolUse', {'tool_name': 'Bash', 'cwd': str(root), 'tool_input': {'command': command}})


def refused(result):
    output = result['hookSpecificOutput']
    assert output['permissionDecision'] == 'deny'
    assert 'tag' in output['permissionDecisionReason'] and 'AskUserQuestion' in output['permissionDecisionReason']
    assert 'infra:' in output['permissionDecisionReason']


def test_one_verified_answer_allows_one_caller(root, history):
    refused(judge(root))
    answer(root)
    assert ws.rows(root, 'ruling')[-1]['data']['kind'] == 'tag'
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: judge(root), range(2)))
    assert results.count(None) == 1
    refused(judge(root))


@pytest.mark.parametrize('reply', ['No', 'Yes if CI passes'])
def test_only_affirmative_answers(root, history, reply):
    answer(root, reply)
    refused(judge(root))


@pytest.mark.parametrize('command', [
    CREATE.replace('o/r', 'o/other'), CREATE.replace('v1', 'V1'), CREATE.replace(HEAD, OLD),
    CREATE.replace(HEAD, HEAD[:7]), CREATE.replace('v1', ''), CREATE + ' -f force=true',
    CREATE + ' -f ref=refs/tags/v1', CREATE + ' -X POST', CREATE + ' -f force', CREATE + ' --hostname other.test', CREATE + ' && true',
    CREATE.replace('POST', 'PATCH'), 'gh api -X DELETE repos/o/r/git/refs/tags/v1',
    f'gh api -X PATCH repos/o/r/git/refs/tags/v1 -f sha={OLD} -F force=true'])
def test_only_exact_creation_can_spend(root, history, command):
    answer(root)
    refused(judge(root, command))
    assert judge(root) is None


@pytest.mark.parametrize('status', ['behind', 'diverged', None, 'offline'])
def test_requires_readable_default_history(root, history, status):
    answer(root)
    if status == 'offline':
        history.clear()
    else:
        history[f'repos/o/r/compare/{HEAD}...{OLD}']['status'] = status
    refused(judge(root))
    assert not ws.rows(root, 'tag.used')


def test_branch_cannot_spend_tag_approval(root, history):
    answer(root)
    assert judge(root, CREATE.replace('tags', 'heads'))['hookSpecificOutput']['permissionDecision'] == 'deny'
    assert judge(root, CREATE.replace('-X POST ', '')) is None


def test_default_tip_and_replayed_answer(root, history):
    history['repos/o/r/branches/release'] = HEAD
    history[f'repos/o/r/compare/{HEAD}...{HEAD}'] = {'status': 'identical', 'base_commit': {'sha': HEAD}}
    payload = answered(root, [QUESTION], {QUESTION: 'Approve'})
    hook.handle(root, 'PostToolUse', payload)
    assert judge(root) is None
    hook.handle(root, 'PostToolUse', payload)
    refused(judge(root))


def test_unverified_answer_cannot_authorize(root, history):
    payload = answered(root, [QUESTION], {QUESTION: 'Yes'})
    payload.pop('transcript_path')
    hook.handle(root, 'PostToolUse', payload)
    refused(judge(root))


def test_unreadable_or_wrong_commit_does_not_spend(root, history):
    answer(root)
    diff = history[f'repos/o/r/compare/{HEAD}...{OLD}']
    diff['base_commit']['sha'] = OLD
    refused(judge(root))
    diff['base_commit']['sha'] = HEAD
    history['repos/o/r/branches/release'] = ''
    refused(judge(root))
    history['repos/o/r/branches/release'] = OLD
    assert judge(root) is None


def test_other_host_cannot_spend(root, history, monkeypatch):
    answer(root)
    monkeypatch.setenv('GH_HOST', 'other.test')
    refused(judge(root))
    monkeypatch.delenv('GH_HOST')
    assert judge(root) is None


def test_empty_default_branch_never_selects_a_fallback(root, history):
    answer(root)
    history['repos/o/r'] = ''
    for branch in ('', 'main', 'master'):
        history['repos/o/r/branches/' + branch] = OLD
    refused(judge(root))


@pytest.mark.parametrize('where', ['issues', 'pull'])
def test_owner_comment_cannot_authorize_tag(root, history, where):
    from wuwei import __main__ as cli
    url = f'https://github.com/o/r/{where}/1#issuecomment-2'
    cli._accept(root, {'id': 'q', 'class': 'infra:', 'question': QUESTION}, None, 'Yes', url, 'owner', '')
    assert ws.rows(root, 'prompt')[-1]['data']['url'] == url
    assert not ws.rows(root, 'ruling')
    refused(judge(root))


@pytest.mark.parametrize('tag', ['v1.2.3+build.7', 'pkg@1.2.3', '@scope/pkg@1.2.3'])
def test_release_name_matches_exactly_once(root, history, tag):
    answer(root, question=QUESTION.replace('v1', tag))
    assert ws.rows(root, 'ruling')[-1]['data']['question'] == QUESTION.replace('v1', tag)
    command = CREATE.replace('v1', tag)
    refused(judge(root, CREATE.replace('v1', tag + '0')))
    assert judge(root, command) is None
    refused(judge(root, command))


def test_unmarked_ruling_cannot_authorize_tag(root, history):
    ws.record(root, 'ruling', {'kind': 'tag', 'approved': True, 'question': QUESTION, 'answer': 'Yes'})
    refused(judge(root))
