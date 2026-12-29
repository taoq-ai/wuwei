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
    from test_seat import candidate
    return stage_report(root, start, getattr(request, 'param', 'sentinel-quality'), candidate())


def stage_report(root, start, role, text):
    from test_seat import reserve
    from wuwei import seat
    row, _ = reserve(root, start, role=role)
    job = row['data']['agent']
    folder = root / ws.DIR / 'cache' / ('seat-' + job)
    out = folder / job / 'out'
    out.mkdir(parents=True)
    (out / 'work.bundle').write_bytes(b'bundle')
    (folder / 'lock').touch()
    for kind in ('seat.started', 'seat.stopped'):
        ws.record(root, kind, dict(agent=job, role=role))
    seat.stage(root, folder, row['data'], text)
    return job, folder


@pytest.mark.parametrize('finished', ['builder', 'sentinel-quality'], indirect=True)
def test_join_release(root, finished, capsys):
    job, folder = finished
    assert not (folder / 'candidate').stat().st_mode & 0o377
    line = poll(root, job, capsys, success=True)
    release = 'attest' if ws.rows(root, 'attest') else 'seat.released'
    row, = ws.rows(root, release)
    path = root / line.split()[1]
    extra = ' ' + str((folder / 'released/report').relative_to(root)) if release == 'seat.released' else ''
    assert line == f'{job} {row["data"]["path"]}{extra}\n'
    assert path.read_bytes() == (folder / 'candidate').read_bytes()
    kinds = [r['kind'] for r in ws.ledger(root)]
    assert kinds.index('seat.claimed') < kinds.index(release)
    assert 'used' in poll(root, job, capsys, 'again')
    assert len(ws.rows(root, release)) == 1 and not ws.rows(root, 'seat.unconfirmed')


@pytest.mark.parametrize('fault', ['offline', 'target', 'plan', 'box', 'expired', 'changed', 'link', 'hard', 'writable', 'admission', 'started', 'stopped', 'workspace'])
def test_preclaim(root, finished, capsys, fault, monkeypatch):
    import datetime
    from wuwei import gh, plan, seat
    job, folder = finished
    file = folder / 'candidate'
    with monkeypatch.context() as patch:
        if fault == 'offline':
            def offline(*args):
                raise gh.GhError('unreachable')
            patch.setattr(seat, 'target', offline)
        elif fault == 'target':
            patch.setattr(seat, 'target', lambda *args: dict(pr=43))
        elif fault == 'plan':
            plan.save(root, [dict(plan.items(root)[0], promise='changed')])
        elif fault == 'box':
            patch.setattr(seat, 'qualification', lambda: ({}, []))
        elif fault == 'expired':
            late = ws.now() + datetime.timedelta(hours=5)
            patch.setattr(ws, 'now', lambda: late)
        elif fault in ('changed', 'writable'):
            file.chmod(0o600)
            if fault == 'changed':
                file.write_bytes(file.read_bytes() + b'!')
                file.chmod(0o400)
        elif fault == 'link':
            file.symlink_to(file.rename(folder / 'other'))
        elif fault == 'hard':
            (folder / 'alias').hardlink_to(file)
        else:
            original = ws.ledger
            def edited(root):
                rows = original(root)
                for row in rows:
                    if fault in ('workspace', 'admission') and row['kind'] == 'seat.admitted':
                        row['data']['workspace' if fault == 'workspace' else 'call'] = 'another'
                        row['hash'] = ws._digest(row)
                return [r for r in rows if r['kind'] != 'seat.' + fault]
            patch.setattr(ws, 'ledger', edited)
            if fault == 'workspace':
                patch.setattr(seat, 'target', lambda *args: pytest.fail('foreign workspace reached GitHub'))
        reason = poll(root, job, capsys)
    assert not ws.rows(root, 'seat.claimed') and not ws.rows(root, 'attest')
    if fault == 'offline':
        assert 'GitHub' in reason and 'retry' in reason
        poll(root, job, capsys, 'retry', True)


@pytest.mark.parametrize('finished,step', [(role, step) for role in ('builder', 'sentinel-quality')
                                           for step in ('file', 'claim', 'readback', 'copy', 'record', 'saved')]
                         + [('builder', 'report')], indirect=['finished'])
@pytest.mark.parametrize('failure', ['full', 'kill'])
def test_release_interrupted(root, finished, step, failure, capsys):
    import subprocess
    import sys
    from test_seat import join_event
    job, folder = finished
    script = """
import os, signal, sys
from wuwei import __main__, ws, hook
step, failure, job = sys.argv[1:]
def stop():
    if failure == 'kill':
        os.kill(os.getpid(), signal.SIGKILL)
    raise OSError('disk full')
record = ws.record
def save(root, kind, *args, **kwargs):
    if (kind == 'seat.claimed' and step == 'claim') or (kind in ('attest', 'seat.released') and step == 'record'):
        stop()
    result = record(root, kind, *args, **kwargs)
    if (kind == 'seat.claimed' and step == 'readback') or (kind in ('attest', 'seat.released') and step == 'saved'):
        stop()
    return result
ws.record = save
publish = ws.publish
def write(root, path, *args):
    if step == {'claim': 'file', 'report': 'report'}.get(path.name, 'copy'):
        stop()
    return publish(root, path, *args)
ws.publish = write

raise SystemExit(__main__.main(['seat','join',job]))
"""
    token = join_event(root, job)['token']
    proc = subprocess.run([sys.executable, '-c', script, step, failure, job], timeout=10, capture_output=True,
                          env=dict(os.environ, PYTHONPATH=str(ws.PLUGIN / 'cli'), WUWEI_CALL=token))
    assert proc.returncode == (-9 if failure == 'kill' else 2) and not proc.stdout, proc
    def rows():
        return ws.rows(root, 'seat.released') + ws.rows(root, 'attest')
    assert len(rows()) == int(step == 'saved')
    assert len(ws.rows(root, 'seat.claimed')) == int(step not in ('file', 'claim'))
    assert (folder / 'claim').exists() == (step != 'file')
    if failure == 'full' and step != 'file':
        assert ws.rows(root, 'seat.unconfirmed')
    reason = poll(root, job, capsys, 'retry', step == 'file')
    if step != 'file':
        assert 'used job' in reason
    assert len(rows()) == int(step in ('file', 'saved'))


def test_other_session(root, finished, capsys, monkeypatch):
    from test_seat import join_event
    from wuwei import __main__
    job, _ = finished
    event = join_event(root, job, session='other')
    with monkeypatch.context() as patch:
        patch.setenv('OPENCODE_SESSION_ID', 'other')
        patch.setenv('WUWEI_CALL', event['token'])
        assert __main__.main(['seat', 'join', job]) != 0
    capsys.readouterr()
    poll(root, job, capsys, success=True)
    assert len(ws.rows(root, 'attest')) == 1


def test_join_process_race(root, finished):
    import subprocess
    import sys
    from test_seat import join_event
    job, _ = finished
    calls = [join_event(root, job, call) for call in ('one', 'two')]
    processes = [subprocess.Popen([sys.executable, '-m', 'wuwei', 'seat', 'join', job], stdout=subprocess.PIPE,
                                  env=dict(os.environ, PYTHONPATH=str(ws.PLUGIN / 'cli'), WUWEI_CALL=e['token'])) for e in calls]
    for proc in processes:
        proc.communicate(timeout=10)
    assert sorted(p.returncode for p in processes) == [0, 2]
    assert len(ws.rows(root, 'seat.claimed')) == len(ws.rows(root, 'attest')) == 1


@pytest.mark.parametrize('kind', ['context', 'compact'])
def test_root_orientation(root, kind):
    event = dict(kind=kind, sessionID='root', parentID=None, directory=str(root))
    result = hook.handle(root, 'OpenCode', event)
    assert 'planner.md' in result['text'] and ('SKILL.md' in result['text']) == (kind == 'compact')


@pytest.mark.parametrize('seed', range(8))
def test_generated_join_history(root, start, capsys, seed):
    import random
    from test_seat import candidate, reserve
    from wuwei import seat
    rng = random.Random(seed)
    job = None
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
        elif action in ('poll', 'join', 'replay'):
            ready = bool(ws.rows(root, 'seat.ready') and not ws.rows(root, 'seat.claimed'))
            poll(root, job, capsys, 'call' + str(i), ready)
        assert len(ws.rows(root, 'attest')) <= len(ws.rows(root, 'seat.claimed')) <= 1
        assert not ws.rows(root, 'seat.unconfirmed') or not ws.rows(root, 'attest')
    handle.close()


@pytest.mark.parametrize('finished', ['builder'], indirect=True)
def test_builder_digest(root, finished, capsys):
    job, path = finished
    file = path / 'candidate'
    file.chmod(0o600)
    file.write_bytes(b'other')
    file.chmod(0o400)
    poll(root, job, capsys)
    assert not (path / 'released').exists() and not ws.rows(root, 'seat.released')


def test_moved_candidate(root, finished, capsys, monkeypatch):
    job, path = finished
    file = path / 'candidate'
    original = Path.resolve

    def swap(self, *args, **kwargs):
        resolved = original(self, *args, **kwargs)
        if self == file and not file.is_symlink():
            file.symlink_to(file.rename(path / 'other'))
        return resolved

    monkeypatch.setattr(Path, 'resolve', swap)
    poll(root, job, capsys)
    assert not ws.rows(root, 'attest')


@pytest.mark.parametrize('when', ['before', 'after'])
def test_link_never_opened(root, finished, capsys, monkeypatch, when):
    job, path = finished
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
    poll(root, job, capsys)
    assert bool(opened) == (when == 'after')
    assert not ws.rows(root, 'attest') and not ws.rows(root, 'seat.claimed')


@pytest.mark.parametrize('finished', ['builder', 'sentinel-quality'], indirect=True)
def test_join_stamp_and_callback(root, finished, capsys, monkeypatch):
    from test_seat import join_event
    from wuwei import __main__
    job, _ = finished
    args = ['seat', 'join', job]
    monkeypatch.delenv('WUWEI_CALL', raising=False)
    assert __main__.main(args) == 2 and not ws.rows(root, 'seat.claimed')
    capsys.readouterr()
    event = join_event(root, job)
    monkeypatch.setenv('WUWEI_CALL', event['token'])
    assert __main__.main(args) == 0
    line = capsys.readouterr().out
    for _ in range(2):
        hook.handle(root, 'OpenCode', dict(event, result=dict(output=dict(output=line, exitCode=0),
                                                            metadata=dict(status='completed', exit=0, truncated=False))))
    monkeypatch.setenv('WUWEI_CALL', event['token'])
    assert __main__.main(args) == 2 and 'OFF' in capsys.readouterr().err
    assert len(ws.rows(root, 'seat.released') + ws.rows(root, 'attest')) == 1


@pytest.mark.parametrize('finished', ['builder', 'sentinel-quality'], indirect=True)
def test_lost_release(root, finished, monkeypatch, capsys):
    record = ws.record
    monkeypatch.setattr(ws, 'record', lambda root, kind, *a, **kw: {} if kind in ('seat.released', 'attest') else record(root, kind, *a, **kw))
    poll(root, finished[0], capsys)
    assert ws.rows(root, 'seat.unconfirmed')
    poll(root, finished[0], capsys, 'again')


def test_busy_plan(root, finished, capsys):
    with (root / ws.DIR / 'cache/plan.lock').open('rb') as handle, ws._locked(handle):
        reason = poll(root, finished[0], capsys)
    assert 'plan lock' in reason and 'retry' in reason and not (finished[1] / 'claim').exists()
    poll(root, finished[0], capsys, 'again', True)


@pytest.mark.parametrize('finished', ['builder', 'sentinel-quality'], indirect=True)
def test_claim_uses_checked_bytes(root, finished, monkeypatch, capsys):
    job, folder = finished
    record = ws.record
    file = folder / 'candidate'
    original = file.read_bytes()
    staged = folder / 'report'
    report = staged.read_bytes() if staged.exists() else None

    def change(root, kind, *args, **kwargs):
        if kind == 'seat.claimed':
            file.chmod(0o600)
            file.write_bytes(b'changed')
            if report:
                staged.write_bytes(b'changed')
        return record(root, kind, *args, **kwargs)

    monkeypatch.setattr(ws, 'record', change)
    line = poll(root, job, capsys, success=True)
    if report:
        assert (root / line.split()[2]).read_bytes() == report
    assert (root / (ws.rows(root, 'attest') + ws.rows(root, 'seat.released'))[0]['data']['path']).read_bytes() == original


@pytest.mark.parametrize('change', ['record', 'expiry', 'assignment', 'claim'])
def test_during_lookup(root, finished, monkeypatch, capsys, change):
    import datetime
    from wuwei import plan, seat
    job, _ = finished
    target = seat.target

    def lookup(*args):
        assert plan._held.handle.closed
        current = target(*args)
        if change == 'record':
            ws.record(root, 'seat.ready', dict(ws.rows(root, 'seat.ready')[0]['data'], sha256='bad'))
        if change == 'assignment':
            plan.save(root, [dict(plan.items(root)[0], promise='new')])
        if change == 'expiry':
            late = ws.now() + datetime.timedelta(hours=6)
            monkeypatch.setattr(ws, 'now', lambda: late)
        if change == 'claim':
            ws.record(root, 'seat.claimed', dict(agent=job))
        return current

    monkeypatch.setattr(seat, 'target', lookup)
    poll(root, job, capsys)
    assert len(ws.rows(root, 'seat.claimed')) == int(change == 'claim')
    assert not ws.rows(root, 'attest')


@pytest.mark.parametrize('finished', ['builder', 'sentinel-quality'], indirect=True)
def test_deadline_at_claim(root, finished, capsys, monkeypatch):
    import datetime
    from wuwei import seat
    original = seat.bounded
    deadline = ws.rows(root, 'seat.admitted')[0]['data']['deadline']
    late = datetime.datetime.fromtimestamp(deadline, datetime.UTC) + datetime.timedelta(microseconds=1)

    def advance(path, *args):
        body = original(path, *args)
        if path.name == 'candidate':
            monkeypatch.setattr(ws, 'now', lambda: late)
        return body

    monkeypatch.setattr(seat, 'bounded', advance)
    poll(root, finished[0], capsys)
    assert not (finished[1] / 'claim').exists() and not ws.rows(root, 'seat.claimed')


def test_wrong_directory(root, finished, capsys, monkeypatch):
    monkeypatch.chdir(finished[1])
    poll(root, finished[0], capsys)
    assert not ws.rows(root, 'seat.claimed')


def test_corrupt_job(root, finished, capsys, monkeypatch):
    read = ws.ledger

    def corrupt(root):
        rows = read(root)
        for row in rows:
            if row['kind'] == 'seat.ready':
                row['hash'] = 'bad'
        return rows

    monkeypatch.setattr(ws, 'ledger', corrupt)
    poll(root, finished[0], capsys)
    assert not ws.rows(root, 'seat.claimed')


@pytest.mark.parametrize('finished', ['builder'], indirect=True)
def test_builder_report(root, finished, capsys):
    job, folder = finished
    (folder / 'report').write_bytes(b'changed')
    poll(root, job, capsys)
    assert not ws.rows(root, 'seat.claimed')


@pytest.mark.parametrize('bad', [dict(directory='/'), dict(sessionID=1), dict(sessionID='a/b'), dict(parentID='root')])
def test_context_shape(root, bad):
    event = dict(kind='context', sessionID='root', parentID=None, directory=str(root))
    assert not hook.handle(root, 'OpenCode', event | bad)['text']


def test_two_reviews(root, finished, start, capsys):
    from test_seat import reserve, candidate
    from wuwei import seat
    row, _ = reserve(root, start, role='sentinel-quality', call='next')
    data = row['data']
    job = data['agent']
    path = seat.folder(root, job)
    path.mkdir()
    for kind in ('seat.started', 'seat.stopped'):
        ws.record(root, kind, dict(agent=job, role=data['role']))
    seat.stage(root, path, data, candidate())
    poll(root, job, capsys, success=True)
    poll(root, finished[0], capsys, 'other', True)
    assert len({r['data']['path'] for r in ws.rows(root, 'attest')}) == 2


@pytest.mark.parametrize('fault', ['occupied', 'quote', 'shape', 'write'])
def test_join_reason(root, finished, capsys, monkeypatch, fault):
    from wuwei import seat
    job, folder = finished
    data = ws.rows(root, 'seat.admitted')[0]['data']
    if fault == 'occupied':
        file = root / data['path']
        file.parent.mkdir(parents=True, exist_ok=True)
        file.touch()
    elif fault == 'write':
        original = ws.publish
        def fail(*args):
            if args[1].name == 'claim':
                return original(*args)
            raise OSError('private\nextra')
        monkeypatch.setattr(ws, 'publish', fail)
    else:
        file = folder / 'candidate'
        text = file.read_text(encoding='utf-8')
        file.unlink()
        seat.stage(root, folder, data, text.replace('> first', '') if fault == 'quote' else 'bad')
    reason = poll(root, job, capsys)
    assert len(reason.splitlines()) == 1 and 'private' not in reason
    assert dict(occupied='occupied', quote='quote', shape='shape', write='write')[fault] in reason
    assert bool(ws.rows(root, 'seat.claimed')) == (fault == 'write')


@pytest.mark.parametrize('finished', ['builder', 'sentinel-quality'], indirect=True)
@pytest.mark.parametrize('crash', [False, True])
def test_claim_window(root, finished, capsys, monkeypatch, crash):
    import datetime
    import subprocess
    import sys
    from test_seat import join_event
    from wuwei import plan
    job, folder = finished
    token = join_event(root, job, 'second')['token']
    publish = ws.publish
    script = """
import os, sys
from wuwei import __main__, ws
record = ws.record
def save(root, kind, *args, **kw):
    if kind == 'seat.claimed' and int(sys.argv[2]):
        os._exit(51)
    return record(root, kind, *args, **kw)
ws.record = save
raise SystemExit(__main__.main(['seat','join',sys.argv[1]]))
"""
    def race(root, path, *args):
        if path.name == 'claim':
            Path(plan._held.handle.name).unlink()
            other = subprocess.run([sys.executable, '-c', script, job, str(int(crash))], timeout=10,
                                   capture_output=True, env=dict(os.environ, PYTHONPATH=str(ws.PLUGIN / 'cli'), WUWEI_CALL=token))
            assert other.returncode == (51 if crash else 0)
            earlier = ws.now() - datetime.timedelta(seconds=3)
            monkeypatch.setattr(ws, 'now', lambda: earlier)
        return publish(root, path, *args)
    monkeypatch.setattr(ws, 'publish', race)
    poll(root, job, capsys)
    assert (folder / 'claim').exists() and not ws.rows(root, 'seat.unconfirmed')
    assert 'used job' in poll(root, job, capsys, 'retry')
    assert len(ws.rows(root, 'seat.claimed')) == len(ws.rows(root, 'attest') + ws.rows(root, 'seat.released')) == int(not crash)


@pytest.mark.parametrize('finished', ['builder', 'sentinel-quality'], indirect=True)
@pytest.mark.parametrize('late', [False, True])
def test_fractional_claim(root, finished, capsys, monkeypatch, late):
    import datetime
    job, folder = finished
    deadline = datetime.datetime.fromtimestamp(ws.rows(root, 'seat.admitted')[0]['data']['deadline'], datetime.UTC)
    tick = datetime.timedelta(microseconds=1)
    publish = ws.publish
    def write(root, path, *args):
        if path.name == 'claim':
            monkeypatch.setattr(ws, 'now', lambda: deadline + tick if late else deadline - tick)
        return publish(root, path, *args)
    monkeypatch.setattr(ws, 'publish', write)
    poll(root, job, capsys, success=not late)
    assert (folder / 'claim').exists()
    assert len(ws.rows(root, 'attest') + ws.rows(root, 'seat.released')) == int(not late)


@pytest.mark.parametrize('finished', ['builder'], indirect=True)
def test_default_moved(root, finished, capsys):
    gh = root / 'gh'
    gh.write_text(gh.read_text(encoding='utf-8').replace('a'*40, 'b'*40), encoding='utf-8')
    poll(root, finished[0], capsys, success=True)


@pytest.mark.parametrize('finished', ['builder', 'sentinel-quality'], indirect=True)
@pytest.mark.parametrize('when', ['claim', 'release', 'failure'])
def test_busy_release(root, finished, monkeypatch, capsys, when):
    import subprocess
    import sys
    ws.record(root, 'padding', dict(text='a'*2_000_000))
    script = """
import time
from pathlib import Path
from wuwei import ws
parse = ws._parse
def slow(text):
    if i == 0:
        print('locked', flush=True)
    time.sleep(.15)
    return parse(text)
ws._parse = slow
for i in range(3):
    ws.record(Path.cwd(), 'busy', dict(i=i))
"""
    record = ws.record
    def append(root, kind, *args, **kwargs):
        if when == 'failure' and kind in ('attest', 'seat.released'):
            raise OSError('private')
        if kind in dict(claim=['seat.claimed'], release=['attest', 'seat.released'], failure=['seat.unconfirmed'])[when]:
            with subprocess.Popen([sys.executable, '-c', script], stdout=subprocess.PIPE,
                                  env=dict(os.environ, PYTHONPATH=str(ws.PLUGIN / 'cli'))) as writer:
                assert writer.stdout.readline().strip() == b'locked'
                return record(root, kind, *args, **kwargs)
        return record(root, kind, *args, **kwargs)
    monkeypatch.setattr(ws, 'record', append)
    reason = poll(root, finished[0], capsys, success=when != 'failure')
    if when == 'failure':
        assert ws.rows(root, 'seat.unconfirmed') and 'private' not in reason
        if (finished[1] / 'report').exists():
            assert reason == 'WUWEI: cannot write or verify seat release\n'
    assert len(ws.rows(root, 'busy')) == 3


@pytest.mark.parametrize('finished', ['builder'], indirect=True)
def test_large_report(root, finished, capsys):
    from wuwei import seat
    job, folder = finished
    for name in ('candidate', 'report'):
        (folder / name).unlink()
    seat.stage(root, folder, ws.rows(root, 'seat.admitted')[0]['data'], 'summary ' + 'word '*220000)
    line = poll(root, job, capsys, success=True)
    assert (root / line.split()[2]).stat().st_size == 1100008
    for kind in ('context', 'compact'):
        reply = hook.handle(root, 'OpenCode', dict(kind=kind, sessionID='ses_root', directory=str(root), parentID=None))
        assert len(json.dumps(reply).encode()) < 1048576 and 'word word' not in reply['text']


def test_bounded_refusal(root, monkeypatch):
    event = dict(kind='before', sessionID='root', id='id', tool='shell', agent='build', parentID=None,
                 input=dict(command='pwd'), codemode=False, directory=str(root))
    refusal = dict(permissionDecision='deny', permissionDecisionReason='界'*200000)
    monkeypatch.setattr(hook, 'pre_tool', lambda *args: dict(hookSpecificOutput=refusal))
    reply = hook.handle(root, 'OpenCode', event)
    assert reply['text'] and len(json.dumps(reply).encode()) < 1048576


@pytest.mark.parametrize('finished', ['builder'], indirect=True)
def test_branch_created(root, finished, capsys, monkeypatch):
    monkeypatch.setenv('REFS', json.dumps([dict(ref='refs/heads/i-1', object=dict(sha='a'*40))]))
    poll(root, finished[0], capsys)
    assert not ws.rows(root, 'seat.claimed')


@pytest.mark.parametrize('fate', ['failed', 'expired', 'dead'])
def test_free_reservation(root, start, monkeypatch, fate):
    import datetime
    from test_seat import reserve
    from wuwei import seat
    row, _ = reserve(root, start, role='sentinel-quality')
    job = row['data']['agent']
    if fate == 'expired':
        later = ws.now() + datetime.timedelta(hours=5)
        monkeypatch.setattr(ws, 'now', lambda: later)
    elif fate == 'dead':
        path = seat.folder(root, job)
        path.mkdir()
        (path / 'lock').touch()
    else:
        ws.record(root, 'seat.unconfirmed', dict(agent=job))
    other, _ = reserve(root, start, role='sentinel-quality', call='next')
    assert row['data']['path'] == other['data']['path']


@pytest.mark.parametrize('fault', ['link', 'root', 'readonly', 'missing'])
def test_verdict_parent(root, start, capsys, fault, monkeypatch):
    from test_seat import reserve, candidate, admitted
    from wuwei import seat
    file = root / admitted()['path']
    file.parent.mkdir(parents=True)
    if fault == 'missing':
        file.touch()
    row, _ = reserve(root, start, role='sentinel-quality')
    job = row['data']['agent']
    folder = seat.folder(root, job)
    folder.mkdir()
    for kind in ('seat.started', 'seat.stopped'):
        ws.record(root, kind, dict(agent=job, role='sentinel-quality'))
    seat.stage(root, folder, row['data'], candidate())
    if fault == 'link':
        file.parent.symlink_to(file.parent.rename(root / 'other'))
    elif fault == 'root':
        alias = root / 'alias'
        alias.symlink_to(root)
        parent = ws._parent
        def redirect(base, path, exclusive=False):
            if path == file:
                return parent(alias, alias / path.relative_to(base), exclusive)
            return parent(base, path, exclusive)
        monkeypatch.setattr(ws, '_parent', redirect)
    elif fault == 'missing':
        file.unlink()
    else:
        file.parent.chmod(0o500)
    poll(root, job, capsys)
    assert not (folder / 'claim').exists() and not ws.rows(root, 'seat.claimed')


@pytest.mark.parametrize('finished', ['builder', 'sentinel-quality'], indirect=True)
def test_reason_limit(root, finished, monkeypatch, capsys):
    from wuwei import seat
    def fail(*args, **kwargs):
        raise ValueError('x'*20000 + '\nsecond')
    if (finished[1] / 'report').exists():
        monkeypatch.setattr(seat, 'target', fail)
        assert poll(root, finished[0], capsys) == 'WUWEI: ' + 'x'*300 + '\n'
    else:
        monkeypatch.setattr(hook, '_finish', lambda *args, **kwargs: 'x'*20000)
        data = ws.rows(root, 'seat.admitted')[0]['data']
        assert seat.publish(root, data, (finished[1] / 'candidate').read_text(encoding='utf-8')) == 'x'*300


@pytest.mark.parametrize('finished', ['builder'], indirect=True)
@pytest.mark.parametrize('name', ['work.bundle', 'report'])
def test_release_occupied(root, finished, capsys, name):
    job, folder = finished
    file = folder / 'released' / name
    file.parent.mkdir()
    file.write_bytes(b'held')
    assert 'occupied' in poll(root, job, capsys)
    assert not (folder / 'claim').exists() and file.read_bytes() == b'held'


def test_start_reason_limit(root, start, monkeypatch, capsys):
    from wuwei import __main__, seat
    def fail(*args, **kwargs):
        raise ValueError('x'*20000 + '\nsecond')
    monkeypatch.setattr(seat, 'admit', fail)
    assert __main__.main(start()[0]) == 2
    assert capsys.readouterr().err == 'WUWEI: ' + 'x'*300 + '\n'
