import json
from pathlib import Path

import pytest

import test_native_evidence
from conftest import HEAD, OLD, verdict_text
from wuwei import board, evidence, hook, plan, ws

native = test_native_evidence.native
report = test_native_evidence.report


def setup_seat(root, native, version, role='sentinel-quality', bad='', fresh=False):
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
    if fresh:
        if version == 2:
            args['fork_turns'] = 'none'
        else:
            del args['fork_context']
        args.update(model='requested-model', reasoning_effort='high')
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


@pytest.mark.parametrize('options,allowed', [
    ({}, False), (dict(fork_turns='all'), False), (dict(fork_turns='none'), True),
    (dict(fork_turns='none', fork_context=True), False), (dict(fork_turns='none', fork_context=False), True),
])
def test_plain_v2_gate(root, native, options, allowed):
    stop, parent, child, save = native
    launch, result = setup_seat(root, native, 2)
    launch['tool_name'] = 'spawn_agent'
    args = launch['tool_input']
    args.update(options, message=f'Role: sentinel-quality\nItem: I-1\nHead: {HEAD}\n> works')
    parent[1]['payload']['arguments'] = json.dumps(args)
    child[1]['payload']['content'] = [dict(type='input_text', text=args['message'])]
    save()
    out = str(hook.handle(root, 'PreToolUse', launch))
    if 'permissionDecision' not in out:
        hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
        hook.handle(root, 'SubagentStop', stop)
    gaps = evidence.gate_gaps(root, 'acme/app', 'I-1', ['quality'], HEAD, ref='acme/app#42')
    if allowed:
        assert ws.rows(root, 'attest') and not gaps
    else:
        assert not ws.rows(root, 'attest') and 'quality' in str(gaps)
        assert 'fork_turns: "none"' in out


def test_lookup_can_quote_gate_role(root, native):
    launch, _ = setup_seat(root, native, 2)
    launch['tool_input'].update(agent_type='explorer', message='Find this example:\nRole: sentinel-quality')
    assert 'permissionDecision' not in str(hook.handle(root, 'PreToolUse', launch))


@pytest.mark.parametrize('version,options', [
    (2, {}), (2, dict(fork_turns='all')), (2, dict(fork_turns=3)), (2, dict(fork_turns=None)),
    (1, dict(fork_context=False, fork_turns='all')), (1, dict(fork_context=True)), (1, dict(fork_context=0)),
])
@pytest.mark.parametrize('brief_only', [False, True])
def test_gate_needs_fresh_history(root, native, version, options, brief_only):
    launch, _ = setup_seat(root, native, version)
    launch['tool_use_id'] = 'exec-301f0404-a011-421c-b3ab-480610120037'
    args = launch['tool_input']
    if brief_only:
        args['message'] = f"Role: {args.pop('agent_type')}\nItem: I-1\n> works"
    args.update(options)
    out = hook.handle(root, 'PreToolUse', launch)['hookSpecificOutput']
    assert out['permissionDecision'] == 'deny'
    setting = 'fork_turns: "none"' if version == 2 else 'fork_context: false'
    assert setting in out['permissionDecisionReason'] and len(out['permissionDecisionReason'].splitlines()) == 1
    assert not ws.rows(root, 'spawn.hook')


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('role', ['builder', 'sentinel-quality'])
def test_launch_and_stop(root, native, version, role):
    launch, result = setup_seat(root, native, version, role, fresh=role != 'builder')
    assert 'permissionDecisionReason' not in str(hook.handle(root, 'PreToolUse', launch))
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    seat = ws.rows(root, 'seat.started')[0]['data']
    assert seat['item'] == 'I-1'
    assert seat['description'] == launch['tool_input'].get('task_name', '')
    hook.handle(root, 'SubagentStop', native[0])
    assert ws.rows(root, 'seat.stopped')[0]['data']['agent'] == seat['agent']
    if role != 'builder':
        assert (seat['asked'], seat['effort']) == ('requested-model', 'high')
        assert ws.rows(root, 'attest')[0]['data']['head'] == HEAD
        assert evidence.gate_gaps(root, 'acme/app', 'I-1', ['quality'], HEAD, ref='acme/app#42') == []


def test_collision(root, native):
    launch, _ = setup_seat(root, native, 2, bad='collision', fresh=True)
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
        launch['tool_input']['fork_turns'] = 'none'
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


def code_spawn(root, native, version, mode, role='sentinel-quality', fault='', ending='', edit=None):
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
        args.update(message=f'Role: {role}\nItem: I-1\nHead: {HEAD}\n> works', fork_turns='all' if role == 'builder' or fault == 'unmarked' else 'none')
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
    if edit:
        edit(args)
    save()
    if fault in ('fork', 'unmarked'):  # Pre-upgrade launch, paired with the real PostToolUse below.
        with ws.calling(ws.event_caller(launch, 'PreToolUse')):
            payload = hook.codex(launch, 'PreToolUse', root)
            hook.spawn_hook(root, payload, payload['tool_input'])
    elif fault != 'pre':
        hook.handle(root, 'PreToolUse', launch)
    if fault == 'session': launch['session_id'] = 'second-session'
    if fault == 'different id': launch['tool_use_id'] = cid[:-1] + '9'
    if fault == 'different brief': args['message'] += '\nchanged'
    if fault == 'agent': result['agent_id'] = 'other'
    if fault != 'post':
        hook.handle(root, 'PostToolUse', dict(launch, tool_response=json.dumps(result)))
    return hook.handle(root, 'SubagentStop', stop)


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
    if fault in ('fork', 'unmarked'):
        assert 'fork boundary missing' in reason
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
    (1, f'Head: `{HEAD}`', ''),
    (1, f'  Head:\t{HEAD.upper()}  \r', ''),
    (2, '', 'report head missing'),
    (2, f'Please review Head: {HEAD}', 'report head missing'),
    (2, f'> Head: {HEAD}', 'report head missing'),
    (2, f'Head: {HEAD}\n> Head: {OLD}', ''),
    (2, f'Head: {HEAD}\n```\nItem: I-2\n```', 'report item repeated with different values'),
    (2, f'Head: {HEAD}\nRole: sentinel-quality\n**Role**: builder', 'report role repeated with different values'),
    (2, f'Head: `{HEAD}` extra', 'report head missing'),
    (2, f'Head: **{HEAD}`', 'report head not a full sha'),
    (2, 'Head: abc1234', 'report head not a full sha'),
    (2, f'Head: {HEAD} extra', 'report head missing'),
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

def direct(root, native, version, edit, readable=False):
    stop, parent, child, save = native
    launch, result = setup_seat(root, native, version)
    args = launch['tool_input']
    if readable and version == 2:
        args['message'] = f'Item: I-1\nRole: sentinel-quality\nHead: {HEAD}\n> works'
        child[1]['payload']['content'] = [{'type': 'input_text', 'text': args['message']}]
    call = parent[1]['payload']
    edit(args)
    call['arguments'] = json.dumps(args)
    save()
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    return hook.handle(root, 'SubagentStop', stop)


def refusal(root):
    assert not ws.rows(root, 'attest')
    return ws.rows(root, 'seat.unconfirmed')[-1]['data']['reason']


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('order', [1, -1])
@pytest.mark.parametrize('route', ['nested', 'direct', 'readable'])
def test_sibling_result(root, native, version, order, route):
    def edit(args):
        parent = native[1]
        n = 81 if order == 1 else 91
        rows = [
            {
                'type': 'response_item',
                'ordinal': n,
                'payload': {
                    'type': 'function_call',
                    'name': 'spawn_agent',
                    'call_id': 'another',
                    'arguments': json.dumps({'agent_type': 'builder'}),
                },
            },
            {
                'type': 'response_item',
                'ordinal': n + 1,
                'payload': {
                    'type': 'function_call_output',
                    'call_id': 'another',
                    'output': 'agent limit reached' if order == 1 else 'tool call rejected by user',
                },
            },
        ]
        i = 1 if order == 1 else len(parent)
        parent[i:i] = rows

    if route == 'nested':
        code_spawn(root, native, version, 'legacy', edit=edit)
    else:
        direct(root, native, version, edit, route == 'readable')
    assert ws.rows(root, 'attest')


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('field', ['item', 'role', 'head', 'text'])
def test_delivered_field(root, native, version, field):
    def edit(args):
        text = args['message']
        native[2][1]['payload']['content'][0]['text'] = text.replace(
            {'item': 'I-1', 'role': 'sentinel-quality', 'head': HEAD, 'text': 'works'}[field], 'other'
        )

    direct(root, native, version, edit, True)
    assert 'brief ' + field in refusal(root)


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('brief', [False, True])
@pytest.mark.parametrize('style', ['- {}: {}', '| {} | {} |', '1. **{}:** {}'])
@pytest.mark.parametrize('key,value', [('Item', 'I-2'), ('Role', 'builder'), ('Head', OLD)])
def test_stated_fields(root, native, version, brief, style, key, value):
    def edit(args):
        if brief:
            args['message'] += '\n' + style.format(key, value)
            native[2][1]['payload']['content'][0]['text'] = args['message']
        else:
            report(native, native[0]['last_assistant_message'] + '\n' + style.format(key, value))

    direct(root, native, version, edit, brief)
    assert key.lower() in refusal(root)


@pytest.mark.parametrize('style', ['* {}: {}', '| {} | {} |'])
def test_report_rows(root, native, style):
    def edit(args):
        report(
            native,
            style.format('Item', 'I-1')
            + '\n'
            + style.format('Head', HEAD)
            + '\nVerdict file: .wuwei/verdicts/I-1/quality.md',
        )

    direct(root, native, 2, edit)
    assert ws.rows(root, 'attest')


@pytest.mark.parametrize('version', [1, 2])
def test_last_stamp(root, native, monkeypatch, version):
    stop = native[0]
    launch, result = setup_seat(root, native, version)
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    path = Path(stop['agent_transcript_path'])
    body = path.read_text(encoding='utf-8')
    path.write_text('{', encoding='utf-8')

    def elapsed():
        yield 0
        path.write_text(body, encoding='utf-8')
        yield 3

    monkeypatch.setattr(hook.time, 'monotonic', elapsed().__next__)
    hook.handle(root, 'SubagentStop', stop)
    assert ws.rows(root, 'attest')


@pytest.mark.parametrize('route', ['claude', 'companion', 'direct1', 'direct2', 'nested1', 'nested2'])
@pytest.mark.parametrize('form', [
    'one', 'relative', 'quote', 'two', 'fence', 'second', 'prose', 'fenced', 'tilde', 'indent',
    '**Verdict file:** {}', '**Verdict file**: {}', '**Verdict file: {}**', '- Verdict file: {}',
    'verdict file: {}', 'Verdict File: {}', 'Verdict file: {} extra', '`Verdict file: {}`',
    'Verdict file: [my file]({})', 'Verdict file:\n{}', '| Verdict file | {} |', '### Verdict file: {}',
    'Verdict file:\u00a0{}', 'Verdict file : {}', 'Verdict file: `{}`', 'Verdict file: [file]({})',
    'Verdict file: {}.', 'Verdict file: ../other/{}', '    Verdict file: {}',
    *['Verdict file: {}' + end for end in ('\u00a0', '\v', '\f', '\x85', '\u2028', '\u2029', '\r\r', '\r\n')],
])
def test_exactly_one_verdict_file(root, monkeypatch, request, route, form):
    from conftest import launched
    from test_companion import records

    path = root / '.wuwei/verdicts/I-1/quality.md'
    if route == 'companion':
        payload, path = records(root, monkeypatch)

    def answer():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(verdict_text(verdict='FIX') + '\n## Probes\n> works\n', encoding='utf-8')
        other = path.with_name('other.md')
        other.write_text(path.read_text(encoding='utf-8'), encoding='utf-8')
        line = f'Verdict file: {other}\n'
        if '{}' in form:
            return '```\n' + line + '```\n' + form.format(path)
        if form in ('fenced', 'tilde', 'indent'):
            marker = {'fenced': '```', 'tilde': '~~~', 'indent': '    ```'}[form]
            return f'{marker}\nVerdict file: {path}\n{marker}'
        if form == 'prose':
            return f'Verdict file: {path}\nReviewed.'
        prefix = {
            'one': '',
            'relative': f'Verdict file: {path.relative_to(root)}\n',
            'quote': '> ' + line,
            'second': '',
            'two': line,
            'fence': '```\n' + line + '```\n',
        }[form]
        return prefix + f'Verdict file: {path}' + ('\nVerdict file: missing.md' if form == 'second' else '')

    if route == 'claude':
        payload = launched(
            {
                'session_id': 's1',
                'agent_id': 'gate',
                'agent_type': 'sentinel-quality',
                'last_assistant_message': answer(),
            }
        )
        out = hook.handle(root, 'SubagentStop', payload)
    elif route == 'companion':
        (file,) = ws.SESSIONS.rglob('*.jsonl')
        rows = [json.loads(line) for line in file.read_text(encoding='utf-8').splitlines()]
        rows[-1]['payload']['content'][0]['text'] = answer()
        file.write_text('\n'.join(map(json.dumps, rows)), encoding='utf-8')
        out = hook.handle(root, 'PostToolUse', payload)
    else:
        seat = request.getfixturevalue('native')

        def edit(args):
            report(seat, f'Item: I-1\nHead: {HEAD}\n' + answer())

        version = int(route[-1])
        out = (
            code_spawn(root, seat, version, 'legacy', edit=edit)
            if route.startswith('nested')
            else direct(root, seat, version, edit)
        )
    if form not in ('one', 'relative', 'quote', 'prose'):
        assert not ws.rows(root, 'attest')
        assert 'only your own' in str(out) and 'one plain line' in str(out)
        fixed = f'Item: I-1\nHead: {HEAD}\nVerdict file: {path}'
        if route == 'claude':
            payload = launched(dict(payload, last_assistant_message=fixed, agent_transcript_path=''))
            hook.handle(root, 'SubagentStop', payload)
        elif route == 'companion':
            rows[-1]['payload']['content'][0]['text'] = fixed
            file.write_text('\n'.join(map(json.dumps, rows)), encoding='utf-8')
            hook.handle(root, 'PostToolUse', payload)
        else:
            report(seat, fixed)
            hook.handle(root, 'SubagentStop', seat[0])
    (row,) = ws.rows(root, 'attest')
    assert row['data']['verdict'] == 'FIX' and row['data']['path'] == path.relative_to(root).as_posix()


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('fault', ['version', 'history', 'fork', 'grandchild', 'ambiguous', 'regular'])
def test_shape(root, native, monkeypatch, version, fault):
    stop, parent, child, _save = native

    def edit(args):
        if fault == 'version':
            child[0]['payload']['multi_agent_version'] = 'v3'
        if fault == 'history':
            parent[0]['payload']['history_mode'] = 'future'
        if fault == 'fork':
            args['fork_context' if version == 1 else 'fork_turns'] = 'future'
        if fault == 'grandchild':
            parent[0]['payload']['id'] = child[0]['payload']['parent_thread_id'] = 'other'
        if fault == 'ambiguous':
            parent.extend(
                [
                    dict(row, ordinal=i, payload=dict(row['payload'], call_id='second'))
                    for i, row in enumerate(parent[1:], 90)
                ]
            )
        if fault == 'regular':
            path = Path(stop['agent_transcript_path'])
            original = Path.is_file
            monkeypatch.setattr(Path, 'is_file', lambda p: p != path and original(p))

    direct(root, native, version, edit)
    assert {'grandchild': 'parent', 'ambiguous': 'multiple', 'regular': 'unreadable'}.get(fault, fault) in refusal(root)


@pytest.mark.parametrize('fault', ['latest', 'digest', 'path'])
def test_proven_path(root, native, fault):
    if fault == 'digest':
        code_spawn(root, native, 2, 'legacy', fault='child')
    else:
        launch, result = setup_seat(root, native, 2, bad='latest')
        if fault == 'path':
            native[1][2]['payload']['output'] = '{}'
            native[-1]()
        hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
        hook.handle(root, 'SubagentStop', native[0])
    assert bool(board.running(root)) == (fault == 'path')


def test_plain_prefix(root, native):
    def edit(args):
        args['message'] = 'gAAAAx\n' + args['message']
        native[2][1]['payload']['content'][0]['text'] = args['message']
        launch = {'tool_name': 'collaborationspawn_agent', 'tool_input': args}
        assert not hook.codex(launch, 'PreToolUse', root).get('_sealed')

    direct(root, native, 2, edit, True)
    assert ws.rows(root, 'attest')


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('fault', ['session', 'order', 'unknown', 'fork', 'type'])
def test_nested_proof(root, native, monkeypatch, version, fault):
    original = ws.ledger

    def read(folder):
        rows = original(folder)
        receipts = [row for row in rows if row['kind'] == 'spawn.hook']
        if len(receipts) == 2:
            if fault == 'session':
                for row in receipts:
                    row['session'] = 'another'
            if fault == 'order':
                rows.reverse()
            if fault == 'fork':
                for row in receipts:
                    row['data']['fresh'] = None
        return rows

    monkeypatch.setattr(ws, 'ledger', read)

    def edit(args):
        if fault == 'type':
            native[1][2]['payload']['item']['type'] = 'other'

    code_spawn(root, native, version, 'other' if fault == 'unknown' else 'paginated', edit=edit)
    assert {'unknown': 'history', 'fork': 'fork', 'type': 'event'}.get(fault, 'spawn') in refusal(root)


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('style', ['- {}: {}', '| {} | {} |'])
def test_readable_rows(root, native, version, style):
    def edit(args):
        args['message'] = '\n'.join(
            [
                style.format('Item', 'I-1'),
                style.format('Head', HEAD),
                style.format('Role', 'sentinel-quality'),
                '> works',
                '> Item: I-2',
            ]
        )
        native[2][1]['payload']['content'][0]['text'] = args['message']

    direct(root, native, version, edit, True)
    assert ws.rows(root, 'attest')


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize(
    'fault',
    [
        'duplicate id',
        'result JSON',
        'duplicate result',
        'unknown history',
        'unknown version',
        'thread',
        'event',
        'boundary',
    ],
)
def test_parent_proof(root, native, version, fault):
    stop, parent, child, _save = native

    def edit(args):
        if fault == 'duplicate id':
            parent.insert(2, dict(parent[1], ordinal=87))
        if fault == 'duplicate result':
            parent.append(dict(parent[2], ordinal=90))
        if fault == 'result JSON':
            parent[2]['payload']['output'] = 'unreadable'
        if fault == 'unknown history':
            child[0]['payload']['history_mode'] = 'future'
        if fault == 'unknown version':
            parent[0]['payload']['multi_agent_version'] = 'future'
        if fault == 'thread':
            child[0]['payload']['thread_source'] = 'user'
        if fault == 'event':
            stop['hook_event_name'] = 'Stop'
        if fault == 'boundary':
            child[0]['payload']['subagent_history_start_ordinal'] = True

    direct(root, native, version, edit)
    assert refusal(root)


def test_receipts_arrive_on_retry(root, native, monkeypatch):
    original = ws.ledger
    attempts = []

    def read(folder):
        rows = original(folder)
        if any(r['kind'] == 'seat.started' for r in rows) and not attempts:
            attempts.append(True)
            return [r for r in rows if r['kind'] != 'spawn.hook']
        return rows

    monkeypatch.setattr(ws, 'ledger', read)
    code_spawn(root, native, 2, 'paginated')
    assert attempts and ws.rows(root, 'attest')


def test_quoted_item_is_not_a_launch(root, native):
    launch, _ = setup_seat(root, native, 1)
    launch['tool_input']['message'] = '> Item: I-1\n> works'
    assert 'Item: <id>' in str(hook.handle(root, 'PreToolUse', launch))


def test_unproven_parent_path(root, native):
    def edit(args):
        native[1][0]['payload']['agent_path'] = '/root/planner'
        native[2][1]['payload']['author'] = '/root/planner'

    direct(root, native, 2, edit)
    assert 'parent path' in refusal(root)
    assert board.running(root)


def test_sealed_seat_roles(root):
    data = {'tool_name': 'collaborationspawn_agent', 'tool_input': {'agent_type': 'steward', 'message': 'gAAAAabc='}}
    assert not hook.codex(data, 'PreToolUse', root).get('_sealed')


def test_mixed_receipts(root, native, monkeypatch):
    original = ws.ledger

    def read(folder):
        rows = original(folder)
        for row in rows:
            if row['kind'] == 'spawn.hook' and row['data']['agent'] is None:
                row['data']['fresh'] = False
        return rows

    monkeypatch.setattr(ws, 'ledger', read)
    code_spawn(root, native, 1, 'legacy')
    assert 'do not pair' in refusal(root)


def test_uuid_is_not_a_path(root, native):
    def edit(args):
        native[0]['agent_id'] = native[2][0]['payload']['agent_path']
    direct(root, native, 2, edit)
    assert 'UUID' in refusal(root)
    assert board.running(root)


def test_planned_and_advisory_item_lines():
    data = {'agent_type': 'builder', 'subagent_type': 'builder', 'prompt': 'Read Item: I-1.'}
    assert hook.asked(data)[0] is None
    data.update(agent_type='steward', subagent_type='steward')
    assert hook.asked(data)[0] == 'I-1'
    assert hook.asked({'subagent_type': 'sentinel-quality', 'prompt': 'Read Item: I-1'})[0] == 'I-1'


@pytest.mark.parametrize('bad', ['id', 'status', 'result'])
def test_direct_pair_is_required(root, native, bad):
    def edit(args):
        parent = native[1]
        if bad == 'id':
            parent[2]['payload']['call_id'] = 'another'
        elif bad == 'status':
            parent[2]['payload']['output'] = 'agent limit reached'
        else:
            parent[2]['payload']['output'] = '{}'

    direct(root, native, 2, edit)
    assert 'result' in refusal(root)


@pytest.mark.parametrize('name,old', [('item', 'I-1'), ('role', 'sentinel-quality'), ('head', HEAD), ('text', 'works')])
def test_nested_delivered_field(root, native, name, old):
    def edit(args):
        native[2][1]['payload']['content'][0]['text'] = args['message'].replace(old, 'other')

    code_spawn(root, native, 1, 'paginated', edit=edit)
    assert 'brief ' + name in refusal(root)


@pytest.mark.parametrize('version', [1, 2])
def test_inline_gate_brief_item(root, native, version):
    def edit(args):
        args['message'] = '> Item: I-2\nReview ' + args['message']
        native[2][1]['payload']['content'][0]['text'] = args['message']

    direct(root, native, version, edit, True)
    assert ws.rows(root, 'attest')


def test_inline_report_item_is_prose(root, native):
    def edit(args):
        report(native, 'Review ' + native[0]['last_assistant_message'])

    direct(root, native, 2, edit)
    assert 'report item missing' in refusal(root)


FORMS = ['{}: {}', '- {}: {}', '2. {}: {}', '**{}**: {}', '**{}:** {}', '- **{}: {}**',
         '*{}: {}*', '`{}: {}`', '| {} | {} |', '{} | {}', '{}: `{}`', '```\n{}: {}\n```']
FIELDS = [('Item', 'I-1', 'I-2'), ('Role', 'sentinel-quality', 'builder'), ('Head', HEAD, OLD)]


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('nested', [False, True])
@pytest.mark.parametrize('brief', [False, True])
@pytest.mark.parametrize('agree', [False, True])
@pytest.mark.parametrize('name,right,other', FIELDS)
@pytest.mark.parametrize('form', FORMS)
def test_field_forms(root, native, version, nested, brief, agree, name, right, other, form):
    def edit(args):
        extra = '\n' + form.format(name, right if agree else other)
        if brief:
            args['message'] += extra
            native[2][1]['payload']['content'][0]['text'] = args['message']
        else:
            report(native, native[0]['last_assistant_message'] + extra)
    if nested:
        code_spawn(root, native, version, 'legacy', edit=edit)
    else:
        direct(root, native, version, edit, brief)
    if agree:
        assert ws.rows(root, 'attest')
    elif nested and brief and name == 'Item':
        assert 'item' in ws.rows(root, 'refused')[0]['data']['reason']
        assert not ws.rows(root, 'attest')
    else:
        assert name.lower() in refusal(root)


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('role', ['builder', 'sentinel-quality'])
def test_results_and_findings(root, native, version, role):
    launch, result = setup_seat(root, native, version, role, fresh=role != 'builder')
    extra = '\n| Item | Result |\nRole | Result\nHead | Result\n| --- | --- |\n'
    extra += '- Item: I-2 was skipped because it is out of scope.\n- Role: builder failed the launch test.\n'
    extra += '- Head: abc was rejected.\n> **Item: I-2**\n> Role: builder\n> Head: abc'
    text = f'Item: I-1\nRole: {role}\nHead: {HEAD}\n> works' + extra
    args = launch['tool_input']
    args['message'] = text
    native[1][1]['payload']['arguments'] = json.dumps(args)
    native[2][1]['payload']['content'] = [{'type': 'input_text', 'text': text}]
    report(native, native[0]['last_assistant_message'] + extra)
    assert 'permissionDecision' not in str(hook.handle(root, 'PreToolUse', launch))
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    hook.handle(root, 'SubagentStop', native[0])
    assert ws.rows(root, 'seat.stopped')
    if role != 'builder':
        assert ws.rows(root, 'attest')


def test_generated_statements(root, native):
    from itertools import product
    setup_seat(root, native, 1)
    for (name, right, other), bullet, pipes, marker, part, cell, kind in product(
            FIELDS, ['', '+ ', '1) '], [False, True], ['', '*', '**', '_', '__', '`'],
            ['line', 'name', 'label', 'value'], [False, True], ['agree', 'other', 'sentence', 'quote', 'header']):
        def wrap(key, text, part=part, marker=marker):
            return marker + text + marker if key == part else text
        value = {'agree': right, 'sentence': other + ' was reviewed', 'header': 'Result'}.get(kind, other)
        label = wrap('label', wrap('name', name) + ('' if cell else ':'))
        line = wrap('line', label + (' | ' if cell else ' ') + wrap('value', value))
        line = bullet + (f'| {line} |' if pipes else line)
        if kind == 'quote':
            line = '> ' + line
        expected = set() if kind in ('sentence', 'quote') or (cell and kind == 'header') else {value}
        assert hook.native_values(line, name, root) == expected, line
        assert hook.native_values(f'{name}: {right}\n{line}', name, root) == expected | {right}, line


@pytest.mark.parametrize('version', [1, 2])
def test_ninth_read(root, native, monkeypatch, version):
    stop = native[0]
    launch, result = setup_seat(root, native, version)
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    path = Path(stop['agent_transcript_path'])
    body = path.read_text(encoding='utf-8')
    path.write_text('{', encoding='utf-8')
    def elapsed():
        yield from [0] * 9
        path.write_text(body, encoding='utf-8')
        yield 2
    monkeypatch.setattr(hook.time, 'monotonic', elapsed().__next__)
    hook.handle(root, 'SubagentStop', stop)
    assert ws.rows(root, 'attest')


@pytest.mark.parametrize('version', [1, 2])
def test_recorded_item(root, native, version):
    launch, result = setup_seat(root, native, version)
    if version == 2:
        text = f'Item: I-1\nRole: sentinel-quality\nHead: {HEAD}\n> works'
        native[1][1]['payload']['arguments'] = json.dumps(dict(launch['tool_input'], message=text))
        native[2][1]['payload']['content'] = [{'type': 'input_text', 'text': text}]
        native[-1]()
    launch['tool_input']['message'] = 'Item: I-2'
    report(native, native[0]['last_assistant_message'].replace('Item: I-1', 'Item: I-2'))
    hook.handle(root, 'PostToolUse', dict(launch, tool_response=result))
    hook.handle(root, 'SubagentStop', native[0])
    assert refusal(root) == 'native brief item mismatch'


@pytest.mark.parametrize('lead', ['Review Item: I-1', 'Item: OP 42'])
@pytest.mark.parametrize('other', ['', '\nRole | Result', '\nItem | I-2'])
def test_planned_brief(root, native, lead, other):
    from conftest import write_plan
    write_plan(root, [{'id': key} for key in ('I-1', 'I-2', 'OP 42')])
    data = {'subagent_type': 'sentinel-quality', 'agent_type': 'sentinel-quality', 'prompt': lead + other}
    expected = None if 'I-2' in other else hook.brief_item(lead)
    assert hook.asked(data, root)[0] == expected


@pytest.mark.parametrize('actor', ['builder', 'sentinel-quality'])
@pytest.mark.parametrize('tool', ['spawn_agent', 'collaborationspawn_agent'])
def test_launch_agreement(root, native, actor, tool):
    launch, _ = setup_seat(root, native, 1, actor)
    launch['tool_name'] = tool
    if tool == 'collaborationspawn_agent' and actor != 'builder':
        launch['tool_input']['fork_turns'] = 'none'
    launch['tool_input']['message'] += '\n- **Item: I-2**'
    assert 'item' in str(hook.handle(root, 'PreToolUse', launch))


@pytest.mark.parametrize('prefix', ['~~~\nsample\n~~~', '```py\n~~~\n```', '```\nVerdict file: own.md\n```'])
def test_plain_after_fence(root, prefix):
    assert hook.verdict_path(root, prefix + '\nVerdict file: own.md') == (root / 'own.md', 'own.md')


@pytest.mark.parametrize('prefix', ['````\n```', '~~~\n```', '- **Verdict file: own.md**', '- Verdict file: own.md', 'Verdict File: own.md'])
def test_plain_required(root, prefix):
    assert not hook.verdict_path(root, prefix + '\nVerdict file: own.md')


@pytest.mark.parametrize('value', ['`own.md`', '[own](own.md)', '**own.md**'])
def test_plain_path(root, value):
    assert not hook.verdict_path(root, 'Verdict file: ' + value)


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('where', ['child', 'launch'])
def test_role_key(root, native, version, where):
    def edit(args):
        if where == 'child':
            native[2][0]['payload'].pop('agent_role')
        else:
            args.pop('agent_type')
    direct(root, native, version, edit)
    assert 'role mismatch' in refusal(root)


@pytest.mark.parametrize('version', [1, 2])
def test_fenced_report_fields(root, native, version):
    def edit(args):
        previous = f'Item: I-2\nRole: builder\nHead: {OLD}\nVerdict file: previous.md'
        report(native, f"```\n{previous}\n```\n" + native[0]['last_assistant_message'])
    direct(root, native, version, edit)
    assert 'item repeated with different values' in refusal(root)


@pytest.mark.parametrize('end', ['\v', '\f', '\x85', '\u2028', '\u2029', '\r\r', '\r\n', '\x1c', '\x1d', '\x1e'])
def test_report_line_break(root, end):
    assert hook.verdict_path(root, f'Reviewed.{end}Verdict file: own.md{end}Done.')
    assert hook.native_values(f'Reviewed.{end}Role: builder{end}Done.', 'Role', root) == {'builder'}
