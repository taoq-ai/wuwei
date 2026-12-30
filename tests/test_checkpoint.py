import datetime
import os
import time

import pytest
import test_watch_wait
from conftest import claude_record, planned, write_plan
from test_day_end import HUMAN, PLUGIN, at, idle, turns
from test_handover import item
from test_hook import plan_one, stop
from test_plan import scores
from wuwei import __main__ as cli
from wuwei import board, gh, hook, plan, report, ws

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
    assert not any('checkpoint due' in line for line in watch('--extend', '1h', '--source', 'owner'))
    assert ws.rows(root, 'day.extended') and not marker(root).exists()
    watch('--ack', 'quiet')
    assert not any('checkpoint due' in line for line in watch('--record', 'summary'))
    old = marker(root)
    line, = offers(watch)
    assert all(word in line for word in (day, 'wuwei:steward', 'background', '/wuwei-close', 'step 3', 'sync'))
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


@pytest.mark.parametrize('boundary', ['read', 'create'])
def test_r6_midnight(root, watch, monkeypatch, boundary):
    old = land(root)
    today = land(root, 0, 'B')
    claude_record(root, 'plan.session', {'session': 's2'})
    before = at(23, 59) + datetime.timedelta(seconds=59)
    monkeypatch.setattr(ws, 'now', lambda: before)
    read, create = ws.retro_days, os.open

    def rollover(*args, **kwargs):
        if boundary == 'read':
            result = read(*args, **kwargs)
        elif 'checkpoint-' not in str(args[0]):
            return create(*args, **kwargs)
        monkeypatch.setattr(ws, 'now', lambda: before + datetime.timedelta(seconds=1))
        return result if boundary == 'read' else create(*args, **kwargs)

    monkeypatch.setattr(ws if boundary == 'read' else os, 'retro_days' if boundary == 'read' else 'open', rollover)
    assert not offers(watch)
    with ws.calling(('claude', 's2')):
        line, = offers(watch)
        assert f'{old}, {today}' in line


@pytest.mark.parametrize('args', [('--ack', ''), ('--record', ''), ('--source', 'owner'), ('--source', ''), ('--max', '')])
def test_r6_only_plain_watch_takes_offer(root, watch, args):
    day = land(root)
    assert not any('checkpoint due' in line for line in watch(*args))
    assert not marker(root).exists() and 'checkpoint due' in watch('--due')
    assert day in offers(watch)[0]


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
    assert f'description `retro {recent} --snapshot`' in line


def test_r2_replies_and_replays(root):
    land(root, 4, 'R-1', 'reply.owed')
    land(root, 3, 'R-1')
    first = land(root, 4)
    land(root, 3)
    land(root, 2, kind='item.open')
    last = land(root)
    assert ws.retro_days(root) == [first, last]


def test_r2_readd_reopens_done_item(root, watch, monkeypatch):
    for ago in (3, 1):
        with monkeypatch.context() as patch:
            patch.setattr(ws, 'now', lambda ago=ago: at(12) - datetime.timedelta(days=ago))
            assert plan.add(root, 'A', 'change', 'G-1', 'acme/app', 'light', scores())['status'] == 'open'
            plan.mark(root, 'A', 'done')
            day = ws.local_day()
            if ago == 3:
                retro(root, day, 13)
    assert day in offers(watch)[0]


@pytest.mark.parametrize('kind', ['item.open', 'item.updated'])
def test_r2_bad_reopen(root, kind):
    land(root, 9)
    day = land(root, 1)
    first, repeat = ws.rows(root, 'item.done')
    assert not ws.retro_days(root, [first, dict(first, kind=kind, ts=day), repeat])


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
    stamp = datetime.datetime.fromisoformat(ws.rows(root, 'item.done')[0]['ts']).timestamp()
    os.utime(path, (stamp, stamp))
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
    for module, name in [(board, 'compute'), (plan, 'mark'), (plan, 'lock')]:
        monkeypatch.setattr(module, name, lambda *a, **k: pytest.fail('reconciled'))
    assert cli.main(['report', '--day', day, '--snapshot']) == 0
    out = capsys.readouterr().out
    assert 'OPEN' in out and 'CLOSED' not in out
    write_plan(root, [item('CLOSED', status='done')])
    assert cli.main(['report', '--day', day, '--snapshot']) == 0
    assert 'CLOSED' not in capsys.readouterr().out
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


def launch(root, name, session='s1', prompt='Read yesterday.', description=''):
    payload = {'session_id': session, 'tool_name': 'Agent', 'cwd': str(root),
               'tool_input': {'subagent_type': name, 'prompt': prompt, 'description': description}}
    advice = hook.handle(root, 'PreToolUse', payload)
    hook.handle(root, 'PostToolUse', {**payload, 'tool_response': {'agentId': 'reader'}})
    return str(advice)


@pytest.mark.parametrize('name', ['other:steward', 'other:wuwei:steward'])
def test_r12_foreign_steward(root, watch, name):
    land(root)
    (root / ws.DIR / 'standards.md').write_text('Seat ceiling: 1\n')
    claude_record(root, 'seat.started', {'session': 's1', 'agent': 'a', 'role': 'builder'})
    assert 'over the ceiling' in launch(root, name)
    assert '2 seats running, over the ceiling' in str(board.compute(root))
    assert 'seat 3 running' in hook.crowded(root, {})
    assert offers(watch)


@pytest.mark.parametrize('name', ['steward', 'wuwei:steward', 'other:steward', 'wuwei:lead'])
def test_r12_stop_reminders(root, watch, name):
    land(root)
    plan_one(root)
    planned(root)
    assert offers(watch)
    launch(root, name)
    reminder = stop(root)
    if name in ('steward', 'wuwei:steward'):
        assert 'I-1: no pull request yet' in reminder['reason']
    else:
        assert reminder is None


@pytest.mark.parametrize('manual', [True, False])
def test_day_end_stop_waits_for_steward(root, watch, monkeypatch, manual):
    monkeypatch.setenv('WUWEI_DAY_END', '17:00')
    monkeypatch.setattr(ws, 'now', lambda: at(16, 59))
    prompt = str(report.close(root)) if manual else land(root)
    launch(root, 'wuwei:steward', prompt=prompt, description='' if manual else f'retro {prompt} --snapshot')
    monkeypatch.setattr(ws, 'now', lambda: at(17, 1))
    assert stop(root) is None and not ws.rows(root, 'day.ended')
    if manual:
        retro(root, ws.local_day(), 17)
    claude_record(root, 'seat.stopped', {'session': 's1', 'agent': 'reader'})
    assert ('/wuwei-close' in str(stop(root))) == (not manual)


def test_day_end_watch_excludes_automatic_steward(root, watch, monkeypatch):
    monkeypatch.setenv('WUWEI_DAY_END', '17:00')
    monkeypatch.setattr(ws, 'now', lambda: at(16, 59))
    day = land(root)
    line, = offers(watch)
    description = line.split('description `')[1].split('`')[0]
    launch(root, 'wuwei:steward', prompt=day, description=description)
    assert ws.rows(root, 'seat.started')[-1]['data']['auto_retro']
    monkeypatch.setattr(ws, 'now', lambda: at(17, 1))
    assert any('except the automatic steward' in line and '/wuwei-close' in line for line in watch())
    assert 'except the automatic steward' in (PLUGIN / 'skills/wuwei-watch/SKILL.md').read_text(encoding='utf-8')


@pytest.mark.parametrize('end', [None, '17:00'])
@pytest.mark.parametrize('instruction', [
    None, '{day}', 'Use snapshot for {day}, do not write report.md',
    'Automatic retro for {day}. Use --snapshot, do not read report.md.', '{day} do not read report.md',
])
def test_day_end_idle_counts_only_manual_steward(root, watch, capsys, monkeypatch, instruction, end):
    if end:
        monkeypatch.setenv('WUWEI_DAY_END', end)
    monkeypatch.setattr(ws, 'now', lambda: at(16, 59))
    turns(root, [(30, 'plan', HUMAN)], session='s1')
    manual = instruction is None
    if manual:
        launch(root, 'wuwei:steward', prompt=str(report.close(root)))
    else:
        day = land(root)
        assert day in offers(watch)[0]
        launch(root, 'wuwei:steward', prompt=instruction.format(day=day), description=f'retro {day} --snapshot')
    assert idle(capsys)[0] == 1
    monkeypatch.setattr(ws, 'now', lambda: at(17, 1))
    code, out = idle(capsys)
    assert code == (1 if manual else 0)
    assert ('full close due' in out) == (not manual)


@pytest.mark.parametrize('description', ['', 'retro {day}', 'retro --snapshot', 'retro 2026-02-31 --snapshot',
                                         'Read retro {day} --snapshot'])
def test_unmarked_steward_stays_busy(root, watch, capsys, monkeypatch, description):
    monkeypatch.setattr(ws, 'now', lambda: at(16, 59))
    turns(root, [(30, 'plan', HUMAN)], session='s1')
    day = land(root)
    assert day in offers(watch)[0]
    launch(root, 'steward', prompt=f'retro {day} --snapshot', description=description.format(day=day))
    monkeypatch.setattr(ws, 'now', lambda: at(17, 1))
    assert idle(capsys)[0] == 1


def test_r12_no_item_does_not_claim_none(root):
    plan.add(root, 'NONE', 'change', 'G-1', 'acme/app', 'light', scores())
    assert board.scope(root, ws.ledger(root))[0] == {'NONE'}
    launch(root, 'wuwei:steward', 's2')
    assert board.scope(root, ws.ledger(root))[0] == {'NONE'}


def test_r13_malformed_reply(root, watch):
    ws.record(root, 'reply.owed', {'id': ['A']})
    assert land(root) in offers(watch)[0]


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
    assert 'skip existing standards lines' in step and 'No housekeeping, summary, question or plan pass' in step
    assert 'printed description' in step and 'without asking the owner' in step
    text = ' '.join(steward().split())
    assert 'Include every named day even if a later retro exists' in text.split('2. Measure')[0]
    write = text.split('For an automatic retro,')[1].split('5. Defect')[0]
    assert "last named day's file, appending if it exists" in write
    assert 'earlier named day, write one line pointing to that retro' in write and 'append the line if the file exists' in write
    planner = (PLUGIN / 'charters/planner.md').read_text(encoding='utf-8')
    assert 'Copy the printed description exactly' in planner
    assert 'checkpoint due' in planner and 'outside the seat ceiling' in planner
    assert 'only on the dated' in planner and 'plain `wuwei watch`' in planner
