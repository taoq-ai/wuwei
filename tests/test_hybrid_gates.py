"""One quality gate, four planner/seat pairs. The harness records are synthetic."""

import json
import shlex

import pytest

from conftest import HEAD, launched, verdict_text
from test_companion import THREAD, records
from test_native_evidence import native, report
from wuwei import hook, ws


def claude_gate(root, monkeypatch, fault=''):
    monkeypatch.setattr(ws, 'SESSIONS', root / '.codex/sessions')
    path = root / ws.DIR / 'verdicts/I-1/quality.md'
    path.parent.mkdir(parents=True)
    path.write_text(verdict_text(item='other' if fault == 'item' else 'I-1'))
    brief = 'Role: sentinel-quality\nItem: I-1\nReview the draft.'
    if fault in ('inline', 'indent', 'duplicate'):
        brief = {'inline': 'Keep ', 'indent': ' ', 'duplicate': 'Role: builder\n'}[fault] + brief
    role = 'sentinel-goal' if fault == 'agent' else 'sentinel-quality'
    command = f'claude -p --agent wuwei:{role} --session-id {THREAD} {shlex.quote(brief)}'
    if fault == 'suffix':
        command += ' && true'
    planner = ws.SESSIONS / 'rollout-planner.jsonl'
    planner.parent.mkdir(parents=True)
    meta = dict(id='planner')
    if fault == 'child':
        meta['parent_thread_id'] = 'another'
    call = dict(type='function_call', name='exec_command', call_id='c1',
                arguments=json.dumps(dict(cmd='true' if fault == 'launch' else command)))
    rows = [dict(type='session_meta', ordinal=0, payload=meta),
            dict(type='response_item', ordinal=1, payload=call, timestamp='2026-12-15T10:00:00Z')]
    planner.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    transcript = ws.PROJECTS / f'project/{THREAD}.jsonl'
    transcript.parent.mkdir(parents=True)
    text = f'Checked\nVerdict file: {path}'
    if fault == 'masked':
        text = 'Verdict file: /missing/' + ws.canary(root)
    turns = [('user', 'other' if fault == 'brief' else brief), ('assistant', text)]
    if fault == 'later':
        turns.append(('assistant', 'Withdrawn'))
    if fault == 'unfinished':
        turns.append(('user', 'More work'))
    with transcript.open('w') as stream:
        for kind, body in turns:
            content = body if kind == 'user' else [dict(type='text', text=body)]
            row = dict(type=kind, sessionId='other' if fault == kind else THREAD, isSidechain=fault == 'side',
                       timestamp='2026-12-15T09:00:00Z' if fault == 'old' else '2026-12-15T10:00:01Z',
                       message=dict(role=kind, content=content, model='claude-test'))
            print(json.dumps(row), file=stream)
    return dict(tool_name='Bash', tool_input=dict(command=command), tool_use_id='wrong' if fault == 'call' else 'c1',
                session_id='wrong' if fault == 'session' else 'planner', transcript_path=str(planner)), path


@pytest.mark.parametrize('pair', ['claude-claude', 'codex-codex', 'claude-codex', 'codex-claude'])
@pytest.mark.parametrize('forged', [False, True])
def test_gate_matrix(root, monkeypatch, request, pair, forged):
    event = 'PostToolUse'
    if pair == 'claude-codex':
        payload, path = records(root, monkeypatch)
    elif pair == 'codex-claude':
        payload, path = claude_gate(root, monkeypatch)
    else:
        event = 'SubagentStop'
        path = root / ws.DIR / 'verdicts/I-1/quality.md'
        path.parent.mkdir(parents=True)
        path.write_text(verdict_text())
        text = f'Verdict file: {path}'
        if pair == 'claude-claude':
            payload = launched(dict(session_id='s1', agent_id='gate', agent_type='sentinel-quality', last_assistant_message=text))
        else:
            payload = report(request.getfixturevalue('native'), text, 'sentinel-quality')
    if forged:
        path.write_text(verdict_text(gate='goal'))
    for _ in range(2):
        hook.handle(root, event, payload)
    assert not ws.rows(root, 'hook.error')
    if forged:
        assert not ws.rows(root, 'attest')
    else:
        row, = ws.rows(root, 'attest')
        data = row['data']
        assert (data['gate'], data['item'], data['head'], data['verdict']) == ('quality', 'I-1', HEAD, 'PASS')
        if pair == 'codex-claude':
            assert data['source'] == 'claude' and data['agent'] == THREAD and data['recorded_model'] == 'claude-test'


@pytest.mark.parametrize('fault', ['launch', 'session', 'child', 'call', 'agent', 'suffix', 'inline', 'indent',
                                   'duplicate', 'brief', 'user', 'assistant', 'side', 'later', 'unfinished', 'old', 'item', 'masked'])
def test_unconfirmed_claude_gate(root, monkeypatch, fault):
    (root / ws.DIR / 'canary').write_text('wuwei-canary-test')
    payload, _ = claude_gate(root, monkeypatch, fault)
    out = hook.handle(root, 'PostToolUse', payload)
    assert not ws.rows(root, 'attest') and not ws.rows(root, 'hook.error')
    row, = ws.rows(root, 'seat.unconfirmed')
    note = out['hookSpecificOutput']['additionalContext']
    assert row['data']['reason'] in note and len(note.splitlines()) == 1
    assert ws.canary(root) not in note


@pytest.mark.parametrize('fault', ['', 'failed', 'after', 'different', 'extra', 'other shell', 'spoof', 'duplicate'])
def test_completed_shell_launch_on_transcript_check(root, monkeypatch, fault):
    payload, path = claude_gate(root, monkeypatch)
    command = payload['tool_input']['command']
    payload['tool_input']['command'] = f'test -s ~/.claude/projects/*/{THREAD}.jsonl'
    planner = ws.SESSIONS / 'rollout-planner.jsonl'
    meta = json.loads(planner.read_text().splitlines()[0])
    argv = ['/bin/bash', '-lc', command]
    if fault == 'different':
        argv[-1] += ' extra'
    if fault == 'extra':
        argv.append('more')
    if fault == 'other shell':
        argv[0] = 'echo'
    item = dict(type='CommandExecution', command=argv, status='completed', exit_code=int(fault == 'failed'))
    execution = dict(type='item_completed', started_at_ms=1797328800000, completed_at_ms=1797328802000, item=item)
    if fault == 'after':
        execution['completed_at_ms'] = execution['started_at_ms']
    row = dict(type='response_item' if fault == 'spoof' else 'event_msg', payload=execution, ordinal=1)
    rows = [meta, row]
    if fault == 'duplicate':
        rows.append(dict(row, ordinal=2))
    planner.write_text(''.join(json.dumps(r) + '\n' for r in rows))
    hook.handle(root, 'PostToolUse', payload)
    assert bool(ws.rows(root, 'attest')) == (not fault)
    assert bool(ws.rows(root, 'seat.unconfirmed')) == bool(fault)


@pytest.mark.parametrize('fault', ['seat', 'outside', 'symlink', 'missing', 'ambiguous', 'malformed', 'tool', 'head', 'role', 'partial'])
def test_claude_gate_needs_both_account_records(root, monkeypatch, fault):
    payload, path = claude_gate(root, monkeypatch)
    transcript = ws.PROJECTS / f'project/{THREAD}.jsonl'
    planner = ws.SESSIONS / 'rollout-planner.jsonl'
    if fault == 'seat':
        payload['agent_id'] = 'child'
    if fault == 'outside':
        payload['transcript_path'] = str(planner.rename(root / 'planner.jsonl'))
    if fault == 'symlink':
        outside = transcript.rename(root / 'outside.jsonl')
        transcript.symlink_to(outside)
    if fault == 'missing':
        transcript.unlink()
    if fault == 'ambiguous':
        copy = ws.PROJECTS / 'other' / transcript.name
        copy.parent.mkdir()
        copy.write_bytes(transcript.read_bytes())
    if fault == 'malformed':
        transcript.write_bytes(transcript.read_bytes() + b'{')
    if fault == 'tool':
        planner.write_text(planner.read_text().replace('exec_command', 'echo'))
    if fault == 'head':
        path.write_text(verdict_text(head='invalid'))
    if fault == 'role':
        transcript.write_text(transcript.read_text().replace('"role": "assistant"', '"role": "user"'))
    if fault == 'partial':
        rows = [json.loads(line) for line in transcript.read_text().splitlines()]
        rows[-1]['message']['content'].append(dict(type='tool_use', name='Read'))
        transcript.write_text(''.join(json.dumps(r) + '\n' for r in rows))
    hook.handle(root, 'PostToolUse', payload)
    assert not ws.rows(root, 'attest') and not ws.rows(root, 'hook.error')
    assert bool(ws.rows(root, 'seat.unconfirmed')) == (fault != 'seat')


def test_claude_verdict_closes_evidence_until_rewritten(root, monkeypatch, fake, capsys):
    from conftest import make_pr
    from test_evidence import light
    from wuwei import __main__

    payload, path = claude_gate(root, monkeypatch)
    monkeypatch.chdir(root)
    light(root)
    fake.prs['42'] = make_pr()
    assert __main__.main(['evidence', 'acme/app#42']) == 1
    hook.handle(root, 'PostToolUse', payload)
    assert __main__.main(['evidence', 'acme/app#42']) == 0
    kept, = (root / ws.DIR / 'reports').rglob('*.md')
    assert kept.read_text().endswith(f'Verdict file: {path}')
    path.write_text(verdict_text(verdict='FIX'))
    hook.handle(root, 'PostToolUse', payload)
    assert __main__.main(['evidence', 'acme/app#42']) == 1
    assert len(ws.rows(root, 'attest')) == 1 and ws.rows(root, 'verdict.rewritten')


def test_planner_can_run_the_documented_launch_and_check(root, monkeypatch):
    payload, _ = claude_gate(root, monkeypatch)
    for command in (payload['tool_input']['command'], f'test -s ~/.claude/projects/*/{THREAD}.jsonl'):
        out = hook.handle(root, 'PreToolUse', dict(payload, tool_input=dict(command=command)))
        assert (out or {}).get('hookSpecificOutput', {}).get('permissionDecision') != 'deny'
