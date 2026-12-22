"""One quality gate, four planner/seat pairs. Redacted host CommandExecution, synthetic turns and calls."""

import json
import os
from pathlib import Path
import shlex

import pytest

from conftest import HEAD, launched, verdict_text, write_plan
from test_companion import THREAD, records
from test_native_evidence import native, report
from wuwei import hook, ws


def claude_gate(root, monkeypatch, fault='', *, direct=False, item_id='I-1'):
    monkeypatch.setattr(ws, 'SESSIONS', root / '.codex/sessions')
    path = root / ws.DIR / 'verdicts/I-1/quality.md'
    path.parent.mkdir(parents=True)
    path.write_text(verdict_text(item='other' if fault == 'item' else 'I-1'))
    brief = f'Role: sentinel-quality\nItem: {item_id}\nReview the draft.'
    if fault in ('inline', 'indent', 'duplicate'):
        brief = {'inline': 'Keep ', 'indent': ' ', 'duplicate': 'Role: builder\n'}[fault] + brief
    role = 'sentinel-goal' if fault == 'agent' else 'sentinel-quality'
    if fault == 'embedded session':
        brief += f' Mention --session-id {THREAD} here.'
    job = '99999999-2222-3333-4444-555555555555' if fault == 'embedded session' else THREAD
    command = f'claude -p --agent wuwei:{role} --session-id {job} {shlex.quote(brief)}'
    if fault == 'unprefixed':
        command = command.replace('wuwei:', '')
    if fault == 'suffix':
        command += ' && true'
    planner = ws.SESSIONS / 'rollout-planner.jsonl'
    planner.parent.mkdir(parents=True)
    meta = dict(id='planner')
    if fault == 'child':
        meta['parent_thread_id'] = 'another'
    rows = [dict(type='session_meta', ordinal=0, payload=meta)]
    if direct:
        call = dict(type='function_call', name='echo' if fault == 'tool' else 'exec_command', call_id='c1',
                    namespace='other' if fault == 'namespace' else 'functions', arguments=json.dumps(dict(cmd=command)))
        rows.append(dict(type='response_item', ordinal=1, payload=call, timestamp='2026-12-15T10:00:00Z'))
        if fault == 'payload':
            command += ' extra'
    else:
        row = json.loads((Path(__file__).parent / 'fixtures/claude-launch.json').read_text())
        event = row['payload']
        item = event['item']
        item['command'][2] = item['parsed_cmd'][0]['cmd'] = 'true' if fault == 'launch' else command
        rows.extend([dict(type='response_item', ordinal=1, payload=dict(type='custom_tool_call', name='exec',
                                                                       input='await tools.exec_command(' + json.dumps(dict(cmd=command)) + ')')),
                     dict(type='event_msg', ordinal=2, payload=dict(type='item_completed', item=dict(type='AgentMessage'))),
                     dict(type='event_msg', ordinal=3, payload=dict(type='item_completed', item=dict(item, command=['/bin/bash', '-lc', 'ls']))),
                     row])
        if fault == 'before':
            event.update(started_at_ms=1797328806000, completed_at_ms=1797328811000)
        if fault == 'after':
            event['completed_at_ms'] = event['started_at_ms']
        if fault == 'failed':
            item['exit_code'] = 1
        if fault == 'status':
            item['status'] = 'failed'
        if fault == 'extra':
            item['command'].append('more')
        if fault == 'other shell':
            item['command'][0] = 'echo'
        if fault == 'spoof':
            row['type'] = 'response_item'
        if fault == 'twice':
            rows.append(dict(row, ordinal=row['ordinal'] + 1))
        command = f'test -s ~/.claude/projects/*/{THREAD}.jsonl'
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
        if fault != 'no setting':
            setting = 'sentinel-quality' if fault == 'setting' else f'wuwei:{role}'
            print(json.dumps(dict(type='agent-setting', agentSetting=setting, sessionId=THREAD)), file=stream)
        for kind, body in turns:
            content = body if kind == 'user' else [dict(type='text', text=body)]
            row = dict(type=kind, sessionId='other' if fault == kind else THREAD, isSidechain=fault == 'side',
                       timestamp='2026-12-15T09:00:00Z' if fault == 'old' else '2026-12-15T10:00:01Z',
                       message=dict(role=kind, content=content, model='claude-test'))
            if fault != 'missing cwd':
                row['cwd'] = str(root / 'worktree' if fault == f'{kind} cwd' else root)
            if fault == 'naive':
                row['timestamp'] = row['timestamp'].rstrip('Z')
            if fault == 'reversed' and kind == 'assistant':
                row['timestamp'] = '2026-12-15T10:00:00Z'
            print(json.dumps(row), file=stream)
    return dict(tool_name='Bash', tool_input=dict(command=command), tool_use_id='wrong' if fault == 'call' else 'c1',
                session_id='wrong' if fault == 'session' else 'planner', transcript_path=str(planner)), path


def test_claude_gate_rejects_an_old_verdict(root, monkeypatch):
    payload, path = claude_gate(root, monkeypatch)
    os.utime(path, (1, 1))
    hook.handle(root, 'PostToolUse', payload)
    assert not ws.rows(root, 'attest')
    assert 'predates' in ws.rows(root, 'seat.unconfirmed')[0]['data']['reason']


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


@pytest.mark.parametrize('fault', ['unprefixed', 'user cwd', 'assistant cwd', 'missing cwd', 'setting',
                                   'launch', 'session', 'child', 'embedded session', 'before', 'after', 'reversed', 'naive',
                                   'failed', 'status', 'extra', 'other shell', 'spoof', 'twice', 'agent', 'suffix', 'inline', 'indent',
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


@pytest.mark.parametrize('fault', ['', 'unprefixed', 'setting', 'assistant cwd', 'call', 'tool', 'namespace', 'payload', 'old'])
def test_direct_exec_command(root, monkeypatch, fault):
    payload, _ = claude_gate(root, monkeypatch, fault, direct=True)
    hook.handle(root, 'PostToolUse', payload)
    assert bool(ws.rows(root, 'attest')) == (not fault)
    assert bool(ws.rows(root, 'seat.unconfirmed')) == bool(fault)


@pytest.mark.parametrize('wrapper', ['cd /repo && {}', 'timeout 900 {}', '{}'])
def test_unsupported_launch_leaves_a_masked_note(root, monkeypatch, wrapper):
    payload, _ = claude_gate(root, monkeypatch, direct=True)
    command = payload['tool_input']['command']
    if wrapper == '{}':
        command = command.replace('--agent', '--model opus --agent')
    payload['tool_input']['command'] = wrapper.format(command)
    out = hook.handle(root, 'PostToolUse', payload)
    row, = ws.rows(root, 'seat.unconfirmed')
    note = out['hookSpecificOutput']['additionalContext']
    assert row['data']['reason'] in note and 'Review the draft' not in note
    assert not ws.rows(root, 'attest')


@pytest.mark.parametrize('direct', [True, False])
def test_claude_planner_does_not_trigger_claude_proof(root, monkeypatch, direct):
    payload, _ = claude_gate(root, monkeypatch, direct=direct)
    payload['transcript_path'] = str(ws.PROJECTS / 'project/planner.jsonl')
    assert not hook.handle(root, 'PostToolUse', payload)
    assert not ws.rows(root, 'seat.unconfirmed') and not ws.rows(root, 'attest')


@pytest.mark.parametrize('fault', ['seat', 'outside', 'symlink', 'missing', 'ambiguous', 'malformed', 'head', 'role', 'partial'])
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
    assert bool(ws.rows(root, 'seat.unconfirmed')) == (fault not in ('seat', 'outside'))


def test_agent_setting_is_optional(root, monkeypatch):
    payload, _ = claude_gate(root, monkeypatch, 'no setting')
    hook.handle(root, 'PostToolUse', payload)
    assert ws.rows(root, 'attest')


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
    payload, _ = claude_gate(root, monkeypatch, direct=True)
    for command in (payload['tool_input']['command'], f'test -s ~/.claude/projects/*/{THREAD}.jsonl'):
        out = hook.handle(root, 'PreToolUse', dict(payload, tool_input=dict(command=command)))
        assert (out or {}).get('hookSpecificOutput', {}).get('permissionDecision') != 'deny'


@pytest.mark.parametrize('stage', ['direct', 'later'])
@pytest.mark.parametrize('item_id', ['I-1', 'OP/42'])
def test_gate_cannot_supply_a_missing_brief_quote_in_the_verdict(root, monkeypatch, stage, item_id):
    write_plan(root, [dict(id='OP', acceptance=['prefix']), dict(id=item_id, acceptance=['returns 2'])])
    payload, path = claude_gate(root, monkeypatch, direct=stage != 'later', item_id=item_id)
    path.write_text(verdict_text(item=item_id) + '## Probes\n> returns 2\nconfirmed\n')
    hook.handle(root, 'PostToolUse', payload)
    assert not ws.rows(root, 'attest')
    assert 'returns 2' in ws.rows(root, 'seat.unconfirmed')[0]['data']['reason']


def test_codex_gets_claude_report_on_launch(root, monkeypatch):
    payload, _ = claude_gate(root, monkeypatch, direct=True)
    assert 'Verdict file:' in str(hook.handle(root, 'PostToolUse', payload))
