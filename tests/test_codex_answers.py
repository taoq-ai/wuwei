"""Synthetic rollout and PostToolUse shapes from codex-cli 0.179.0."""
import json
import os
import time
from pathlib import Path

import pytest

from conftest import write_plan
from wuwei import hook, plan, view, ws

QUESTION = 'owner review: acme/app#42 at abc1234. Merge?'
OPTION = {'label': 'Approve', 'description': 'Accept the change as shown.'}


@pytest.fixture
def recorded(root):
    path = ws.SESSIONS / 'rollout-thread.jsonl'
    payload = dict(session_id='thread', turn_id='turn', tool_name='request_user_input', tool_use_id='exec-1234',
                   cwd=str(root), transcript_path=str(path), hook_event_name='PostToolUse',
                   tool_input={'questions': [dict(id='review', header='Review', question=QUESTION, options=[OPTION])]},
                   tool_response=json.dumps({'answers': {'review': {'answers': ['Approve']}}}))
    rows = [dict(type='session_meta', ordinal=0, payload={'id': 'thread'}),
            dict(type='retained_context', ordinal=677, timestamp='2026-12-01T10:00:00Z',
                 payload=dict(type='verified_answer', turn_id='turn', call_id='exec-1234', acceptance_order=77,
                              questions=[dict(question=QUESTION + '\nApprove: Accept the change as shown.', answer='Approve')]))]
    return payload, rows


def post(root, payload, rows):
    Path(payload['transcript_path']).write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8')
    return hook.handle(root, 'PostToolUse', payload)


@pytest.mark.parametrize('case, reason', [
    ('role', 'agent'), ('label type', 'payload'), ('list type', 'payload'), ('id type', 'payload'),
    ('absent', 'missing call'), ('agent', 'agent'), ('child', 'agent'), ('long missing', 'session'),
    ('duplicate label', 'question'), ('multiline', 'question'), ('valid', ''), ('object', ''), ('exact', ''), ('outside', 'sessions'), ('link', 'sessions'),
    ('directory', 'sessions'), ('special', 'sessions'), ('long', 'answer'), ('no session', 'session'), ('number', 'call'), ('payload kind', 'verified_answer'),
    ('session', 'session'), ('fork', 'session'), ('ordinal', 'session'), ('missing', 'verified_answer'),
    ('message', 'verified_answer'), ('script', 'verified_answer'), ('output', 'verified_answer'),
    ('kind', 'verified_answer'), ('call', 'verified_answer'), ('double', 'verified_answer'), ('turn', 'turn'),
    ('no turn', 'turn'), ('no call', 'call'), ('text', 'question'), ('description', 'question'),
    ('wrong label', 'question'), ('mixed option', 'question'), ('twice', 'question'), ('answer', 'answer'), ('bad json', 'payload'),
    ('empty', 'payload'), ('list', 'payload'), ('id', 'payload'), ('scalar', 'payload')])
def test_record_binding(root, recorded, case, reason, monkeypatch):
    payload, rows = recorded
    meta, row = rows[0]['payload'], rows[1]
    result = row['payload']
    pair = result['questions'][0]
    question = payload['tool_input']['questions'][0]
    if case == 'role':
        payload['agent_type'] = 'builder'
    elif case == 'id type':
        question['id'] = 1
        payload['tool_response'] = {'answers': {1: {'answers': ['Approve']}}}
    elif case in ('label type', 'list type'):
        payload['tool_response'] = {'answers': {'review': {'answers': [1] if case == 'label type' else 'Approve'}}}
    elif case == 'absent':
        del result['call_id'], payload['tool_use_id']
    elif case in ('agent', 'child'):
        payload['agent_id'] = '/root/worker'
        if case == 'child':
            meta.update(parent_thread_id='parent', subagent_history_start_ordinal=677)
    elif case == 'long missing':
        del payload['session_id']
        question['question'] += ' detail' * 200
    elif case == 'duplicate label':
        question['options'].append(dict(OPTION, description='Another choice.'))
    elif case == 'multiline':
        question['options'] = [dict(OPTION, description='Details.\nMore.')]
        pair['question'] = QUESTION + '\nApprove: Details.\nMore.'
    elif case == 'object':
        payload['tool_response'] = json.loads(payload['tool_response'])
    elif case == 'exact':
        pair['question'] = QUESTION
    elif case == 'outside':
        ws.PROJECTS.mkdir(exist_ok=True, parents=True)
        payload['transcript_path'] = str(ws.PROJECTS / 'other.jsonl')
    elif case == 'link':
        link = ws.SESSIONS / 'link.jsonl'
        try:
            link.symlink_to(root / 'outside.jsonl')
        except OSError:
            pytest.skip('file links unavailable')
        payload['transcript_path'] = str(link)
    elif case == 'special':
        regular = Path.is_file
        monkeypatch.setattr(Path, 'is_file', lambda p: p != Path(payload['transcript_path']).resolve() and regular(p))
    elif case == 'long':
        pair['question'] = payload['tool_input']['questions'][0]['question'] = QUESTION + ' detail' * 200
        pair['answer'] = 'Change'
    elif case == 'directory':
        payload['transcript_path'] = str(ws.SESSIONS)
    elif case == 'no session':
        del payload['session_id']
    elif case == 'number':
        payload['tool_use_id'], result['call_id'] = 123, '123'
    elif case == 'payload kind':
        result['type'] = 'message'
    elif case == 'session':
        meta['id'] = 'another'
    elif case == 'fork':
        meta.update(parent_thread_id='parent', subagent_history_start_ordinal=677)
    elif case == 'ordinal':
        row['ordinal'] = 0
    elif case == 'missing':
        rows.pop()
    elif case in ('message', 'script', 'output'):
        quote = json.dumps(row)
        row['type'] = 'response_item'
        result.update({'message': dict(type='message', role='assistant', content=[dict(type='output_text', text=quote)]),
                       'script': dict(type='custom_tool_call', name='exec', input=f'text({quote})'),
                       'output': dict(type='custom_tool_call_output', output=quote)}[case])
    elif case == 'kind':
        row['type'] = 'event_msg'
    elif case == 'call':
        result['call_id'] = 'elsewhere'
    elif case == 'double':
        rows.append(dict(row, ordinal=678))
    elif case == 'turn':
        result['turn_id'] = 'other'
    elif case == 'no turn':
        result['turn_id'] = payload['turn_id'] = ''
    elif case == 'no call':
        result['call_id'] = payload['tool_use_id'] = ''
    elif case == 'text':
        pair['question'] = 'different ' + pair['question']
    elif case == 'description':
        pair['question'] += ' More.'
    elif case in ('wrong label', 'mixed option'):
        payload['tool_input']['questions'][0]['options'] = [OPTION, dict(label='Change', description='Revise.')]
        pair['question'] = QUESTION + ('\nChange: Revise.' if case == 'wrong label' else '\nApprove: Revise.')
    elif case == 'twice':
        result['questions'].append(pair)
    elif case == 'answer':
        pair['answer'] = 'Change'
    elif case in ('bad json', 'empty', 'list', 'scalar', 'id'):
        payload['tool_response'] = {'bad json': '{', 'empty': '', 'list': '[]', 'scalar': {'answers': {'review': 'Approve'}},
                                    'id': json.dumps({'answers': {QUESTION: {'answers': ['Approve']}}})}[case]
    out = hook.handle(root, 'PostToolUse', payload) if case == 'directory' else post(root, payload, rows)
    if reason:
        assert not ws.rows(root, 'ruling') and not ws.rows(root, 'prompt')
        if reason == 'agent':
            assert not ws.rows(root, 'answer.pending')
        [refusal] = ws.rows(root, 'answer.unconfirmed')
        assert reason in refusal['data']['reason']
        [line] = out['hookSpecificOutput']['additionalContext'].splitlines()
        assert len(line) <= 1000 and reason in line.split('not recorded: ')[-1] and 'not recorded:' in line
    else:
        assert ws.rows(root, 'ruling')[0]['data']['approved']
        post(root, payload, rows)
        assert len(ws.rows(root, 'prompt')) == len(ws.rows(root, 'ruling')) == 1
        assert 'already' in ws.rows(root, 'answer.unconfirmed')[-1]['data']['reason']


@pytest.mark.parametrize('pick', ['Approve', 'Change', 'None of the above'])
def test_pick_with_note_and_a_different_sibling(root, recorded, pick):
    payload, rows = recorded
    questions = payload['tool_input']['questions']
    questions[0]['options'].append(dict(label='Change', description='Send it back.'))
    questions.append(dict(id='other', question='goal: G-1 met?'))
    note = 'user_note: drop item A'
    payload['tool_response'] = json.dumps({'answers': {'review': {'answers': [pick, note]}, 'other': {'answers': ['Yes']}}})
    suffix = next(('\n' + pick + ': ' + o['description'] for o in questions[0]['options'] if o['label'] == pick), '')
    answer = pick + '\n' + note
    rows[1]['payload']['questions'] = [dict(question=QUESTION + suffix, answer=answer), dict(question='goal: G-1 met?', answer='No')]
    post(root, payload, rows)
    [ruling] = ws.rows(root, 'ruling')
    assert ruling['data']['answer'] == answer and not ruling['data']['approved']
    assert ws.rows(root, 'answer.unconfirmed')[0]['data']['questions'] == ['goal: G-1 met?']


@pytest.mark.parametrize('event', ['PreToolUse', 'PostToolUse'])
def test_batch_requires_distinct_question_ids(root, recorded, event):
    payload, rows = recorded
    payload['tool_input']['questions'].append(dict(id='review', question='scope: Include docs?'))
    rows[1]['payload']['questions'].append(dict(question='scope: Include docs?', answer='Approve'))
    if event == 'PreToolUse':
        decision = hook.handle(root, event, payload)['hookSpecificOutput']
        assert decision['permissionDecision'] == 'deny' and 'repeated' in decision['permissionDecisionReason']
    else:
        [line] = post(root, payload, rows)['hookSpecificOutput']['additionalContext'].splitlines()
        assert 'repeated' in line and not ws.rows(root, 'prompt')


def as_array(q):
    return [q['id'], q.get('header', ''), q['question'], False, False, []]


@pytest.mark.parametrize('event', ['PreToolUse', 'PostToolUse'])
@pytest.mark.parametrize('spell', [
    lambda qs: {'questions': [qs[0], as_array(qs[1])]}, lambda qs: {'questions': [as_array(qs[0]), qs[1]]}, lambda qs: [qs], lambda qs: json.dumps({'questions': qs}),
    lambda qs: {'questions': [qs[0], {**qs[1], 'id': 7}]}, lambda qs: {'questions': [qs[0], {'id': 'b'}]}, lambda qs: {'questions': {'0': qs[0]}}, lambda qs: {'questions': []}, lambda qs: {'questions': 7}, lambda qs: {},
], ids=['second array', 'first array', 'all array', 'text', 'number id', 'no question', 'object', 'empty', 'number', 'nothing'])
def test_a_batch_wuwei_cannot_read_in_full_is_refused_and_never_recorded(root, recorded, event, spell):
    payload, rows = recorded
    first = payload['tool_input']['questions'][0]
    payload['tool_input'] = spell([first, dict(id=first['id'], header='Docs', question='scope: Include docs?')])
    if event == 'PreToolUse':
        decision = hook.handle(root, event, payload)['hookSpecificOutput']
        assert decision['permissionDecision'] == 'deny' and 'read' in decision['permissionDecisionReason']
    else:
        [line] = post(root, payload, rows)['hookSpecificOutput']['additionalContext'].splitlines()
        assert 'not recorded' in line and not ws.rows(root, 'prompt') and not ws.rows(root, 'hook.error')


def test_two_questions_with_one_text_are_refused_before_asking(root, recorded):
    questions = recorded[0]['tool_input']['questions']
    questions.append({**questions[0], 'id': 'other'})
    decision = hook.handle(root, 'PreToolUse', recorded[0])['hookSpecificOutput']
    assert decision['permissionDecision'] == 'deny' and 'repeated' in decision['permissionDecisionReason']


def test_an_owner_question_stays_shut_when_the_hook_fails(root, recorded, monkeypatch):
    monkeypatch.setattr(hook, 'codex', lambda *a: 1 / 0)
    decision = hook.handle(root, 'PreToolUse', recorded[0])['hookSpecificOutput']
    assert decision['permissionDecision'] == 'deny'


def pending(questions, answer='Approve', options=()):
    return {'path': 'x', 'id': 'exec-1234', 'questions': questions, 'answers': {'q': answer}, 'options': {'q': options}}


@pytest.mark.parametrize('left', ['expired', [1], {}, pending(['q'], 5), pending(['q'], options=5), pending(5), pending([['q']]), pending([{}])],
                         ids=['expired', 'list', 'empty', 'number', 'options', 'questions number', 'questions list', 'questions object'])
def test_an_unreadable_pending_answer_never_stops_the_next(root, recorded, left):
    payload, rows = recorded
    with ws.calling(('codex', 'thread')):
        name = 'answer-' + ws.delivery_key() + '--old'
        ws.cache_put(root, name, {**left, 'path': payload['transcript_path'], 'turn': payload['turn_id']} if isinstance(left, dict) and left else left)
        if left == 'expired':
            os.utime(ws._cached(root, name), (time.time() - 8 * 86400,) * 2)
    out = post(root, payload, rows)['hookSpecificOutput']['additionalContext']
    assert len(ws.rows(root, 'prompt')) == 1 and out.count('not recorded') == 1 and not ws.rows(root, 'hook.error')
    with ws.calling(('codex', 'thread')):
        assert not ws._cached(root, name).exists()


@pytest.mark.parametrize('prefix', ['', '\u200b', '“', '"', '**', '1. '])
@pytest.mark.parametrize('failure', [False, True])
def test_async_owner_door(root, monkeypatch, prefix, failure):
    def failed(*args):
        raise OSError()
    if failure:
        monkeypatch.setattr(hook.guards, 'pre_tool', failed)
    payload = dict(tool_name='request_user_input_async', tool_input=dict(questions=[dict(title='  ' + prefix + 'Plan: Go?')]))
    assert hook.handle(root, 'PreToolUse', payload)['hookSpecificOutput']['permissionDecision'] == 'deny'


def test_codex_pending_needs_a_turn(root, recorded):
    payload, rows = recorded
    with ws.calling(('codex', 'thread')):
        ws.cache_put(root, 'answer-' + ws.delivery_key() + '--old', dict(path=payload['transcript_path'], id='exec-1234'))
    post(root, payload, rows)
    assert 'turn' in ws.rows(root, 'answer.unconfirmed')[0]['data']['reason']


@pytest.mark.parametrize('stale', [True, False])
def test_plan_digest(root, recorded, stale):
    payload, rows = recorded
    write_plan(root, [dict(id='A', title='first', repo='acme/app', goal='G-1', tier='light')])
    question = 'plan: approve this plan? ' + view.render(root)[2]
    payload['tool_input']['questions'][0]['question'] = rows[1]['payload']['questions'][0]['question'] = question
    if stale:
        write_plan(root, [dict(id='B', title='second', repo='acme/app', goal='G-1', tier='light')])
    post(root, payload, rows)
    assert bool(plan.items(root)[0].get('approved')) is not stale
    assert ws.rows(root, 'prompt')


def test_one_recorded_pair_cannot_answer_two_questions(root, recorded):
    payload, rows = recorded
    text = rows[1]['payload']['questions'][0]['question']
    payload['tool_input']['questions'].append(dict(id='other', question=text))
    payload['tool_response'] = json.dumps({'answers': {key: {'answers': ['Approve']} for key in ('review', 'other')}})
    post(root, payload, rows)
    assert not ws.rows(root, 'ruling') and 'question' in ws.rows(root, 'answer.unconfirmed')[0]['data']['reason']
