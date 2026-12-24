import json
from pathlib import Path

import pytest

import test_native_evidence
from conftest import HEAD, OLD, verdict_text
from wuwei import board, evidence, hook, plan, ws

native = test_native_evidence.native
report = test_native_evidence.report


def setup_seat(root, native, version, role='sentinel-quality', bad=''):
    stop, parent, child, save = native
    item = dict(id='I-1', promise='works', acceptance=['works'])
    items = [item, dict(item, id='I_1' if bad == 'collision' else 'I-2')]
    (root / '.wuwei/plan.json').write_text(json.dumps(dict(items=items)), encoding='utf-8')
    path = root / '.wuwei/verdicts/I-1/quality.md'
    path.parent.mkdir(parents=True)
    path.write_text(verdict_text(head=OLD if bad == 'file head' else HEAD) + '\n## Probes\n> works\n', encoding='utf-8')
    brief = f'Item: I-1\nRole: {role}\nHead: {HEAD}\n> works'
    text = f'Item: {"I-2" if bad == "item" else "I-1"}\nHead: {HEAD}\nVerdict file: .wuwei/verdicts/I-1/quality.md'
    report(native, text)
    stop['agent_type'] = child[0]['payload']['agent_role'] = role
    meta = child[0]['payload']
    call, result = parent[1]['payload'], parent[2]['payload']
    if version == 2:
        args = dict(agent_type=role, message='gAAAAexample', task_name='check2__i_1')
        meta['agent_path'] = '/root/check2__i_1'
        response = dict(task_name=meta['agent_path'])
        message = dict(type='agent_message', author='/root', recipient=meta['agent_path'],
                       content=[dict(type='encrypted_content', encrypted_content='other' if bad == 'token' else args['message'])])
    else:
        call.pop('namespace')
        meta.pop('agent_path')
        meta.pop('subagent_history_start_ordinal')
        meta['multi_agent_version'] = 'v1'
        args = dict(agent_type=role, message=brief, fork_context=False)
        response = dict(agent_id='other' if bad == 'result' else meta['id'])
        delivered = {'role': brief.replace(role, 'builder'), 'head': brief.replace(HEAD, OLD), 'brief': brief.replace('I-1', 'I-2')}
        message = dict(type='message', role='user', content=[dict(type='input_text', text=delivered.get(bad, brief))])
    call['arguments'] = json.dumps(args)
    result['output'] = json.dumps(response)
    child.insert(1, dict(type='response_item', ordinal=100, payload=message))
    if bad == 'latest':
        stop['last_assistant_message'] = 'previous'
    if bad == 'parent':
        meta['parent_thread_id'] = 'other'
    if bad == 'call':
        result['call_id'] = 'other'
    if bad == 'early':
        parent.pop()
    save()
    launch = dict(tool_name='collaborationspawn_agent' if version == 2 else 'spawn_agent', tool_input=args,
                  session_id='other' if bad == 'session' else stop['session_id'], tool_use_id=call['call_id'])
    return launch, result['output']


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('role', ['builder', 'sentinel-quality'])
def test_launch_and_stop(root, native, version, role):
    launch, result = setup_seat(root, native, version, role)
    assert 'permissionDecisionReason' not in str(hook.handle(root, 'PreToolUse', launch))
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    seat = ws.rows(root, 'seat.started')[0]['data']
    assert seat['item'] == 'I-1'
    assert seat['description'] == launch['tool_input'].get('task_name', '')
    hook.handle(root, 'SubagentStop', native[0])
    assert ws.rows(root, 'seat.stopped')[0]['data']['agent'] == seat['agent']
    if role != 'builder':
        assert ws.rows(root, 'attest')[0]['data']['head'] == HEAD
        assert evidence.gate_gaps(root, 'acme/app', 'I-1', ['quality'], HEAD, ref='acme/app#42') == []


def test_collision(root, native):
    launch, _ = setup_seat(root, native, 2, bad='collision')
    assert hook.codex(launch, 'PreToolUse', root)['tool_input']['prompt'] == ''
    assert 'task_name' in str(hook.handle(root, 'PreToolUse', launch))


@pytest.mark.parametrize('version,bad,reason', [
    (1, 'role', 'brief'), (1, 'head', 'brief'), (1, 'brief', 'brief'), (1, 'result', 'result'),
    (2, 'file head', 'head'), (2, 'token', 'token'), (2, 'item', 'item'), (2, 'latest', 'latest'),
    (2, 'call', 'call'), (2, 'early', 'result'), (2, 'session', 'launch'), (2, 'parent', 'parent')])
def test_unconfirmed(root, native, version, bad, reason):
    launch, result = setup_seat(root, native, version, bad=bad)
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    hook.handle(root, 'SubagentStop', native[0])
    assert not ws.rows(root, 'attest')
    assert reason in ws.rows(root, 'seat.unconfirmed')[-1]['data']['reason'].lower()


@pytest.mark.parametrize('bad', ['oversize', 'duplicate', 'fork', 'sender', 'recipient', 'report role', 'namespace', 'launch role',
                                 'wrong task', 'missing head', 'wrong seat', 'path', 'inherited', 'plan change', 'other session'])
def test_bad_proof(root, native, bad):
    stop, parent, child, save = native
    launch, result = setup_seat(root, native, 2)
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    args = launch['tool_input']
    if bad == 'duplicate':
        parent.append(dict(parent[-1], ordinal=95, payload=dict(parent[-1]['payload'], output=json.dumps(dict(task_name='/root/another')))))
    if bad == 'fork':
        child[0]['payload'].pop('subagent_history_start_ordinal')
    if bad == 'sender':
        child[1]['payload']['author'] = '/root/other'
    if bad == 'recipient':
        child[1]['payload']['recipient'] = '/root/other'
    if bad in ('report role', 'missing head'):
        text = stop['last_assistant_message']
        report(native, 'Role: builder\n' + text if bad == 'report role' else text.replace('Head:', 'Old:'))
    if bad == 'namespace':
        parent[1]['payload'].pop('namespace')
    if bad == 'launch role':
        args['agent_type'] = 'builder'
    if bad == 'wrong task':
        args['task_name'] = 'retry__i_1'
    if bad == 'wrong seat':
        hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    if bad == 'path':
        stop['agent_id'] = '/root/check2__i_1'
    if bad == 'inherited':
        parent[0]['payload']['subagent_history_start_ordinal'] = 90
    if bad == 'plan change':
        (root / '.wuwei/plan.json').write_text(json.dumps(dict(items=[dict(id='I_1')])), encoding='utf-8')
    if bad == 'other session':
        stop['session_id'] = 'unrelated'
    parent[1]['payload']['arguments'] = json.dumps(args)
    save()
    if bad == 'oversize':
        with Path(stop['agent_transcript_path']).open('r+b') as stream:
            stream.truncate((64 << 20) + 1)
    hook.handle(root, 'SubagentStop', stop)
    assert not ws.rows(root, 'attest')
    assert ws.rows(root, 'seat.unconfirmed')


def test_simultaneous_and_retry(root, native):
    stop, parent, child, save = native
    launch, result = setup_seat(root, native, 2)
    for n, task in enumerate(['review__i_2', 'retry__i_1']):
        args = dict(launch['tool_input'], task_name=task)
        output = json.dumps(dict(task_name='/root/' + task))
        parent.extend([dict(parent[1], ordinal=100+n*2, payload=dict(parent[1]['payload'], call_id=task, arguments=json.dumps(args))),
                       dict(parent[2], ordinal=101+n*2, payload=dict(parent[2]['payload'], call_id=task, output=output))])
        hook.handle(root, 'PostToolUse', dict(launch, tool_use_id=task, tool_input=args, tool_response=output))
    save()
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    hook.handle(root, 'SubagentStop', stop)
    assert ws.rows(root, 'attest')[0]['data']['agent'] == '/root/check2__i_1'


def test_item_drives_launch_checks(root, native):
    launch, result = setup_seat(root, native, 2, 'builder')
    (root / '.wuwei/standards.md').write_text('Seat ceiling: 1\nWIP limit: 1\n', encoding='utf-8')
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    assert board.queue(root, [], plan.items(root)) == (1, 1)
    assert 'held by session' in str(hook.handle(root, 'PreToolUse', dict(launch, session_id='other')))
    launch['tool_input']['task_name'] = 'another__i_2'
    advice = str(hook.handle(root, 'PreToolUse', launch))
    assert 'ceiling' in advice and 'table says' in advice


@pytest.mark.parametrize('bad', ['none', 'missing', 'blank', 'wrong role', 'wrong item', 'wrong head', 'file item', 'file gate',
                                 'wrong cid', 'no separator', 'user', 'damaged', 'over', 'missing parent'])
def test_evidence_edges(root, native, bad):
    stop, parent, child, save = native
    launch, result = setup_seat(root, native, 1 if bad in ('wrong head', 'wrong role', 'user') else 2)
    if bad == 'no separator':
        launch['tool_input']['task_name'] = 'i_1'
        assert 'task_name' in str(hook.handle(root, 'PreToolUse', launch))
        return
    if bad == 'none':
        child[0]['payload'].pop('subagent_history_start_ordinal')
        launch['tool_input']['fork_turns'] = 'none'
    if bad == 'wrong cid':
        parent[1]['payload']['call_id'] = parent[2]['payload']['call_id'] = 1
    if bad == 'wrong role':
        launch['tool_input']['message'] = launch['tool_input']['message'].replace('sentinel-quality', 'builder')
        child[1]['payload']['content'][0]['text'] = launch['tool_input']['message']
    if bad == 'wrong head':
        report(native, stop['last_assistant_message'].replace(HEAD, OLD))
    if bad == 'wrong item':
        launch['tool_input']['task_name'] = 'check2__i_2'
    if bad == 'user':
        child[1]['payload']['role'] = 'developer'
    if bad == 'blank':
        report(native, stop['last_assistant_message'].replace(HEAD, ''))
    if bad in ('file item', 'file gate'):
        path = root / '.wuwei/verdicts/I-1/quality.md'
        path.write_text(verdict_text(item='I-2' if bad == 'file item' else 'I-1', gate='goal' if bad == 'file gate' else 'quality')
                        + '\n## Probes\n> works\n', encoding='utf-8')
    parent[1]['payload']['arguments'] = json.dumps(launch['tool_input'])
    save()
    if bad == 'missing':
        Path(stop['agent_transcript_path']).unlink()
    if bad == 'missing parent':
        Path(stop['transcript_path']).unlink()
    if bad == 'damaged':
        Path(stop['transcript_path']).write_text('{', encoding='utf-8')
    if bad == 'over':
        with Path(stop['transcript_path']).open('r+b') as stream:
            stream.truncate((64 << 20) + 1)
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    hook.handle(root, 'SubagentStop', stop)
    if bad == 'none':
        assert ws.rows(root, 'attest')
    else:
        assert not ws.rows(root, 'attest')
        reason = ws.rows(root, 'seat.unconfirmed')[-1]['data']['reason']
        if bad == 'wrong head':
            assert reason == 'native report head differs'
        if bad == 'over':
            assert '64 MiB' in reason


def test_admitted_item_survives_plan_edit(root, native):
    launch, result = setup_seat(root, native, 2)
    hook.handle(root, 'PreToolUse', launch)
    (root / '.wuwei/plan.json').write_text(json.dumps(dict(items=[dict(id='I_1')])), encoding='utf-8')
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    assert ws.rows(root, 'seat.started')[0]['data']['item'] == 'I-1'
    hook.handle(root, 'SubagentStop', native[0])
    assert not ws.rows(root, 'attest')


def test_nested(root, native):
    stop, parent, child, save = native
    launch, _ = setup_seat(root, native, 2)
    parent[0]['payload'].update(agent_path='/root/planner', parent_thread_id='ancestor', subagent_history_start_ordinal=22)
    path = '/root/planner/check2__i_1'
    child[0]['payload']['agent_path'] = path
    child[1]['payload'].update(author='/root/planner', recipient=path)
    parent[2]['payload']['output'] = json.dumps(dict(task_name=path))
    save()
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=parent[2]['payload']['output']))
    hook.handle(root, 'SubagentStop', stop)
    assert ws.rows(root, 'attest')[0]['data']['agent'] == path


def test_v1_no_brief_or_quotes(root, native):
    launch, _ = setup_seat(root, native, 1)
    launch['tool_input']['message'] = 'Item: I-1'
    assert 'quote the acceptance' in str(hook.handle(root, 'PreToolUse', launch))
    del launch['tool_input']['message']
    assert hook.codex(launch, 'PreToolUse')['tool_input']['prompt'] == ''
    assert 'Item: <id>' in str(hook.handle(root, 'PreToolUse', launch))


def test_v1_namespace_keeps_plain_hook_name(root, native):
    launch, result = setup_seat(root, native, 1)
    native[1][1]['payload']['namespace'] = 'multi_agent_v1'
    native[-1]()
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    hook.handle(root, 'SubagentStop', native[0])
    assert ws.rows(root, 'attest')[0]['data']['agent'] == native[0]['agent_id']


def test_fork_without_boundary(root, native):
    launch, result = setup_seat(root, native, 2)
    native[1][0]['payload']['forked_from_id'] = 'some-ancestor'
    native[-1]()
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    hook.handle(root, 'SubagentStop', native[0])
    assert not ws.rows(root, 'attest')


def test_mismatched_gate_releases_its_seat(root, native):
    launch, result = setup_seat(root, native, 2, bad='item')
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    hook.handle(root, 'SubagentStop', native[0])
    assert not board.running(root)


def code_spawn(root, native, version, mode, role='sentinel-quality', fault='', ending=''):
    stop, parent, child, save = native
    launch, _ = setup_seat(root, native, version, role, 'item' if fault == 'report' else '')
    if fault == 'missing head':
        report(native, stop['last_assistant_message'].replace('Head:', 'Old:'))
    if ending:
        padded_report(native, ending)
    cid = 'exec-301f0404-a011-421c-b3ab-480610120037'
    launch['tool_use_id'] = cid
    args = launch['tool_input']
    if fault == 'repeat' and version == 1:
        args['message'] += f'\nRepeat these lines:\nItem: I-1\nHead: {HEAD}\nRole: {role}'
        child[1]['payload']['content'][0]['text'] = args['message']
    parent[0]['payload']['history_mode'] = mode
    parent[1]['payload'] = dict(type='custom_tool_call', name='exec', call_id='outer', input='spawn_agent({})')
    parent[2]['payload'] = dict(type='custom_tool_call_output', call_id='outer', output='spawn_agent')
    agent = stop['agent_id']
    if version == 1:
        result = dict(agent_id=agent, nickname='North')
        item = dict(type='CollabAgentToolCall', id=cid, tool='spawn_agent', status='completed',
                    sender_thread_id=stop['session_id'], receiver_thread_ids=[agent], prompt=args['message'],
                    receiver_agents=[dict(thread_id=agent, agent_role=role)])
    else:
        task = child[0]['payload']['agent_path']
        result = dict(task_name=task)
        args.update(message=f'Role: {role}\nItem: I-1\nHead: {HEAD}\n> works', fork_turns='all')
        if fault == 'repeat':
            args['message'] += f'\nRepeat these lines:\nItem: I-1\nHead: {HEAD}\nRole: {role}'
        child[1]['payload']['content'] = [dict(type='input_text', text=f'Message Type: NEW_TASK\nTask name: {task}\nSender: /root\nPayload:\n' + args['message'])]
        item = dict(type='SubAgentActivity', id=cid, kind='started', agent_thread_id=agent, agent_path=task)
    if mode == 'paginated':
        event = dict(type='item_completed', thread_id=stop['session_id'], item=item)
    elif version == 2:
        event = dict(item, type='sub_agent_activity', event_id=item.pop('id'))
    else:
        event = None
    if fault == 'sender': item['sender_thread_id'] = 'another'
    if fault == 'prompt': item['prompt'] = 'other'
    if fault == 'status': item['status'] = 'failed'
    if fault == 'receiver': item['receiver_thread_ids'] = ['other']
    if fault == 'receiver role': item['receiver_agents'][0]['agent_role'] = 'builder'
    if fault == 'outer': event['thread_id'] = 'another'
    if fault == 'call id': item['id'] = 'other'
    if fault == 'kind': item['kind'] = 'interacted'
    if fault == 'path': item['agent_path'] = '/root/different'
    if fault == 'uuid': item['agent_thread_id'] = 'other'
    if event and fault != 'script only':
        parent.insert(2, dict(type='event_msg', ordinal=87, payload=event))
        if fault == 'duplicate event':
            parent.insert(3, dict(type='event_msg', ordinal=88, payload=event))
    if fault == 'late brief':
        child.insert(1, dict(type='response_item', ordinal=90, payload=dict(type='message', role='user',
                      content=[dict(type='input_text', text='an earlier task')])))
    if fault == 'child':
        child[1]['payload']['content'][0]['text'] += '\nchanged'
    if fault == 'fork': args['fork_context'] = True
    if fault == 'unmarked': child[0]['payload'].pop('subagent_history_start_ordinal')
    save()
    if fault != 'pre':
        hook.handle(root, 'PreToolUse', launch)
    if fault == 'session': launch['session_id'] = 'second-session'
    if fault == 'different id': launch['tool_use_id'] = cid[:-1] + '9'
    if fault == 'different brief': args['message'] += '\nchanged'
    if fault == 'agent': result['agent_id'] = 'other'
    if fault != 'post':
        hook.handle(root, 'PostToolUse', dict(launch, tool_response=json.dumps(result)))
    hook.handle(root, 'SubagentStop', stop)


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('mode', ['legacy', 'paginated'])
@pytest.mark.parametrize('role', ['builder', 'sentinel-quality'])
def test_nested_spawn(root, native, version, mode, role):
    code_spawn(root, native, version, mode, role)
    assert not ws.rows(root, 'seat.unconfirmed')
    assert ws.rows(root, 'seat.stopped')[0]['data']['agent'] == ws.rows(root, 'seat.started')[0]['data']['agent']
    assert '> works' not in json.dumps(ws.ledger(root))
    if role != 'builder':
        assert ws.rows(root, 'attest')[0]['data']['head'] == HEAD


@pytest.mark.parametrize('version,mode,fault', [
    *((1, 'legacy', f) for f in ('pre', 'post', 'different id', 'different brief', 'child', 'agent', 'session', 'fork', 'report', 'late brief')),
    *((1, 'paginated', f) for f in ('sender', 'prompt', 'status', 'receiver', 'receiver role', 'outer', 'call id', 'script only', 'duplicate event')),
    *((2, 'paginated', f) for f in ('kind', 'path', 'uuid', 'script only', 'post', 'pre', 'child', 'unmarked')),
    (2, 'legacy', 'script only')])
def test_nested_refusal(root, native, version, mode, fault):
    code_spawn(root, native, version, mode, fault=fault)
    assert not ws.rows(root, 'attest')
    reason = ws.rows(root, 'seat.unconfirmed')[-1]['data']['reason']
    assert 'missing or ambiguous' not in reason
    if fault == 'report':
        assert 'report item' in reason


@pytest.mark.parametrize('reason', ['namespace', 'fork boundary', 'task name', 'result JSON', 'missing spawn call', 'duplicate result'])
def test_direct_diagnostic(root, native, reason):
    stop, parent, child, save = native
    launch, result = setup_seat(root, native, 2)
    if reason == 'namespace': parent[1]['payload']['namespace'] = 'other'
    if reason == 'fork boundary': child[0]['payload'].pop('subagent_history_start_ordinal')
    if reason == 'task name': parent[1]['payload']['arguments'] = json.dumps(dict(launch['tool_input'], task_name='other'))
    if reason == 'result JSON': parent[2]['payload']['output'] = '{'
    if reason == 'missing spawn call': parent.pop(1)
    if reason == 'duplicate result': parent.append(dict(parent[-1], ordinal=90))
    save()
    hook.handle(root, 'SubagentStop', stop)
    assert reason in ws.rows(root, 'seat.unconfirmed')[0]['data']['reason']


def test_retry_reads_only_changed_rollout(root, native, monkeypatch):
    stop, parent, child, save = native
    launch, result = setup_seat(root, native, 2)
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    path = Path(stop['transcript_path'])
    complete = path.read_text(encoding='utf-8')
    path.write_text(complete[:complete.rfind('\n', 0, -1)] + '\n', encoding='utf-8')
    reads, original = [], hook.native_rows
    def read(*args, **kwargs):
        reads.append(True)
        return original(*args, **kwargs)
    monkeypatch.setattr(hook, 'native_rows', read)
    monkeypatch.setattr(hook.time, 'sleep', lambda _: path.write_text(complete, encoding='utf-8'))
    hook.handle(root, 'SubagentStop', stop)
    assert ws.rows(root, 'attest') and len(reads) == 3


def test_native_retry_deadline(root, native, monkeypatch):
    launch, result = setup_seat(root, native, 1, bad='early')
    monkeypatch.setattr(hook.time, 'monotonic', iter([0, 3]).__next__)
    monkeypatch.setattr(hook.time, 'sleep', lambda _: pytest.fail('retry after deadline'))
    hook.handle(root, 'SubagentStop', native[0])
    assert 'result' in ws.rows(root, 'seat.unconfirmed')[0]['data']['reason']


def test_damaged_record_not_reparsed_on_retry(root, native, monkeypatch):
    stop = native[0]
    path = Path(stop['agent_transcript_path'])
    path.write_text('{', encoding='utf-8')
    reads, original = [], Path.open
    def track(file, *args, **kwargs):
        if file == path:
            reads.append(file)
        return original(file, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', track)
    hook.handle(root, 'SubagentStop', stop)
    assert len(reads) == 1
    assert 'damaged' in ws.rows(root, 'seat.unconfirmed')[0]['data']['reason']


def test_no_native_rows():
    with pytest.raises(ValueError, match='missing first native metadata'):
        hook.native_rows(None)


def padded_report(native, ending):
    report(native, f'Item: I-1{ending}\nHead: {HEAD}{ending}\nRole: sentinel-quality{ending}\nVerdict file: .wuwei/verdicts/I-1/quality.md')


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('nested', [False, True])
@pytest.mark.parametrize('ending', ['  ', '\r'])
def test_report_line_endings(root, native, version, nested, ending):
    if nested:
        code_spawn(root, native, version, 'paginated', ending=ending)
    else:
        launch, result = setup_seat(root, native, version)
        padded_report(native, ending)
        hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
        hook.handle(root, 'SubagentStop', native[0])
    assert ws.rows(root, 'attest')[0]['data']['head'] == HEAD


@pytest.mark.parametrize('version,lines,reason', [
    (1, '', 'brief head missing'),
    (1, f'Head: {HEAD}\nRepeat these lines:\nItem: I-1\nHead: {HEAD}\nRole: sentinel-quality', ''),
    (1, f'Head: {HEAD}\nHead: {OLD}', 'brief head repeated with different values'),
    (1, f'Head: {HEAD}\nRole: builder', 'brief role repeated with different values'),
    (1, 'Head: abc1234', 'brief head not a full sha'),
    (1, f'Head: `{HEAD}`', 'brief head not a full sha'),
    (1, f'  Head:\t{HEAD.upper()}  \r', ''),
    (2, '', 'report head missing'),
    (2, f'Please review Head: {HEAD}', 'report head missing'),
    (2, f'> Head: {HEAD}', 'report head missing'),
    (2, f'Head: {HEAD}\n> Head: {OLD}', ''),
    (2, f'Head: {HEAD}\n```\nItem: I-2\n```', 'report item repeated with different values'),
    (2, f'Head: {HEAD}\nRole: sentinel-quality\n**Role**: builder', 'report role repeated with different values'),
    (2, f'Head: `{HEAD}` extra', 'report head not a full sha'),
    (2, f'Head: **{HEAD}`', 'report head not a full sha'),
    (2, 'Head: abc1234', 'report head not a full sha'),
    (2, f'Head: {HEAD} extra', 'report head not a full sha'),
    (2, f'Head: {HEAD}\nHead: {OLD}', 'report head repeated with different values'),
    (2, f'Head: `{HEAD}`', ''),
    (2, f'**Head:** {HEAD}', ''),
    (2, f'Head: {HEAD}\nRole: `sentinel-quality`', ''),
    (2, f'Head: {HEAD}\n**Role:** builder', 'report role mismatch'),
    (2, f'  Head:\t{HEAD.upper()}  \n  Role:\tsentinel-quality  ', ''),
])
def test_native_labels(root, native, version, lines, reason):
    stop, parent, child, save = native
    launch, result = setup_seat(root, native, version)
    if version == 1:
        args = launch['tool_input']
        args['message'] = f'Item: I-1\n  Role:\tsentinel-quality  \n{lines}\n> works'
        parent[1]['payload']['arguments'] = json.dumps(args)
        child[1]['payload']['content'][0]['text'] = args['message']
        save()
    else:
        report(native, stop['last_assistant_message'].replace(f'Head: {HEAD}', lines))
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    hook.handle(root, 'SubagentStop', stop)
    if reason:
        assert not ws.rows(root, 'attest')
        assert ws.rows(root, 'seat.unconfirmed')[0]['data']['reason'] == 'native ' + reason
    else:
        assert ws.rows(root, 'attest')[0]['data']['head'] == HEAD


def test_nested_v2_needs_report_head(root, native):
    code_spawn(root, native, 2, 'legacy', fault='missing head')
    assert not ws.rows(root, 'attest')
    assert ws.rows(root, 'seat.unconfirmed')[0]['data']['reason'] == 'native report head missing'


def test_indented_wrong_item(root, native):
    launch, result = setup_seat(root, native, 1)
    report(native, native[0]['last_assistant_message'].replace('Item: I-1', '  Item: I-2'))
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    hook.handle(root, 'SubagentStop', native[0])
    assert not ws.rows(root, 'attest')
    assert ws.rows(root, 'seat.unconfirmed')[0]['data']['reason'] == 'native report item mismatch'


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('wrap', ['`', '**'])
@pytest.mark.parametrize('wrong', ['', 'item', 'role', 'head'])
def test_report_markup(root, native, version, wrap, wrong):
    launch, result = setup_seat(root, native, version)
    item = 'I-2' if wrong == 'item' else 'I-1'
    role = 'builder' if wrong == 'role' else 'sentinel-quality'
    head = OLD if wrong == 'head' else HEAD
    report(native, f'**Item:** {wrap}{item}{wrap}\n**Head**: {wrap}{head}{wrap}\nHead: {head}\n'
                   f'**Role:** {wrap}{role}{wrap}\nRole: {role}\nVerdict file: .wuwei/verdicts/I-1/quality.md')
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    hook.handle(root, 'SubagentStop', native[0])
    if wrong:
        assert not ws.rows(root, 'attest')
    else:
        assert ws.rows(root, 'attest')[0]['data']['head'] == HEAD


@pytest.mark.parametrize('version', [1, 2])
def test_nested_repeated_brief(root, native, version):
    code_spawn(root, native, version, 'legacy', fault='repeat')
    assert ws.rows(root, 'attest')[0]['data']['head'] == HEAD


def test_v1_brief_supplies_head(root, native):
    code_spawn(root, native, 1, 'legacy', fault='missing head')
    assert ws.rows(root, 'attest')[0]['data']['head'] == HEAD
