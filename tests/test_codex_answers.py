"""Synthetic rollout and PostToolUse shapes from codex-cli 0.179.0."""
import json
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
    ('valid', ''), ('object', ''), ('exact', ''), ('outside', 'sessions'), ('link', 'sessions'),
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
    if case == 'object':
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
        [refusal] = ws.rows(root, 'answer.unconfirmed')
        assert reason in refusal['data']['reason']
        [line] = out['hookSpecificOutput']['additionalContext'].splitlines()
        assert reason in line.split('not recorded: ')[-1] and 'not recorded:' in line
    else:
        assert ws.rows(root, 'ruling')[0]['data']['approved']
        post(root, payload, rows)
        assert len(ws.rows(root, 'prompt')) == len(ws.rows(root, 'ruling')) == 1
        assert 'already' in ws.rows(root, 'answer.unconfirmed')[-1]['data']['reason']


@pytest.mark.parametrize('labels', [['Only after review'], ['Approve', 'Change']])
def test_free_or_multiple_answers_and_a_different_sibling(root, recorded, labels):
    payload, rows = recorded
    payload['tool_input']['questions'].append(dict(id='other', question='goal: G-1 met?'))
    payload['tool_response'] = json.dumps({'answers': {'review': {'answers': labels}, 'other': {'answers': ['Yes']}}})
    rows[1]['payload']['questions'] = [dict(question=QUESTION, answer=', '.join(labels)), dict(question='goal: G-1 met?', answer='No')]
    post(root, payload, rows)
    [ruling] = ws.rows(root, 'ruling')
    assert ruling['data']['answer'] == ', '.join(labels) and not ruling['data']['approved']
    assert ws.rows(root, 'answer.unconfirmed')[0]['data']['questions'] == ['goal: G-1 met?']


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
