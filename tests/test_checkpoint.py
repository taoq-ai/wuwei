import datetime
import os
import time

import pytest
import test_watch_wait
from conftest import claude_record, write_plan
from test_day_end import HUMAN, PLUGIN, at, turns
from test_handover import item
from wuwei import __main__ as cli
from wuwei import board, gh, hook, plan, ws

watch = test_watch_wait.watch


@pytest.fixture(autouse=True)
def planner(root, fake, monkeypatch):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')
    monkeypatch.setattr(ws, 'now', lambda: at(12))
    claude_record(root, 'plan.session', {'session': 's1'})


def land(root, ago=1, key='A', kind='item.done'):
    then = ws.now() - datetime.timedelta(days=ago)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(ws, 'now', lambda: then)
        return ws.day_of(ws.record(root, kind, {'id': key})['ts'])


def offers(watch):
    return [line for line in watch() if line.startswith('checkpoint due:')]


def marker(root):
    return ws._cached(root, 'checkpoint-' + ws.local_day())


def test_r6_first_planner_per_local_day(root, watch, monkeypatch):
    day = land(root)
    claude_record(root, 'plan.session', {'session': 's2'})
    assert 'checkpoint due' in watch('--due')
    assert not marker(root).exists()
    watch('--ack', 'quiet')
    assert not any('checkpoint due' in line for line in watch('--record', 'summary'))
    old = marker(root)
    line, = offers(watch)
    assert all(word in line for word in (day, 'steward', 'background', '/wuwei-close', 'step 3', 'sync'))
    assert marker(root).read_bytes() == b''
    with ws.calling(('claude', 's2')):
        assert not offers(watch)
        assert 'checkpoint due' not in watch('--due')
        monkeypatch.setattr(ws, 'now', lambda: at(12) + datetime.timedelta(days=1))
        assert offers(watch) == [line]
        assert not offers(watch)
    os.utime(old, (1, 1))
    os.utime(marker(root), (1, 1))  # today's entry can be older than 24 hours
    board.compute(root)
    assert not old.exists() and marker(root).exists()
    # Even a stale absence check cannot grant the same day twice.
    path = marker(root)
    exists = type(path).exists
    monkeypatch.setattr(type(path), 'exists', lambda p: p != path and exists(p))
    assert not offers(watch)


def test_r9_no_lock_or_wakeup(root, watch, monkeypatch):
    day = land(root)
    elapsed = [0]
    monkeypatch.setattr(time, 'monotonic', lambda: sum(elapsed))
    monkeypatch.setattr(time, 'sleep', elapsed.append)
    assert watch('--wait') == [] and sum(elapsed) == 3600
    ledger = root / ws.DIR / 'ledger' / f'{ws.clone(root)}.jsonl'
    with plan.lock(root), ledger.open('a+') as handle, ws._locked(handle):
        for module, name in [(gh, 'run'), (board, 'compute'), (plan, 'mark'), (plan, 'lock'), (ws, 'record'), (ws, 'atomic_write'), (ws, '_locked')]:
            monkeypatch.setattr(module, name, lambda *a, **k: pytest.fail('unexpected read, write or lock'))
        line, = offers(watch)
        assert day in line


def test_r1_finished_days_only(root, watch):
    assert not offers(watch)
    land(root, 0)
    assert not offers(watch)
    old = land(root, 3, 'B')
    recent = land(root, 1, 'C')
    line, = offers(watch)
    assert line.startswith(f'checkpoint due: {old}, {recent}.')


def test_r2_replies_and_replays(root):
    land(root, 4, 'R-1', 'reply.owed')
    land(root, 3, 'R-1')
    first = land(root, 4)
    land(root, 3)
    land(root, 2, kind='item.open')
    last = land(root)
    assert ws.retro_days(root) == [first, last]


def retro(root, day, hour):
    path = root / ws.DIR / 'retro' / f'{day}.md'
    path.parent.mkdir(exist_ok=True)
    path.touch()
    stamp = datetime.datetime.fromisoformat(day).replace(hour=hour).timestamp()
    os.utime(path, (stamp, stamp))
    return path


def test_r3_landing_after_retro(root):
    day = land(root)
    assert ws.retro_days(root) == [day]
    path = retro(root, day, 13)
    assert not ws.retro_days(root)
    retro(root, day, 11)
    assert ws.retro_days(root) == [day]
    path.unlink()
    path.mkdir()
    assert ws.retro_days(root) == [day]


def test_r4_only_the_retro_settles(root, watch, monkeypatch, projects):
    day = land(root)
    turns(root, [(25, 'plan', HUMAN)], session='s1')
    assert offers(watch)
    watch('--ack', 'read')
    assert cli.main(['idle']) == 0
    today = land(root, 0, 'B')
    assert cli.main(['close']) == 0
    assert not offers(watch)
    monkeypatch.setattr(ws, 'now', lambda: at(12) + datetime.timedelta(days=1))
    assert ws.retro_days(root) == [day, today]
    retro(root, today, 13)
    assert ws.retro_days(root) == [day]
    assert day in offers(watch)[0]


def test_r5_week(root):
    land(root, 8)
    edge = land(root, 7, 'B')
    assert ws.retro_days(root) == [edge]


def test_r7_running_steward(root, watch):
    land(root)
    seat = {'session': 's2', 'agent': 'a', 'role': 'steward'}
    claude_record(root, 'seat.started', seat)
    assert 'checkpoint due' not in watch('--due')
    assert not offers(watch) and not marker(root).exists()
    claude_record(root, 'seat.stopped', seat)
    assert offers(watch)


@pytest.mark.parametrize('host,session', [('cli', None), ('claude', 'watch'), ('codex', 'p'), ('opencode', 'p'), ('claude', 's1')])
def test_r8_eligibility(root, watch, monkeypatch, host, session):
    land(root)
    with ws.calling((host, session)):
        if session == 'p':
            ws.record(root, 'plan.session', {'session': session})
            assert hook.planner(root)
        if session == 's1':
            monkeypatch.setenv('WUWEI_DAY_END', '12:00')
        assert 'checkpoint due' not in watch('--due')
        assert not offers(watch) and not marker(root).exists()


def test_r10_cache_link(root, watch):
    land(root)
    outside = root / 'outside'
    outside.mkdir()
    cache = root / ws.DIR / 'cache'
    cache.rename(root / 'old-cache')
    try:
        cache.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip('no directory links')
    assert not offers(watch) and not list(outside.iterdir())


def steward():
    return (PLUGIN / 'charters/steward.md').read_text(encoding='utf-8')


def test_r11_snapshot_never_reconciles(root, watch, monkeypatch, capsys):
    day = land(root)
    write_plan(root, [item('OPEN'), item('CLOSED', status='done')])
    for module, name in [(board, 'compute'), (plan, 'mark')]:
        monkeypatch.setattr(module, name, lambda *a, **k: pytest.fail('reconciled'))
    assert cli.main(['report', '--day', day, '--snapshot']) == 0
    out = capsys.readouterr().out
    assert 'OPEN' in out and 'CLOSED' not in out
    text = steward()
    assert '--snapshot' in text.split('2. Measure')[0]
    assert '--snapshot' in text.split('12. ')[1].split('\n\n')[0]
    assert '--snapshot' in text.splitlines()[-1]


def test_r12_ceiling(root):
    (root / ws.DIR / 'standards.md').write_text('Seat ceiling: 1\n')
    write_plan(root, [item('A', promise='ship', acceptance=['done'], lane='default')])

    def advice(role):
        result = hook.handle(root, 'PreToolUse', {'session_id': 's1', 'tool_name': 'Agent', 'cwd': str(root),
                             'tool_input': {'subagent_type': 'wuwei:' + role, 'prompt': 'Item: A' if role == 'builder' else ''}})
        assert 'deny' not in str(result)
        return 'over the ceiling' in str(result)

    claude_record(root, 'seat.started', {'session': 's1', 'agent': 'a', 'role': 'steward'})
    assert not advice('builder')
    claude_record(root, 'seat.started', {'session': 's1', 'agent': 'b', 'role': 'builder'})
    assert 'over the ceiling' not in str(board.compute(root))
    assert advice('builder') and not advice('steward')
    claude_record(root, 'seat.started', {'session': 's1', 'agent': 'c', 'role': 'builder'})
    assert '2 seats running, over the ceiling' in str(board.compute(root))


def test_r13_malformed_landings(root):
    day = land(root)
    row = ws.rows(root, 'item.done')[0]
    bad = [{'kind': 'item.done', 'data': {'id': 'A'}}, dict(row, ts='bad'), dict(row, ts=day + 'Z'),
           dict(row, ts=day), dict(row, data={}), dict(row, data={'id': ' '}), dict(row, data={'id': ['A']})]
    assert not ws.retro_days(root, bad)
    assert ws.retro_days(root, bad + [row]) == [day]


def test_r14_no_checkpoint_switch(watch):
    with pytest.raises(SystemExit) as exc:
        cli.main(['watch', '--checkpoint'])
    assert exc.value.code == 2


def test_r15_background_handoff():
    rules = (PLUGIN / 'skills/wuwei-rules/SKILL.md').read_text(encoding='utf-8').split('## Watch pass details')[1]
    step = ' '.join(rules.split('checkpoint due')[1].split('2. Owed')[0].split())
    assert all(word in step for word in ('background', 'never wait', 'only when your steward returns with the file written', '/wuwei-close', 'step 3', 'sync'))
    assert 'earlier named day, write one line' in ' '.join(steward().split())
    planner = (PLUGIN / 'charters/planner.md').read_text(encoding='utf-8')
    assert 'checkpoint due' in planner and 'outside the seat ceiling' in planner
