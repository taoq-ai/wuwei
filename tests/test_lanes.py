import json

from conftest import write_plan
from wuwei import board, hook, plan
from wuwei.__main__ import main


def test_queue_in_another_lane(root, monkeypatch, capsys, fake):
    monkeypatch.chdir(root)
    monkeypatch.setenv('WUWEI_LANE', 'a')
    add = 'plan add I-1 work --repo acme/app --value 1 --time 1 --risk 1 --size 1'.split()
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
    plan.add(root, 'I-1', 'work', 'G-1', '', 'light', dict(value=1, time=1, risk=1, size=1))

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
    assert 'permissionDecision' not in launch('sentinel-quality')
    assert 'permissionDecision' not in launch(prompt='No item here')
    assert 'permissionDecision' not in launch(prompt='Read the example Item: i-1')


def test_job_refusal_leaves_item_untouched(root, monkeypatch, capsys):
    monkeypatch.chdir(root)
    write_plan(root, [dict(id='X', lane='a', status='parked')])
    monkeypatch.setenv('WUWEI_LANE', 'b')
    assert main(['plan', 'run', 'x', '--job', 'job.json']) == 2
    assert 'lane a' in capsys.readouterr().err
    assert plan.items(root) == [dict(id='X', lane='a', status='parked')]
    assert main(['plan', 'run', 'x', '--reason', 'checked']) == 0


def test_legacy_items_stay_in_default_lane(root, monkeypatch):
    monkeypatch.chdir(root)
    write_plan(root, [dict(id='X', status='open'), dict(id='Y', status='done')])
    monkeypatch.setenv('WUWEI_LANE', 'b')
    assert main(['plan', 'run', 'X', '--job', 'job.json']) == 2
    monkeypatch.delenv('WUWEI_LANE')
    assert main(['plan', 'run', 'X', '--job', 'job.json']) == 0
    assert [(i['id'], i['status'], i['lane']) for i in plan.items(root)] == [('X', 'open', 'default'), ('Y', 'done', 'default')]
