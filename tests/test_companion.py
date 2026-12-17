"""A Claude planner reads a companion gate. All records here are synthetic."""

import json
import os

import pytest

from conftest import make_pr, verdict_text
from test_evidence import light
from wuwei import __main__, hook, ws

JOB = 'task-abc-def'
THREAD = '11111111-2222-3333-4444-555555555555'
NODE = 'cd /work && node /plugin/scripts/codex-companion.mjs'


def records(root, monkeypatch, fault='', action='result', *, file=False, flags='--background --write', suffix=''):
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
        brief += '\nRole: sentinel-goal'
    if fault == 'fix round':
        brief = 'You are the builder. Fix the sentinel-quality findings.\nItem: I-1'
    if fault == 'inline role':
        brief = 'Item: I-1\nYou are the builder. Keep the line Role: sentinel-quality\nFix and hand back.'
    if fault == 'indented role':
        brief = 'Item: I-1\nYou are the builder. Keep this line:\n Role: sentinel-quality\nFix and hand back.'
    if fault == 'two roles':
        brief = 'Role: builder\n' + brief
    if fault == 'duplicate':
        brief += '\nRole: sentinel-quality'
    if fault == 'mentions':
        brief += '\nCheck the sentinel-arch report.'
    if action == 'status':
        brief += '\n'
    prompt = f"'{brief}'" if action == 'status' else f'"{brief}"'
    if fault == 'apostrophe':
        brief += "\nCheck today's count."
        prompt = "'" + brief.replace("'", r"'\''") + "'"
    if file:
        source = root / 'brief+gate.md'
        source.write_bytes((brief + (' changed' if fault == 'changed' else '') + '\n').encode())
        prompt = f'"$(cat {source.as_posix()})"'
        if fault == 'relative':
            monkeypatch.chdir(root)
            prompt = f'"$(cat {source.name})"'
        if fault == 'extra':
            prompt = prompt[:-1] + ' suffix"'
    command = f'{NODE} task {flags} {prompt}{suffix}'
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
    if fault == 'running':
        job['status'] = 'running'
        del job['threadId']
    if fault == 'settings':
        job['request'].update(effort='high', model='requested')
    if fault == 'nested thread':
        job['result'] = dict(threadId='different')
    if fault != 'missing job':
        (state / f'{JOB}.json').write_text(json.dumps(job))

    def message(role, text, **fields):
        return dict(type='response_item', payload=dict(type='message', role=role,
                    content=[dict(type='input_text' if role == 'user' else 'output_text', text=text)], **fields))

    report = f'Review complete\nVerdict file: {path}\n'
    rows = [dict(type='session_meta', payload=dict(timestamp='2026-12-15T00:00:00Z', cwd=str(root),
                                                   id='other' if fault == 'metadata' else THREAD)),
            message('user', '<environment_context>test</environment_context>'),
            message('user', 'other' if fault == 'edited' else brief.rstrip('\n')),
            message('assistant', report, phase='final_answer')]
    if fault == 'settings':
        rows.insert(-1, dict(type='turn_context', payload=dict(model='gpt-child')))
    if fault in ('later answer', 'commentary'):
        rows.append(message('assistant', 'No verdict.', phase='final_answer'))
    if fault == 'commentary':
        rows.append(message('assistant', report, phase='commentary'))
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
def test_only_a_verdict_written_since_job_start_counts(root, monkeypatch, action):
    payload, path = records(root, monkeypatch, action=action)
    start = 1797292800  # 2026-12-15T00:00:00Z
    os.utime(path, (start - 1, start - 1))
    note = hook.handle(root, 'PostToolUse', payload)
    assert not ws.rows(root, 'attest')
    reason = ws.rows(root, 'seat.unconfirmed')[0]['data']['reason']
    assert 'verdict file predates the job' in reason
    assert path.relative_to(root).as_posix() in reason and str(root) not in reason
    assert reason in note['hookSpecificOutput']['additionalContext']
    path.write_text(verdict_text())
    os.utime(path, (start, start))
    hook.handle(root, 'PostToolUse', payload)
    assert ws.rows(root, 'attest')[0]['data']['agent'] == JOB


def test_stale_verdict_path_is_masked(root, monkeypatch):
    payload, path = records(root, monkeypatch)
    os.utime(path, (1, 1))
    (root / ws.DIR / 'canary').write_text('aaaaaaa')
    note = hook.handle(root, 'PostToolUse', payload)
    reason = ws.rows(root, 'seat.unconfirmed')[0]['data']['reason']
    assert 'quality-***.md' in reason and reason in note['hookSpecificOutput']['additionalContext']
    assert 'aaaaaaa' not in reason and 'aaaaaaa' not in str(note)


def test_missing_verdict_is_unreadable(root, monkeypatch):
    payload, path = records(root, monkeypatch)
    path.unlink()
    note = hook.handle(root, 'PostToolUse', payload)
    reason = ws.rows(root, 'seat.unconfirmed')[0]['data']['reason']
    assert 'unreadable' in reason and reason in note['hookSpecificOutput']['additionalContext']


@pytest.mark.parametrize('event, success', [('patch_apply_end', True), ('patch_apply_end', False), ('file_write', True), ('patch_apply_begin', True)])
def test_rollout_must_show_the_named_write(root, monkeypatch, event, success):
    payload, path = records(root, monkeypatch)
    rollout, = ws.SESSIONS.rglob('*.jsonl')
    rows = [json.loads(line) for line in rollout.read_text().splitlines()]
    for target in ('other.md', str(path.relative_to(root))):
        write = dict(type=event, success=success)
        if event.startswith('patch_'):
            write['changes'] = {target: dict(type='add')}
        else:
            write['path'] = target
        events = rows[:-1] + [dict(type='event_msg', payload=write), rows[-1]]
        rollout.write_text(''.join(json.dumps(dict(row, ordinal=i)) + '\n' for i, row in enumerate(events)))
        hook.handle(root, 'PostToolUse', payload)
        assert bool(ws.rows(root, 'attest')) == (success and event != 'patch_apply_begin' and target != 'other.md')
    assert ws.rows(root, 'seat.unconfirmed')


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
                                   'later answer', 'commentary', 'trailing text', 'gate', 'item', 'nested thread',
                                   'fix round', 'inline role', 'indented role', 'two roles', 'duplicate', 'ambiguous',
                                   'session metadata', 'wrong content', 'split command', 'wrong role'])
def test_broken_proof_stays_unconfirmed(root, monkeypatch, fault):
    payload, _ = records(root, monkeypatch, fault)
    hook.handle(root, 'PostToolUse', payload)
    assert not ws.rows(root, 'attest') and not ws.rows(root, 'hook.error')
    reason = ws.rows(root, 'seat.unconfirmed')[0]['data']['reason']
    assert reason
    if fault == 'unpaired':
        assert 'planner launch' in reason
    if fault == 'edited':
        assert 'first user brief' in reason
    if fault == 'commentary':
        assert 'verdict path' in reason


def test_only_planner_read_triggers_proof(root, monkeypatch):
    payload, _ = records(root, monkeypatch)
    hook.handle(root, 'PostToolUse', dict(payload, agent_id='child'))
    hook.handle(root, 'PostToolUse', dict(payload, tool_input={'command': 'echo ' + payload['tool_input']['command']}))
    hook.handle(root, 'PreToolUse', payload)
    assert not ws.rows(root, 'attest') and not ws.rows(root, 'seat.unconfirmed')


@pytest.mark.parametrize('fault', ['', 'changed', 'request', 'edited', 'extra', 'relative'])
def test_cat_brief_must_match_job_and_rollout(root, monkeypatch, fault):
    payload, _ = records(root, monkeypatch, fault, file=True)
    hook.handle(root, 'PostToolUse', payload)
    assert bool(ws.rows(root, 'attest')) == (not fault)
    assert bool(ws.rows(root, 'seat.unconfirmed')) == bool(fault)


def test_companion_replays_the_whole_escaped_brief(root, monkeypatch):
    payload, _ = records(root, monkeypatch, 'apostrophe')
    hook.handle(root, 'PostToolUse', payload)
    assert ws.rows(root, 'attest')


@pytest.mark.parametrize('suffix', [' 2>&1 | tail -1', ' 2>&1', ' | tail', ' | tail -22', ' | tail -n 5', ' | sh'])
def test_planner_launch_suffix(root, monkeypatch, suffix):
    payload, _ = records(root, monkeypatch, file=True, flags='--background --write --effort high', suffix=suffix)
    hook.handle(root, 'PostToolUse', payload)
    assert bool(ws.rows(root, 'attest')) == (suffix != ' | sh')
    assert bool(ws.rows(root, 'seat.unconfirmed')) == (suffix == ' | sh')


@pytest.mark.parametrize('flags', ['--model gpt-5.5 --write --effort high --background',
                                   '--effort high --background --model gpt-5.5 --write'])
def test_flag_order_and_other_gate_mentions(root, monkeypatch, flags):
    payload, _ = records(root, monkeypatch, 'mentions', flags=flags)
    hook.handle(root, 'PostToolUse', payload)
    row, = ws.rows(root, 'attest')
    assert row['data']['role'] == 'sentinel-quality'


def test_companion_settings_prefer_rollout_and_fill_from_request(root, monkeypatch):
    payload, _ = records(root, monkeypatch, 'settings')
    hook.handle(root, 'PostToolUse', payload)
    row, = ws.rows(root, 'attest')
    assert row['data']['recorded_model'] == 'gpt-child'
    assert row['data']['recorded_effort'] == 'high'


def test_running_status_waits_quietly(root, monkeypatch):
    payload, _ = records(root, monkeypatch, 'running', action='status')
    assert hook.handle(root, 'PostToolUse', payload) is None
    assert not any(ws.rows(root, kind) for kind in ('seat.unconfirmed', 'attest', 'hook.error'))


def test_planner_gets_one_masked_line(root, monkeypatch):
    payload, path = records(root, monkeypatch)
    path.write_text('broken verdict')
    (root / ws.DIR / 'canary').write_text('ESCALATE')
    out = hook.handle(root, 'PostToolUse', payload)
    note = out['hookSpecificOutput']['additionalContext']
    reason = ws.rows(root, 'seat.unconfirmed')[0]['data']['reason']
    assert reason in note and len(note.splitlines()) == 1
    assert '***' in note and 'ESCALATE' not in note


@pytest.mark.parametrize('command', [
    f'{NODE} result {JOB} 2>&1 | tail -40',
    f'{NODE} status {JOB} --json',
    f'C=/plugin/scripts/codex-companion.mjs; (cd /work && node $C result {JOB} 2>&1 | tail -25)',
])
def test_planner_read_forms(root, monkeypatch, command):
    payload, _ = records(root, monkeypatch, file=True)
    payload['tool_input']['command'] = command
    hook.handle(root, 'PostToolUse', payload)
    row, = ws.rows(root, 'attest')
    assert row['data']['agent'] == JOB
