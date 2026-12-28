import json

import pytest

from conftest import write_plan
from wuwei import board, hook, plan, view
from wuwei.__main__ import main


def test_queue_in_another_lane(root, monkeypatch, capsys, fake):
    monkeypatch.chdir(root)
    monkeypatch.setenv('WUWEI_LANE', 'a')
    add = 'plan add I-1 work --repo acme/app --value 1 --time 1 --risk 1 --size 1 --promise ready --accept works'.split()
    assert main(add + ['--lane', 'b']) == 0
    assert main(add) == 0  # updating the item keeps its destination
    assert main(['plan']) == 0
    assert 'lane b' in capsys.readouterr().out
    monkeypatch.setenv('WUWEI_LANE', 'b')
    rows = board.compute(root)
    assert rows[0]['item'] == 'I-1' and rows[0]['lane'] == 'b'
    assert 'lane b' in board.text(rows)
    assert main(['plan', 'run', 'I-1', '--job', 'job.json']) == 0


def test_candidate_lanes(root, monkeypatch):
    monkeypatch.chdir(root)
    monkeypatch.setenv('WUWEI_LANE', 'a')
    path = root / 'items.json'
    candidates = [dict(id=i, title=i, value=1, time=1, risk=1, size=1) for i in ('X', 'Y')]
    candidates[1]['lane'] = 'c'
    path.write_text(json.dumps(candidates))
    assert main(['plan', 'add', '--from', str(path)]) == 0
    assert {i['id']: i['lane'] for i in plan.items(root)} == {'X': 'a', 'Y': 'c'}
    assert main(['plan', 'add', '--from', str(path), '--lane', 'b']) == 0
    assert {i['lane'] for i in plan.items(root)} == {'b'}


def test_builder_only_in_planning_lane(root, monkeypatch):
    monkeypatch.setenv('WUWEI_LANE', 'a')
    plan.add(root, 'I-1', 'work', 'G-1', '', 'light', dict(value=1, time=1, risk=1, size=1), promise='ready', acceptance=['works'])

    def launch(role='wuwei:builder', prompt='Build\nItem: i-1'):
        data = {'subagent_type': role, 'prompt': prompt}
        result = hook.handle(root, 'PreToolUse', {'tool_name': 'Agent', 'tool_input': data, 'session_id': 's'})
        return (result or {}).get('hookSpecificOutput', {})

    assert 'permissionDecision' not in launch()
    monkeypatch.setenv('WUWEI_LANE', 'b')
    denied = launch()
    assert denied.get('permissionDecision') == 'deny'
    assert 'lane a' in denied['permissionDecisionReason']
    assert launch('builder', '- **Item:** `I-1`')['permissionDecision'] == 'deny'
    assert 'permissionDecision' not in launch('sentinel-quality', 'Item: i-1\n> works')
    assert launch(prompt='No item here')['permissionDecision'] == 'deny'
    assert launch(prompt='Read the example Item: i-1')['permissionDecision'] == 'deny'


def test_job_refusal_leaves_item_untouched(root, monkeypatch, capsys):
    monkeypatch.chdir(root)
    write_plan(root, [dict(id='X', lane='a', status='parked')])
    monkeypatch.setenv('WUWEI_LANE', 'b')
    assert main(['plan', 'run', 'x', '--job', 'job.json']) == 2
    assert 'lane a' in capsys.readouterr().err
    assert plan.items(root) == [dict(id='X', lane='a', status='parked')]
    assert main(['plan', 'run', 'x', '--reason', 'checked']) == 2
    assert 'plan restore x' in capsys.readouterr().err
    assert main(['plan', 'restore', 'x']) == 0
    assert main(['plan', 'run', 'x', '--reason', 'checked']) == 0


def test_legacy_items_stay_in_default_lane(root, monkeypatch):
    monkeypatch.chdir(root)
    write_plan(root, [dict(id='X', status='open', promise='ready', acceptance=['works']), dict(id='Y', status='done')])
    monkeypatch.setenv('WUWEI_LANE', 'b')
    assert main(['plan', 'run', 'X', '--job', 'job.json']) == 2
    monkeypatch.delenv('WUWEI_LANE')
    assert main(['plan', 'run', 'X', '--job', 'job.json']) == 0
    assert [(i['id'], i['status'], i['lane']) for i in plan.items(root)] == [('X', 'open', 'default'), ('Y', 'done', 'default')]


def test_unrelated_sync_does_not_outdate_a_lane_transfer(root):
    old = dict(id='X', changed='2025-01-01')
    write_plan(root, [old])
    assert plan.merge(root, json.dumps(dict(items=[old, dict(id='Y')])))
    assert plan.find(root, 'X')['changed'] == old['changed']
    moved = dict(old, changed='2025-01-02', lane='red')
    assert plan.merge(root, json.dumps(dict(items=[moved])))
    assert plan.find(root, 'X')['lane'] == 'red'
    assert plan.find(root, 'Y')['lane'] == 'default'


def test_hosted_registration_checks_lane(root, monkeypatch, capsys):
    monkeypatch.chdir(root)
    item = dict(id='H', status='open', host='session', lane='red')
    write_plan(root, [item])
    monkeypatch.setenv('WUWEI_LANE', 'blue')
    assert main(['plan', 'session', 'H', 'other']) == 2
    assert 'lane red' in capsys.readouterr().err
    assert plan.items(root) == [item] and not board.running(root, hosted=True)
    monkeypatch.setenv('WUWEI_LANE', 'red')
    assert main(['plan', 'session', 'H', 'own']) == 0


def test_bad_candidate_lane_rejected_before_import(root, monkeypatch, capsys):
    monkeypatch.chdir(root)
    path = root / 'items.json'
    first = dict(id='X', title='work', value=1, time=1, risk=1, size=1)
    path.write_text(json.dumps([first, dict(first, id='Y', lane=7)]))
    assert main(['plan', 'add', '--from', str(path)]) == 2
    assert 'lane' in capsys.readouterr().err and not plan.items(root)


@pytest.mark.parametrize('tool', ['Agent', 'Task', 'spawn_agent', 'collaborationspawn_agent'])
@pytest.mark.parametrize('item', ['OP/42', 'OP:42', 'OP.', '#42', 'OP*42', 'APP 42'])
def test_builder_uses_full_planned_id(root, monkeypatch, tool, item):
    write_plan(root, [dict(id='APP', lane='blue'), dict(id='OP', lane='blue'), dict(id=item, lane='red')])
    monkeypatch.setenv('WUWEI_LANE', 'blue')
    brief = f'Item: {item}'
    data = dict(agent_type='builder', message=brief) if 'spawn' in tool else dict(subagent_type='builder', prompt=brief)
    result = hook.handle(root, 'PreToolUse', dict(tool_name=tool, tool_input=data))
    assert result and result['hookSpecificOutput']['permissionDecision'] == 'deny'
    assert 'lane red' in result['hookSpecificOutput']['permissionDecisionReason']


@pytest.mark.parametrize('tool', ['Agent', 'Task', 'spawn_agent', 'collaborationspawn_agent'])
def test_builder_lane_check_fails_closed_on_unreadable_plan(root, tool):
    (root / '.wuwei' / 'plan.json').write_text('{')
    data = dict(agent_type='builder', message='Item: X') if 'spawn' in tool else dict(subagent_type='builder', prompt='Item: X')
    result = hook.handle(root, 'PreToolUse', dict(tool_name=tool, tool_input=data))
    assert result and result['hookSpecificOutput']['permissionDecision'] == 'deny'
    assert 'plan.json' in result['hookSpecificOutput']['permissionDecisionReason']


def test_session_lane_is_isolated(monkeypatch):
    assert plan.session_lane() == 'default'
    monkeypatch.setenv('WUWEI_LANE', '')
    assert plan.session_lane() == 'default'


def test_reply_lane_survives_plan_and_board_views(root, monkeypatch, fake):
    monkeypatch.setenv('WUWEI_LANE', 'red')
    reply = plan.owe(root, 'thread', 'question', 'reader')
    monkeypatch.setenv('WUWEI_LANE', 'blue')
    assert plan.find(root, reply['id'])['lane'] == 'red'
    assert 'lane red' in board.text(board.compute(root))
    page, summary, _ = view.render(root)
    assert 'lane red' in page and 'lane red' in summary


def test_importing_an_unstamped_item_does_not_make_it_newer(root):
    write_plan(root, [])
    assert plan.merge(root, json.dumps(dict(items=[dict(id='Y')])))
    assert plan.merge(root, json.dumps(dict(items=[dict(id='Y', changed='2025-01-02', lane='red')])))
    assert plan.find(root, 'Y')['lane'] == 'red'


@pytest.mark.parametrize('brief', [
    '', 'See Item: I-1', 'Item:', 'Item:I-1', 'Item:  I-1', 'Item: missing', 'Item: I-1 more',
    'Item: I-1\nItem: APP', '**Item:**\nItem: I-1', 'Item: `APP 42`',
    '**Item: OP.**', 'Item: OP., followed by prose', 'Item: OP..', 'Item: OP/42.',
    '- **Item:** `I-1`', *['Item: I-1' + mark for mark in '!?…,，。.'],
])
def test_unknown_builder_item_cannot_launch_or_claim_a_seat(root, monkeypatch, brief):
    write_plan(root, [dict(id=i, lane='red') for i in ('I-1', 'APP 42', 'OP.', 'OP/42')] +
                     [dict(id=i, lane='blue') for i in ('APP', 'OP')])
    data = dict(subagent_type='builder', prompt=brief)
    payload = dict(tool_name='Agent', tool_input=data, session_id='B')
    for lane in ('red', 'blue'):
        monkeypatch.setenv('WUWEI_LANE', lane)
        out = hook.handle(root, 'PreToolUse', payload)
        assert out and out['hookSpecificOutput']['permissionDecision'] == 'deny'
        reason = out['hookSpecificOutput']['permissionDecisionReason']
        assert 'Item:' in reason and len(reason.splitlines()) == 1
    hook.handle(root, 'PostToolUse', dict(payload, tool_response=dict(agentId='bad')))
    assert [s['item'] for s in board.running(root)] == [None]


@pytest.mark.parametrize('item', ['I-1', 'APP 42', 'OP.'])
def test_builder_registration_and_duplicate_check_use_the_same_id(root, item):
    write_plan(root, [dict(id=item)])
    data = dict(subagent_type='builder', prompt=f'  Item: {item}  \nItem: {item}')
    payload = dict(tool_name='Agent', tool_input=data, session_id='A')
    hook.handle(root, 'PostToolUse', dict(payload, tool_response=dict(agentId='first')))
    assert [s['item'] for s in board.running(root)] == [item]
    for suffix in ('', '!', '?', '。'):
        data['prompt'] = f'Item: {item}{suffix}'
        out = hook.handle(root, 'PreToolUse', dict(payload, session_id='B'))
        assert out and out['hookSpecificOutput']['permissionDecision'] == 'deny'
        assert ('Item:' if suffix else 'session A') in out['hookSpecificOutput']['permissionDecisionReason']


def seat_call(tool, role, brief):
    data = dict(agent_type=role, message=brief) if 'spawn' in tool else dict(subagent_type=role, prompt=brief)
    if tool == 'collaborationspawn_agent' and role.startswith('sentinel-'):
        data['fork_turns'] = 'none'
    return dict(tool_name=tool, tool_input=data, session_id='A')


@pytest.mark.parametrize('tool', ['Agent', 'Task', 'spawn_agent', 'collaborationspawn_agent'])
def test_foreign_builder_gets_lane_even_when_held(root, monkeypatch, tool):
    write_plan(root, [dict(id='X', lane='red', promise='ready', acceptance=['works'])])
    call = seat_call(tool, 'builder', 'Item: X')
    monkeypatch.setenv('WUWEI_LANE', 'red')
    hook.handle(root, 'PostToolUse', dict(call, tool_response=dict(agentId='first', agent_id='first')))
    other = dict(call, session_id='B')
    assert 'session A' in str(hook.handle(root, 'PreToolUse', other))
    monkeypatch.setenv('WUWEI_LANE', 'blue')
    out = hook.handle(root, 'PreToolUse', other)['hookSpecificOutput']
    assert out['permissionDecision'] == 'deny'
    assert 'lane red' in out['permissionDecisionReason'] and 'after' not in out['permissionDecisionReason']


@pytest.mark.parametrize('tool', ['Agent', 'Task', 'spawn_agent', 'collaborationspawn_agent'])
@pytest.mark.parametrize('item', ['OP/42', 'OP:42', 'OP.', '#42', 'OP*42', 'OP 42'])
@pytest.mark.parametrize('prefix', ['', 'Review '])
def test_gate_quotes_and_holds_full_item(root, tool, item, prefix):
    write_plan(root, [dict(id='OP', acceptance=['prefix']), dict(id=item, lane='red', acceptance=['full'])])
    wrong = seat_call(tool, 'sentinel-quality', f'{prefix}Item: {item}\n> prefix')
    assert '> full' in str(hook.handle(root, 'PreToolUse', wrong))
    call = seat_call(tool, 'sentinel-quality', f'{prefix}Item: {item}\n> full')
    assert 'permissionDecision' not in str(hook.handle(root, 'PreToolUse', call))
    hook.handle(root, 'PostToolUse', dict(call, tool_response=dict(agentId='first', agent_id='first')))
    assert [s['item'] for s in board.running(root)] == [item]
    assert 'session A' in str(hook.handle(root, 'PreToolUse', dict(call, session_id='B')))


@pytest.mark.parametrize('tool', ['Agent', 'Task', 'spawn_agent', 'collaborationspawn_agent'])
@pytest.mark.parametrize('broken', ['{', '{}', '{"items":[null]}', '{"items":[{"id":"OP"}]}'])
def test_builder_survives_failed_plan_read(root, tool, broken):
    write_plan(root, [dict(id='OP/42', promise='ready', acceptance=['works'])])
    path = root / '.wuwei/plan.json'
    original = path.read_bytes()
    call = seat_call(tool, 'builder', 'Item: OP/42')
    assert 'permissionDecision' not in str(hook.handle(root, 'PreToolUse', call))
    path.write_text(broken)
    gate = seat_call(tool, 'sentinel-quality', 'Item: OP/42\n> works')
    assert hook.handle(root, 'PreToolUse', gate)['hookSpecificOutput']['permissionDecision'] == 'deny'
    hook.handle(root, 'PostToolUse', dict(call, tool_response=dict(agentId='first', agent_id='first')))
    other = dict(call, session_id='B')
    assert hook.handle(root, 'PreToolUse', other)['hookSpecificOutput']['permissionDecision'] == 'deny'
    assert path.read_text() == broken
    path.write_bytes(original)
    assert [s['item'] for s in board.running(root)] == ['OP/42']
    assert 'session A' in str(hook.handle(root, 'PreToolUse', other))


def test_builder_conversion_error_refuses_launch(root, monkeypatch):
    monkeypatch.setattr(hook, 'codex', lambda payload, event: 1 / 0)
    call = seat_call('spawn_agent', 'builder', 'Item: X')
    assert hook.handle(root, 'PreToolUse', call)['hookSpecificOutput']['permissionDecision'] == 'deny'


@pytest.mark.parametrize('brief', ['Item: OP/42!', 'Item: OP/42\nItem: OP', '**Item: OP/42**', 'see Item: OP/42!'])
def test_gate_requires_one_known_item(root, brief):
    write_plan(root, [dict(id='OP'), dict(id='OP/42')])
    call = seat_call('Agent', 'sentinel-quality', brief)
    assert hook.handle(root, 'PreToolUse', call)['hookSpecificOutput']['permissionDecision'] == 'deny'


def test_gate_prefers_its_item_line_to_an_inline_reference(root):
    write_plan(root, [dict(id='X', acceptance=['works']), dict(id='Y', acceptance=['other'])])
    call = seat_call('Agent', 'sentinel-quality', 'Review Item: Y\nItem: X\n> works')
    assert 'permissionDecision' not in str(hook.handle(root, 'PreToolUse', call))


def test_numeric_candidate_cannot_hide_the_plan(root, monkeypatch, capsys):
    monkeypatch.chdir(root)
    write_plan(root, [dict(id='X', lane='red')])
    path = root / 'items.json'
    path.write_text(json.dumps([dict(id=42, title='work', value=1, time=1, risk=1, size=1)]))
    assert main(['plan', 'add', '--from', str(path)]) == 2
    error = capsys.readouterr().err
    assert 'id' in error.lower() and len(error.splitlines()) == 1
    assert plan.find(root, 'X', strict=True)['lane'] == 'red'
