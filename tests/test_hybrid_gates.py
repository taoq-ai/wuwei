"""One quality gate, four planner/seat pairs. Redacted host CommandExecution, synthetic turns and calls."""

import json
import os
from pathlib import Path
import shlex

import pytest

from conftest import HEAD, launched, verdict_text, write_plan
from test_seat import poll, start as start
from test_companion import THREAD, records
from test_native_evidence import native as native, report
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


@pytest.fixture
def finished(root, request, start):
    from test_seat import candidate, reserve
    from wuwei import seat
    role = getattr(request, 'param', 'sentinel-quality')
    row, _ = reserve(root, start, role=role)
    job = row['data']['agent']
    folder = root / ws.DIR / 'cache' / ('seat-' + job)
    out = folder / job / 'out'
    out.mkdir(parents=True)
    (out / 'work.bundle').write_bytes(b'bundle')
    (folder / 'lock').touch()
    for kind in ('seat.started', 'seat.stopped'):
        ws.record(root, kind, dict(agent=job, role=role))
    seat.stage(root, folder, row['data'], candidate())
    return job, folder


@pytest.mark.parametrize('finished', ['builder', 'sentinel-quality'], indirect=True)
def test_join_release(root, finished, capsys):
    job, folder = finished
    event = poll(root, job, capsys, success=True)
    assert not ws.rows(root, 'attest') and not (folder / 'released').exists()
    assert not (folder / 'candidate').stat().st_mode & 0o377
    for _ in range(2):
        hook.handle(root, 'OpenCode', event)
    poll(root, job, capsys, 'again')
    kinds = [r['kind'] for r in ws.ledger(root)]
    release = 'attest' if 'attest' in kinds else 'seat.released'
    assert kinds.index('seat.before') < kinds.index('seat.receipt') < kinds.index('seat.after') < kinds.index(release)
    assert kinds.count(release) == 1 and not ws.rows(root, 'seat.unconfirmed')
    if release == 'seat.released':
        assert (folder / 'released/work.bundle').read_bytes() == b'bundle'
    else:
        assert ws.rows(root, release)[0]['data']['agent'] == job


@pytest.mark.parametrize('field', 'kind id agent sessionID directory parentID codemode tool input input.command token status result result.output result.metadata result.output.exitCode result.output.output result.metadata.exit result.metadata.status result.metadata.truncated'.split())
@pytest.mark.parametrize('fault', ['missing', 'changed', 'type'])
def test_join_bad_after(root, finished, capsys, field, fault):
    import copy
    job, folder = finished
    event = poll(root, job, capsys, success=True)
    bad = part = copy.deepcopy(event)
    *keys, key = field.split('.')
    for k in keys:
        part = part[k]
    old = part.pop(key)
    if fault != 'missing':
        part[key] = [] if fault == 'type' else {bool: True, int: 1}.get(type(old), 'wrong')
    hook.handle(root, 'OpenCode', bad)
    assert not ws.rows(root, 'seat.after')
    hook.handle(root, 'OpenCode', event)
    assert not ws.rows(root, 'attest')
    poll(root, job, capsys, 'retry')
    hook.handle(root, 'OpenCode', event)
    assert not ws.rows(root, 'attest') and ws.rows(root, 'seat.unconfirmed')


@pytest.mark.parametrize('fault', ['lost', 'disk', 'locked', 'link', 'changed', 'expired', 'plan', 'box', 'target'])
def test_join_failed_claim(root, finished, capsys, monkeypatch, fault):
    import datetime
    from contextlib import ExitStack
    from wuwei import plan
    job, folder = finished
    event = poll(root, job, capsys, success=True)
    path = folder / 'candidate'
    with ExitStack() as stack, monkeypatch.context() as patch:
        if fault == 'disk':
            def full(*a, **kw):
                raise OSError('full')
            patch.setattr(ws, 'record', full)
        if fault == 'locked':
            handle = stack.enter_context(next((root / ws.DIR / 'ledger').glob('*.jsonl')).open('rb'))
            stack.enter_context(ws._locked(handle))
        if fault == 'link':
            path.symlink_to(path.rename(folder / 'other'))
        if fault == 'changed':
            path.chmod(0o600)
            path.write_bytes(path.read_bytes() + b'!')
            path.chmod(0o400)
        if fault == 'expired':
            late = ws.now() + datetime.timedelta(hours=5)
            patch.setattr(ws, 'now', lambda: late)
        if fault == 'plan':
            plan.save(root, [])
        if fault == 'box':
            (root / 'box/qualified.json').unlink()
        if fault == 'target':
            patch.setenv('PATH', '/nonexistent')
        if fault != 'lost':
            hook.handle(root, 'OpenCode', event)
    if fault != 'lost':
        hook.handle(root, 'OpenCode', event)
    poll(root, job, capsys, 'retry')
    hook.handle(root, 'OpenCode', event)
    assert not ws.rows(root, 'attest')


def test_other_session_and_before_replay(root, finished, capsys, monkeypatch):
    from test_seat import join_event
    from wuwei import __main__
    job, _ = finished
    event = join_event(root, job, session='other')
    with monkeypatch.context() as patch:
        patch.setenv('OPENCODE_SESSION_ID', 'other')
        patch.setenv('WUWEI_CALL', event['token'])
        assert __main__.main(['seat', 'join', job]) != 0
    capsys.readouterr()
    event = poll(root, job, capsys, success=True)
    before = {k: v for k, v in event.items() if k not in ('status', 'result', 'token')}
    assert 'token' not in hook.handle(root, 'OpenCode', dict(before, kind='before'))
    hook.handle(root, 'OpenCode', event)
    assert len(ws.rows(root, 'attest')) == 1


def test_join_process_race(root, finished):
    import subprocess
    import sys
    from test_seat import join_event
    job, _ = finished
    calls = [join_event(root, job, call) for call in ('one', 'two')]
    processes = [subprocess.Popen([sys.executable, '-m', 'wuwei', 'seat', 'join', job], stdout=subprocess.PIPE,
                                  env=dict(os.environ, PYTHONPATH=str(ws.PLUGIN / 'cli'), WUWEI_CALL=e['token'])) for e in calls]
    for proc, event in zip(processes, calls):
        out, _ = proc.communicate(timeout=10)
        if proc.returncode == 0:
            hook.handle(root, 'OpenCode', dict(event, result=dict(output=dict(output=out.decode(), exitCode=0),
                                                              metadata=dict(status='completed', exit=0, truncated=False))))
    assert sorted(p.returncode for p in processes) == [0, 2]
    assert len(ws.rows(root, 'seat.receipt')) == len(ws.rows(root, 'attest')) == 1


@pytest.mark.parametrize('kind', ['context', 'compact'])
def test_root_orientation(root, kind):
    event = dict(kind=kind, sessionID='root', parentID=None, directory=str(root))
    result = hook.handle(root, 'OpenCode', event)
    assert 'planner.md' in result['text'] and ('SKILL.md' in result['text']) == (kind == 'compact')


def test_idle_once(root, finished, capsys, monkeypatch):
    ws.record(root, 'plan.session', dict(session='ses_root'))
    job, _ = finished
    hook.handle(root, 'OpenCode', poll(root, job, capsys, success=True))
    idle = dict(kind='idle', sessionID='ses_root', parentID=None, directory=str(root), background=0, interrupted=False)
    with monkeypatch.context() as patch:
        patch.setattr(hook, 'stop', lambda *args: pytest.fail('uncertain idle reached Stop'))
        for bad in [dict(parentID='root'), dict(background=1), dict(interrupted=True), dict(interrupted=None), dict(background=False)]:
            assert not hook.handle(root, 'OpenCode', dict(idle, **bad))['text']
    monkeypatch.setenv('WUWEI_DAY_END', '00:00')
    reply = hook.handle(root, 'OpenCode', idle)
    assert job in reply['text'] and 'day ended' in reply['text']
    monkeypatch.setattr(hook, 'stop', lambda *args: pytest.fail('second continuation'))
    assert not hook.handle(root, 'OpenCode', idle)['text']
    assert len(ws.rows(root, 'idle.held')) == 1


@pytest.mark.parametrize('seed', range(8))
def test_generated_join_history(root, start, capsys, seed):
    import random
    from test_seat import candidate, reserve
    from wuwei import seat
    rng = random.Random(seed)
    job = event = None
    for i, action in enumerate(['start', 'poll'] + rng.choices(['finish', 'poll', 'crash', 'join', 'replay'], k=15)):
        if action == 'start':
            row, _ = reserve(root, start, role='sentinel-quality')
            job = row['data']['agent']
            path = seat.folder(root, job)
            path.mkdir()
            handle = (path / 'lock').open('xb')
            with ws._locked(handle):
                ws.record(root, 'seat.started', dict(agent=job, role='sentinel-quality'))
        elif action in ('finish', 'crash') and not handle.closed:
            if action == 'finish':
                ws.record(root, 'seat.stopped', dict(agent=job, role='sentinel-quality'))
                seat.stage(root, path, row['data'], candidate())
            handle.close()
        elif action in ('poll', 'join'):
            ready = bool(ws.rows(root, 'seat.ready') and not event)
            result = poll(root, job, capsys, 'call' + str(i), ready)
            if ready:
                event = result
        if action in ('join', 'replay') and event:
            hook.handle(root, 'OpenCode', event)
        assert len(ws.rows(root, 'attest')) <= len(ws.rows(root, 'seat.after')) <= 1
        assert not ws.rows(root, 'seat.unconfirmed') or not ws.rows(root, 'attest')
    handle.close()


@pytest.mark.parametrize('bad', ['running', 'extra', 'bool', 'before', 'admission', 'start', 'stop', 'ready', 'link', 'hard', 'digest', 'clock'])
def test_proof_boundaries(root, finished, capsys, bad, monkeypatch):
    job, path = finished
    event = poll(root, job, capsys, success=True)
    file = path / 'candidate'
    if bad == 'running':
        event['result']['metadata']['status'] = 'running'
    elif bad == 'extra':
        event['result']['output']['output'] += '\n'
    elif bad == 'bool':
        event['result']['output']['exitCode'] = False
    elif bad == 'link':
        file.symlink_to(file.rename(path / 'elsewhere'))
    elif bad == 'hard':
        (path / 'alias').hardlink_to(file)
    elif bad == 'digest':
        file.chmod(0o600)
        file.write_bytes(file.read_bytes() + b'\n')
        file.chmod(0o400)
    elif bad == 'clock':
        import datetime
        early = ws.now() - datetime.timedelta(seconds=30)
        monkeypatch.setattr(ws, 'now', lambda: early)
    else:
        missing = dict(before='before', admission='admitted', start='started', stop='stopped', ready='ready')[bad]
        original = ws.ledger
        monkeypatch.setattr(ws, 'ledger', lambda root: [r for r in original(root) if r['kind'] != 'seat.' + missing])
    hook.handle(root, 'OpenCode', event)
    assert not ws.rows(root, 'attest') and not ws.rows(root, 'seat.after')


@pytest.mark.parametrize('finished', ['builder'], indirect=True)
def test_builder_corrupt(root, finished, capsys):
    job, path = finished
    event = poll(root, job, capsys, success=True)
    (path / 'report').write_bytes(b'changed')
    hook.handle(root, 'OpenCode', event)
    assert not (path / 'released').exists() and not ws.rows(root, 'seat.released')


@pytest.mark.parametrize('which', ['seat.before', 'seat.after'])
def test_silent_record_loss(root, finished, capsys, monkeypatch, which):
    from wuwei import __main__
    job, path = finished
    record = ws.record

    def drop(root, kind, data, **kwargs):
        if kind == which:
            return dict(hash='a' * 64)
        return record(root, kind, data, **kwargs)

    monkeypatch.setattr(ws, 'record', drop)
    if which == 'seat.before':
        result = hook.handle(root, 'OpenCode', dict(kind='before', sessionID='ses_root', id='join', agent='build',
                             directory=str(root), parentID=None, codemode=False, tool='shell', input={'command': 'wuwei seat join ' + job}))
        if 'token' in result:
            monkeypatch.setenv('WUWEI_CALL', result['token'])
            assert __main__.main(['seat', 'join', job]) != 0
    else:
        event = poll(root, job, capsys, success=True)
        hook.handle(root, 'OpenCode', event)
        monkeypatch.setattr(ws, 'record', record)
        hook.handle(root, 'OpenCode', event)
    assert not ws.rows(root, 'attest') and not (path / 'released').exists()


def test_late_report_after_idle(root, finished, capsys):
    job, _ = finished
    ws.record(root, 'idle.held', {})
    hook.handle(root, 'OpenCode', poll(root, job, capsys, success=True))
    event = dict(kind='context', sessionID='ses_root', directory=str(root), parentID=None)
    assert job in hook.handle(root, 'OpenCode', event)['text']
    assert job not in hook.handle(root, 'OpenCode', event)['text']


@pytest.mark.parametrize('finished', ['builder'], indirect=True)
def test_builder_digest(root, finished, capsys):
    job, path = finished
    event = poll(root, job, capsys, success=True)
    file = path / 'candidate'
    file.chmod(0o600)
    file.write_bytes(b'other')
    file.chmod(0o400)
    hook.handle(root, 'OpenCode', event)
    assert not (path / 'released').exists() and not ws.rows(root, 'seat.released')


def test_moved_target(root, finished, capsys, monkeypatch):
    from wuwei import seat
    job, _ = finished
    event = poll(root, job, capsys, success=True)
    monkeypatch.setattr(seat, 'target', lambda *args: dict(pr=43))
    hook.handle(root, 'OpenCode', event)
    assert not ws.rows(root, 'attest') and not ws.rows(root, 'seat.after')


def test_changed_admission(root, finished, capsys, monkeypatch):
    job, _ = finished
    event = poll(root, job, capsys, success=True)
    records = ws.ledger(root)
    row = next(r for r in records if r['kind'] == 'seat.admitted')
    row['data']['call'] = 'another'
    row['hash'] = ws._digest(row)
    original = ws.ledger
    monkeypatch.setattr(ws, 'ledger', lambda root: [row if r['kind'] == 'seat.admitted' else r for r in original(root)])
    hook.handle(root, 'OpenCode', event)
    assert not ws.rows(root, 'attest')


def test_moved_candidate(root, finished, capsys, monkeypatch):
    job, path = finished
    event = poll(root, job, capsys, success=True)
    file = path / 'candidate'
    original = Path.resolve

    def swap(self, *args, **kwargs):
        resolved = original(self, *args, **kwargs)
        if self == file and not file.is_symlink():
            file.symlink_to(file.rename(path / 'other'))
        return resolved

    monkeypatch.setattr(Path, 'resolve', swap)
    hook.handle(root, 'OpenCode', event)
    assert not ws.rows(root, 'attest')


@pytest.mark.parametrize('when', ['before', 'after'])
def test_link_never_opened(root, finished, capsys, monkeypatch, when):
    job, path = finished
    event = poll(root, job, capsys, success=True)
    file = path / 'candidate'
    original = os.open
    opened = []

    def swap(name, *args, **kwargs):
        if name != file:
            return original(name, *args, **kwargs)
        if when == 'before':
            file.symlink_to(file.rename(path / 'elsewhere'))
        fd = original(name, *args, **kwargs)
        opened.append(name)
        if when == 'after':
            file.symlink_to(file.rename(path / 'elsewhere'))
        return fd

    monkeypatch.setattr(os, 'open', swap)
    hook.handle(root, 'OpenCode', event)
    assert bool(opened) == (when == 'after')
    assert not ws.rows(root, 'attest') and not ws.rows(root, 'seat.after')
