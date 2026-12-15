"""A Claude planner reads a companion gate. All records here are synthetic."""

import json

import pytest

from conftest import make_pr, verdict_text
from test_evidence import light
from wuwei import __main__, hook, ws

JOB = 'task-abc-def'
THREAD = '11111111-2222-3333-4444-555555555555'
NODE = 'cd /work && node /plugin/scripts/codex-companion.mjs'


def records(root, monkeypatch, fault='', action='result'):
    monkeypatch.setattr(ws, 'SESSIONS', root / '.codex/sessions')
    path = root / ws.DIR / 'verdicts/I-1/quality-aaaaaaa.md'
    path.parent.mkdir(parents=True)
    path.write_text(verdict_text(gate='goal' if fault == 'gate' else 'quality',
                                 item='I-2' if fault == 'item' else 'I-1'))
    brief = 'Role: sentinel-quality\nItem: I-1'
    if fault == 'builder':
        brief = brief.replace('sentinel-quality', 'builder')
    if fault == 'wrong role':
        brief = brief.replace('sentinel-quality', 'sentinel-quality-extra')
    if fault == 'no item':
        brief = brief.splitlines()[0]
    if fault == 'ambiguous':
        brief += ' or sentinel-goal'
    if action == 'status':
        brief += '\n'
    command = f'{NODE} task --background --write "{brief}"'
    if action == 'status':
        command = f"{NODE} task --background --write '{brief}'"
    if fault == 'split command':
        command = command.replace('--write ', '--write\n')
    if fault == 'fake command':
        command = 'echo ' + command
    launch = dict(type='tool_use', name='Bash', id='launch', input=dict(command=command))
    result = dict(type='tool_result', tool_use_id='wrong' if fault == 'unpaired' else 'launch',
                  content=f'Codex Task started in the background as {JOB}{"2" if fault == "id prefix" else ""}. Check status.')
    transcript = ws.PROJECTS / 'project/s1.jsonl'
    transcript.parent.mkdir(parents=True)
    transcript.write_text(''.join(json.dumps(dict(type=kind, sessionId='s1', isSidechain=fault == 'sidechain',
                                                 message=dict(content=[block]))) + '\n'
                                  for kind, block in [('assistant', launch), ('user', result)]))
    state = ws.PROJECTS.parent / 'plugins/data/codex-openai-codex/state/work-0123/jobs'
    state.mkdir(parents=True)
    job = dict(id=JOB, kind='task', sessionId='s1', status='completed', threadId=THREAD,
               request=dict(prompt=brief + (' extra' if fault == 'request' else ''), jobId=JOB))
    if fault in job and fault != 'request':
        job[fault] = 'other'
    if fault == 'nested thread':
        job['result'] = dict(threadId='different')
    if fault != 'missing job':
        (state / f'{JOB}.json').write_text(json.dumps(job))

    def message(role, text, **fields):
        return dict(type='response_item', payload=dict(type='message', role=role,
                    content=[dict(type='input_text' if role == 'user' else 'output_text', text=text)], **fields))

    report = f'Review complete\nVerdict file: {path}\n'
    rows = [dict(type='session_meta', payload=dict(id='other' if fault == 'metadata' else THREAD)),
            message('user', '<environment_context>test</environment_context>'),
            message('user', 'other' if fault == 'edited' else brief.rstrip('\n')),
            message('assistant', report, phase='final_answer')]
    if fault == 'later answer':
        rows.append(message('assistant', 'No verdict.', phase='final_answer'))
    if fault == 'trailing text':
        rows.append(message('assistant', report + 'more', phase='final_answer'))
    if fault == 'earlier user':
        rows.insert(2, message('user', 'another task'))
    if fault == 'session metadata':
        rows[0]['payload']['session_id'] = 'another'
    if fault == 'wrong content':
        rows[-1]['payload']['content'][0]['type'] = 'input_text'
    if fault == 'child':
        rows[0]['payload']['parent_thread_id'] = 'another'
    rollout = ws.SESSIONS / f'2026/12/15/rollout-2026-12-15T00-00-00-{THREAD}.jsonl'
    rollout.parent.mkdir(parents=True)
    if fault != 'missing rollout':
        rollout.write_text(''.join(json.dumps(dict(row, ordinal=i)) + '\n' for i, row in enumerate(rows)))
    return dict(tool_name='Bash', tool_input=dict(command=f'{NODE} {action} {JOB}'),
                transcript_path=str(transcript), session_id='s1'), path


@pytest.mark.parametrize('action', ['status', 'result'])
def test_planner_read_counts_once(root, fake, monkeypatch, action, capsys):
    payload, path = records(root, monkeypatch, action=action)
    monkeypatch.chdir(root)
    light(root)
    fake.prs['42'] = make_pr()
    assert __main__.main(['evidence', 'acme/app#42']) == 1
    before = capsys.readouterr().out
    for _ in range(2):
        hook.handle(root, 'PostToolUse', payload)
    row, = ws.rows(root, 'attest')
    assert 'planner' in before
    assert row['data']['source'] == 'companion' and row['data']['agent'] == JOB
    assert not ws.rows(root, 'seat.unconfirmed')
    kept, = (root / ws.DIR / 'reports').rglob('*.md')
    assert kept.read_text().endswith(f'Verdict file: {path}\n')
    assert __main__.main(['evidence', 'acme/app#42']) == 0
    path.write_text(verdict_text(verdict='FIX'))
    hook.handle(root, 'PostToolUse', payload)
    assert len(ws.rows(root, 'attest')) == 1 and ws.rows(root, 'seat.unconfirmed')


@pytest.mark.parametrize('fault', ['missing job', 'id', 'kind', 'sessionId', 'status', 'threadId', 'request',
                                   'fake command', 'unpaired', 'sidechain', 'id prefix', 'no item', 'builder',
                                   'missing rollout', 'metadata', 'child', 'edited', 'earlier user',
                                   'later answer', 'trailing text', 'gate', 'item', 'nested thread',
                                   'ambiguous', 'session metadata', 'wrong content', 'split command', 'wrong role'])
def test_broken_proof_stays_unconfirmed(root, monkeypatch, fault):
    payload, _ = records(root, monkeypatch, fault)
    hook.handle(root, 'PostToolUse', payload)
    assert not ws.rows(root, 'attest') and not ws.rows(root, 'hook.error')
    assert ws.rows(root, 'seat.unconfirmed')[0]['data']['reason']


def test_only_planner_read_triggers_proof(root, monkeypatch):
    payload, _ = records(root, monkeypatch)
    hook.handle(root, 'PostToolUse', dict(payload, agent_id='child'))
    hook.handle(root, 'PostToolUse', dict(payload, tool_input={'command': 'echo ' + payload['tool_input']['command']}))
    hook.handle(root, 'PreToolUse', payload)
    assert not ws.rows(root, 'attest') and not ws.rows(root, 'seat.unconfirmed')
