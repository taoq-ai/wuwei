"""day-end: wuwei idle tells a host when nothing moves; an idle watch pass checkpoints, once a day with the retro; WUWEI_DAY_END
closes the day at a set time unless the owner extends it."""

import datetime
import json
from pathlib import Path

import pytest

from conftest import claude_record, make_pr, footer, write_plan
from test_ask import Posted, posted  # noqa: F401  (the fixture that answers issue and comment writes)
from test_ask_in import comment
from test_hook import stop
from wuwei import __main__ as cli
from wuwei import report, ws

PLUGIN = Path(__file__).resolve().parents[1]


def at(hour, minute=0):  # a local time today, as UTC like ws.now
    return datetime.datetime.combine(datetime.date.today(), datetime.time(hour, minute)).astimezone().astimezone(datetime.timezone.utc)


def turns(root, rows, session='p1'):
    """A planner session's transcript under ws.PROJECTS: (minutes ago, origin) rows, as Claude Code writes a human prompt
    (origin.kind human) and a /loop wake-up (turnOrigin scheduled, no origin)."""
    path = ws.PROJECTS / '-repo' / f'{session}.jsonl'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps({'type': 'user', 'timestamp': (ws.now() - datetime.timedelta(minutes=ago)).isoformat().replace('+00:00', 'Z'),
                                        'message': {'role': 'user', 'content': text}, **extra}) + '\n'
                            for ago, text, extra in rows), encoding='utf-8')
    claude_record(root, 'plan.session', {'session': session})


HUMAN, LOOP = {'origin': {'kind': 'human'}, 'turnOrigin': 'human'}, {'wakeupSource': 'schedule_wakeup', 'turnOrigin': 'scheduled'}
NOTE = {'origin': {'kind': 'task-notification'}, 'turnOrigin': 'task_notification'}


@pytest.fixture
def day(root, fake, monkeypatch):
    monkeypatch.chdir(root)
    monkeypatch.delenv('WUWEI_DAY_END', raising=False)
    return root


def idle(capsys):
    code = cli.main(['idle'])
    return code, capsys.readouterr().out


def test_only_watch_loop_turns_for_25_minutes_is_idle(day, capsys):
    write_plan(day, [{'id': 'P', 'title': 'p', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'standard', 'status': 'parked', 'reason': 'owner: scope: x'}])
    turns(day, [(25, '/wuwei-run', HUMAN), (20, '/wuwei-watch', LOOP), (10, '<task-notification>done</task-notification>', NOTE), (1, '/wuwei-watch', LOOP)])
    assert idle(capsys)[0] == 0
    turns(day, [(25, '/wuwei-run', HUMAN), (5, 'keep going', HUMAN), (1, '/wuwei-watch', LOOP)])
    code, out = idle(capsys)
    assert code == 1 and 'the owner wrote' in out


def test_no_readable_planner_transcript_is_unknown_not_idle_or_busy(day, capsys):  # a host then stops on its quiet-minutes fallback
    code, out = idle(capsys)
    assert code == 2 and out.startswith('unknown:') and 'unmeasured' in out


def test_a_running_seat_with_no_planner_transcript_is_busy(day, capsys):
    ws.record(day, 'seat.started', {'session': 'p1', 'agent': 'a1', 'role': 'builder', 'item': 'I-1'})
    code, out = idle(capsys)
    assert code == 1 and 'builder' in out and 'unmeasured' in out


def test_a_running_seat_is_not_idle_and_is_named(day, capsys):
    turns(day, [(30, '/wuwei-run', HUMAN)])
    ws.record(day, 'seat.started', {'session': 'p1', 'agent': 'a1', 'role': 'builder', 'item': 'I-1'})
    code, out = idle(capsys)
    assert code == 1 and 'builder' in out and 'I-1' in out


def test_ci_running_on_an_item_is_not_idle(day, fake, capsys):
    turns(day, [(30, '/wuwei-run', HUMAN)])
    write_plan(day, [{'id': 'I-1', 'title': 'a', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'standard', 'approved': True}])
    fake.prs['42'] = {**make_pr(body=footer('I-1')), 'statusCheckRollup': [{'name': 'test', 'status': 'IN_PROGRESS', 'conclusion': None}]}
    code, out = idle(capsys)
    assert code == 1 and 'I-1' in out and 'CI running' in out


def test_idle_checkpoints_then_the_full_close_once_a_day_after_the_end(day, monkeypatch, capsys):
    monkeypatch.setattr(ws, 'now', lambda: at(16))
    turns(day, [(30, '/wuwei-run', HUMAN)])
    code, out = idle(capsys)
    assert code == 0 and 'checkpoint: wuwei close, then wuwei sync' in out and 'full close' not in out
    assert cli.main(['close']) == 0 and (day / ws.DIR / 'days' / ws.local_day() / 'report.md').is_file()
    monkeypatch.setattr(ws, 'now', lambda: at(17, 30))
    assert 'full close due: run /wuwei-close' in idle(capsys)[1]
    (day / ws.DIR / 'retro').mkdir()
    (day / ws.DIR / 'retro' / f'{ws.local_day()}.md').write_text('# retro\n')  # the steward wrote it at the full close
    code, out = idle(capsys)
    assert code == 0 and 'checkpoint: wuwei close, then wuwei sync' in out and 'full close' not in out
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    (day / ws.DIR / 'retro' / f'{ws.local_day()}.md').unlink()
    assert 'full close' not in idle(capsys)[1]  # the set end, not 17:00


def test_the_watch_skill_ends_its_loop_and_checkpoints_when_idle():
    text = (PLUGIN / 'skills' / 'wuwei-watch' / 'SKILL.md').read_text()
    assert all(t in text for t in ('wuwei idle', 'CronDelete', '`wuwei close`', '`wuwei sync`', 'full close due', '/wuwei-close'))
    assert '`wuwei idle` exits 1 or 2, run a plan pass' in text and 'On exit 1 or 2, go on' in text  # 2 (unknown) is never an idle close
    close = (PLUGIN / 'skills' / 'wuwei-close' / 'SKILL.md').read_text()
    assert 'never stops a seat or answers an owner question' in close


def notice(posted):
    return [f for p, f in posted if p.endswith('/comments') and 'the day closes at' in f['body']]


def test_the_notice_posts_once_in_the_last_30_minutes(root, fake, posted, monkeypatch):  # noqa: F811
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    monkeypatch.setattr(ws, 'now', lambda: at(18, 20))
    assert cli.main(['watch']) == 0 and notice(posted) == []
    monkeypatch.setattr(ws, 'now', lambda: at(18, 35))
    assert cli.main(['watch']) == 0 and cli.main(['watch']) == 0
    [fields] = notice(posted)
    qid = ws.rows(root, 'ask.posted')[-1]['data']['id']
    assert all(f'`{label} {qid}`' in fields['body'] for label in ('Close at 19:00', 'Extend 1h', 'Extend 3h'))
    assert ws.rows(root, 'ask.posted')[-1]['data']['class'] == 'scope:'


def test_without_day_end_no_notice_and_no_stop_message(root, fake, posted, monkeypatch):  # noqa: F811
    monkeypatch.delenv('WUWEI_DAY_END', raising=False)
    monkeypatch.setattr(ws, 'now', lambda: at(18, 45))
    assert cli.main(['watch']) == 0 and notice(posted) == []
    monkeypatch.setattr(ws, 'now', lambda: at(23, 30))
    assert 'day ended' not in str(stop(root))


def test_an_owner_extend_answer_moves_the_end_once_and_names_the_comment(root, fake, monkeypatch, capsys):
    monkeypatch.chdir(root)
    monkeypatch.setenv('WUWEI_OWNER', 'the-owner')
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    ws.set_config(root, 'allow', 'owner-on-github')
    monkeypatch.setattr(ws, 'now', lambda: at(18, 40))
    question = f'scope: the day closes at 19:00 on {at(18, 40).astimezone().date().isoformat()}. Close then, or extend?'
    url = 'https://github.com/acme/app/issues/7#issuecomment-100'
    ws.record(root, 'ask.posted', {'id': 'q1', 'class': 'scope:', 'question': question, 'labels': ['Close at 19:00', 'Extend 1h', 'Extend 3h'],
                                   'url': url, 'repo': 'acme/app'})
    asked, later = at(18, 31).isoformat().replace('+00:00', 'Z'), at(18, 38).isoformat().replace('+00:00', 'Z')
    fake.issue_comments['7'] = [comment(100, 'weft-rnd[bot]', 'scope: question `q1`', at=asked, number=7),
                                comment(101, 'the-owner', 'Extend 1h q1', at=later, number=7)]
    assert cli.main(['watch']) == 0
    [row] = ws.rows(root, 'day.extended')
    assert row['data']['end'] == '20:00' and row['data']['source'] == 'https://github.com/acme/app/issues/7#issuecomment-101'
    assert f'{ws.day_end(root):%H:%M}' == '20:00' and 'moved to 20:00' in capsys.readouterr().out
    assert cli.main(['watch', '--extend', '3h', '--source', 'owner in the session: keep going']) == 2  # once a day
    assert len(ws.rows(root, 'day.extended')) == 1 and cli.main(['watch']) == 0 and len(ws.rows(root, 'day.extended')) == 1


def test_the_owner_saying_keep_going_is_recorded_with_its_source(day, monkeypatch):
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    monkeypatch.setattr(ws, 'now', lambda: at(18, 50))
    assert cli.main(['watch', '--extend', '1h']) == 2  # a source is required
    assert cli.main(['watch', '--extend', '3h', '--source', 'owner in the session at 18:50: keep going']) == 0
    assert [r['data']['end'] for r in ws.rows(day, 'day.extended')] == ['22:00'] and f'{ws.day_end(day):%H:%M}' == '22:00'


def test_past_the_end_the_planner_stop_says_close_once_after_its_seats(root, fake, monkeypatch):
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    monkeypatch.setattr(ws, 'now', lambda: at(18, 59))
    assert 'day ended' not in str(stop(root))
    monkeypatch.setattr(ws, 'now', lambda: at(19, 5))
    claude_record(root, 'seat.started', {'session': 's1', 'agent': 'a1', 'role': 'builder', 'item': 'I-1'})
    assert stop(root) is None  # running seats finish first
    claude_record(root, 'seat.stopped', {'session': 's1', 'agent': 'a1'})
    said = stop(root)
    assert said['decision'] == 'block' and 'the day ended at 19:00' in said['reason'] and '/wuwei-close' in said['reason']
    assert 'no new seats' in said['reason'] and 'day ended' not in str(stop(root))  # once
    assert stop(root, session='other', planner=False) is None


def test_past_the_end_with_the_retro_written_the_stop_says_nothing_of_it(root, fake, monkeypatch):
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    monkeypatch.setattr(ws, 'now', lambda: at(19, 5))
    (root / ws.DIR / 'retro').mkdir()
    (root / ws.DIR / 'retro' / f'{ws.local_day()}.md').write_text('# retro\n')
    assert 'day ended' not in str(stop(root))


@pytest.mark.parametrize('value', ['7pm', '24:00', '19:60', '9:00', ' ', '19:00:00'])
def test_a_day_end_that_is_not_hh_mm_turns_the_time_close_off_and_says_so(root, fake, posted, monkeypatch, capsys, value):  # noqa: F811
    monkeypatch.setenv('WUWEI_DAY_END', value)
    monkeypatch.setattr(ws, 'now', lambda: at(23, 50))
    assert cli.main(['watch']) == 0 and notice(posted) == [] and ws.day_end(root) is None and 'day ended' not in str(stop(root))
    assert ('is not HH:MM' in capsys.readouterr().out) is bool(value.strip()) and f'{ws.day_end(root, "17:00"):%H:%M}' == '17:00'


# Gate round 1 at 276179d


def test_a_handback_or_notification_naming_human_is_no_owner_message(day, capsys):  # quality M03, security
    peer = {'origin': {'kind': 'peer', 'handback': True}, 'turnOrigin': 'peer'}
    note = {'origin': {'kind': 'task-notification'}, 'turnOrigin': 'task_notification'}
    turns(day, [(25, '/wuwei-run', HUMAN), (5, 'report: the human owner must review hook.py', peer), (3, 'a human-readable summary', note),
                (2, 'human', {'origin': 'human'}), (1, '/wuwei-watch', LOOP)])
    assert idle(capsys)[0] == 0


@pytest.mark.parametrize('session', ['*', '?1', '[p]1', 'p1.jsonl', 'pé1', '../p1'])
def test_a_planted_session_id_never_globs_or_climbs_to_a_transcript(day, capsys, session):  # security: the session filter
    turns(day, [(1, 'go on', HUMAN)])  # p1 under ws.PROJECTS: the owner wrote a minute ago
    (day / ws.DIR / 'ledger').rename(day / ws.DIR / 'old')  # only the planted id names a session
    claude_record(day, 'plan.session', {'session': session})
    code, out = idle(capsys)
    assert code == 2 and 'unmeasured' in out and 'the owner wrote' not in out


def test_a_job_or_an_unreadable_board_keeps_idle_at_1(day, monkeypatch, capsys):  # quality M29, M30; goal
    from wuwei import board
    turns(day, [(30, '/wuwei-run', HUMAN)])
    for text in ('run: built; job running', 'acme/app unreadable: HTTP 502'):
        monkeypatch.setattr(board, 'rows', lambda root, t=text: [{'item': 'I-1', 'gaps': [{'text': t, 'actionable': False}]}])
        code, out = idle(capsys)
        assert code == 1 and text in out


def test_a_running_codex_job_keeps_idle_at_1(day, capsys):  # goal P5: a job registered with plan run --job
    turns(day, [(30, '/wuwei-run', HUMAN)])
    (day / 'jobs').mkdir()
    (day / 'jobs' / 'j1.json').write_text(json.dumps({'status': 'running'}))
    write_plan(day, [{'id': 'I-1', 'title': 'a', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'standard', 'approved': True, 'kind': 'run',
                      'job': 'jobs/j1.json'}])
    code, out = idle(capsys)
    assert code == 1 and 'job running' in out


def test_yesterdays_extension_and_notice_do_not_carry(root, fake, posted, monkeypatch):  # noqa: F811  quality M16, M20
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    yday = (at(12).astimezone().date() - datetime.timedelta(days=1)).isoformat()
    ws.record(root, 'day.extended', {'date': yday, 'hours': 3, 'end': '22:00', 'source': 'x'})
    ws.record(root, 'ask.posted', {'id': 'q0', 'class': 'scope:', 'question': f'scope: the day closes at 19:00 on {yday}. Close then, or extend?'})
    monkeypatch.setattr(ws, 'now', lambda: at(18, 35))
    assert f'{ws.day_end(root):%H:%M}' == '19:00'
    assert cli.main(['watch']) == 0 and len(notice(posted)) == 1


@pytest.mark.parametrize('hours', ['3', 3.0, True, None])
def test_an_extension_row_without_whole_hours_moves_nothing(day, monkeypatch, hours):  # security: ws.day_end's int check
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    monkeypatch.setattr(ws, 'now', lambda: at(18))
    ws.record(day, 'day.extended', {'date': ws.local_day(), 'hours': hours, 'end': '22:00', 'source': 'x'})
    assert f'{ws.day_end(day):%H:%M}' == '19:00'


def test_past_the_end_the_watch_says_no_new_seats_even_after_the_retro(root, fake, monkeypatch, capsys):  # goal 1, quality M17
    monkeypatch.chdir(root)
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    monkeypatch.setattr(ws, 'now', lambda: at(19, 5))
    capsys.readouterr()
    assert cli.main(['watch']) == 0 and 'start no new seats' in (out := capsys.readouterr().out) and '/wuwei-close' in out
    (root / ws.DIR / 'retro').mkdir()
    (root / ws.DIR / 'retro' / f'{ws.local_day()}.md').write_text('# retro\n')
    monkeypatch.setattr(ws, 'now', lambda: at(19, 50))
    assert cli.main(['watch']) == 0 and 'start no new seats' in (out := capsys.readouterr().out) and '/wuwei-close' not in out


def test_past_the_end_a_later_stop_never_nudges_new_work(root, fake, monkeypatch):  # goal 2
    write_plan(root, [{'id': 'I-2', 'title': 'b', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'approved': True}])
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    monkeypatch.setattr(ws, 'now', lambda: at(18, 50))
    claude_record(root, 'item.added', {'session': 's1', 'id': 'I-2'})
    assert 'I-2' in stop(root)['reason']  # before the end the nudge holds
    monkeypatch.setattr(ws, 'now', lambda: at(19, 5))
    assert 'the day ended' in stop(root)['reason']
    write_plan(root, [{'id': f'I-{n}', 'title': 'b', 'goal': 'G-1', 'repo': 'acme/app', 'tier': 'light', 'approved': True} for n in (2, 3)])
    monkeypatch.setattr(ws, 'now', lambda: at(19, 10))
    claude_record(root, 'item.added', {'session': 's1', 'id': 'I-3'})
    assert stop(root) is None  # I-3 is new work, and the day has ended


def test_a_checkpoint_before_the_end_still_gets_the_day_end_stop(root, fake, monkeypatch):  # quality M27: closed() after the day end
    monkeypatch.chdir(root)
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    monkeypatch.setattr(ws, 'now', lambda: at(18, 30))
    stop(root)
    assert cli.main(['close']) == 0
    monkeypatch.setattr(ws, 'now', lambda: at(19, 5))
    assert 'the day ended at 19:00' in stop(root)['reason']


@pytest.fixture(params=['America/Los_Angeles', 'UTC', 'Europe/Berlin', 'Asia/Tokyo'])
def zone(request, monkeypatch):
    """The host's time zone, pinned (TZ and time.tzset) and restored after, so the local day is tested the same on every host."""
    import time
    if not hasattr(time, 'tzset'):
        pytest.skip('time.tzset is POSIX only')
    monkeypatch.setenv('TZ', request.param)
    time.tzset()
    yield request.param
    monkeypatch.undo()
    time.tzset()


@pytest.mark.parametrize('hour, minute', [(0, 30), (8, 30), (12, 0), (16, 30), (19, 30), (23, 30)])
def test_a_close_counts_for_its_local_day_only_in_every_zone(root, fake, monkeypatch, zone, hour, minute):
    """arch rounds 1 and 2: the report, its retro (the steward names it by the report's folder) and the Stop keep one local day, also when
    the close runs after UTC midnight (an evening west of UTC, a morning east of it)."""
    monkeypatch.chdir(root)
    monkeypatch.setenv('WUWEI_DAY_END', '00:00')  # past the end all day: the Stop and idle read only the retro
    local = lambda d, h, m: datetime.datetime(2026, 12, d, h, m).astimezone().astimezone(datetime.timezone.utc)  # noqa: E731
    z = lambda d, h, m: local(d, h, m).isoformat().replace('+00:00', 'Z')  # noqa: E731
    for d, h, m in ((1, 23, 50), (2, 0, 10), (2, hour, minute), (3, 0, 10)):  # arch round 3: the report counts its local day's rows only
        monkeypatch.setattr(ws, 'now', lambda: local(d, h, m))
        ws.record(root, 'plan.pass', {'note': f'{d} {h}:{m}'})
    for n, d, h, m in ((8, 1, 23, 55), (9, 2, 0, 5), (10, 3, 0, 5)):
        fake.prs[str(n)] = {**make_pr(number=n, state='MERGED'), 'mergedAt': z(d, h, m), 'updatedAt': z(d, h, m)}
    monkeypatch.setattr(ws, 'now', lambda: local(2, hour, minute))
    assert ws.local_day() == '2026-12-02' and ws.retro_due(root)
    assert cli.main(['close']) == 0 and cli.main(['close']) == 0
    [folder] = [f.name for f in (root / ws.DIR / 'days').iterdir()]
    text = (root / ws.DIR / 'days' / folder / 'report.md').read_text()
    assert folder == '2026-12-02' and text.startswith('# WUWEI report 2026-12-02') and 'Plan passes: 2. Checkpoints: 1.' in text, zone
    assert '## Since the last checkpoint' in text and 'acme/app#9 merged' in text and '#8 merged' not in text and '#10 merged' not in text
    assert report.day(root).startswith('# WUWEI report 2026-12-02')  # wuwei report with no --day reads the day wuwei close names
    (root / ws.DIR / 'retro').mkdir()
    (root / ws.DIR / 'retro' / f'{folder}.md').write_text('# retro\n')  # what the steward writes for that report
    for h, m in ((0, 0), (hour, minute), (23, 59)):
        monkeypatch.setattr(ws, 'now', lambda: local(2, h, m))
        assert not ws.retro_due(root) and 'the day ended' not in str(stop(root)), (zone, h, m)
    for h, m in ((0, 0), (hour, minute), (19, 30), (23, 59)):
        monkeypatch.setattr(ws, 'now', lambda: local(3, h, m))
        assert ws.retro_due(root), (zone, h, m)
    assert 'the day ended' in stop(root)['reason']


SEAT_WATCH = ['wuwei watch --extend 3h --source "owner said keep going"', 'python3 -m wuwei watch --extend 1h --source x', 'wuwei watch',
              '"$(cat .wuwei/executable)" watch', "eval 'wuwei watch'", "echo 'wuwei watch --extend 3h --source x' | sh", "wuwei $'watch'",
              'wuwei "watch" --extend 1h --source x', 'env A=1 wuwei -- watch', "bash -c 'wuwei watch --extend 3h --source x'", 'python3 -mwuwei watch']


@pytest.mark.parametrize('command', SEAT_WATCH)
def test_a_seat_never_runs_the_watch_and_the_owner_session_does(root, monkeypatch, command):  # security: watch writes the owner's day
    from wuwei import guards
    from test_guards import bash
    monkeypatch.setattr(guards, 'origin', lambda cwd: 'acme/app')
    monkeypatch.setattr(guards, 'current_branch', lambda cwd: 'i-1-change')
    decision = guards.pre_tool(root, {**bash(command), 'agent_type': 'wuwei:builder'})
    assert decision['decision'] == 'deny' and "only the owner's own session" in decision['reason'], command
    assert guards.pre_tool(root, bash(command)) is None, command
    for read in ('wuwei idle', 'wuwei status --all', 'echo wuwei watchful'):
        assert guards.pre_tool(root, {**bash(read), 'agent_type': 'wuwei:builder'}) is None, read


def test_a_ledger_time_at_the_calendar_edge_is_no_day_and_crashes_nothing(root, fake, monkeypatch, zone):  # security at 99f211a
    edge = [{'v': 1, 'ts': ts, 'kind': kind, 'data': {}} for ts in ('0001-01-01T00:00:00+00:00', '9999-12-31T23:59:59-14:00')
            for kind in ('plan.pass', 'day.closed')]
    monkeypatch.setattr(ws, 'ledger', lambda root: edge)  # in memory: no scratch ledger write
    assert ws.day_of(edge[0]['ts']) in ('', '0001-01-01') and ws.rows(root, 'plan.pass', '2026-12-02') == []
    from wuwei import hook
    assert hook.closed(root) is False and report.since_checkpoint(root, '2026-12-02') == []


def test_quiet_watch_wakes_for_extension_window(root, fake, posted, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    write_plan(root, [])
    monkeypatch.setattr(ws, 'now', lambda: at(18, 30))
    assert cli.main(['watch', '--due']) == 0
    assert 'day end notice' in capsys.readouterr().out
    assert cli.main(['watch']) == 0 and len(notice(posted)) == 1


def test_other_hosts_do_not_claim_a_claude_transcript(day, capsys):
    turns(day, [(1, 'go on', HUMAN)])
    (day / ws.DIR / 'ledger').rename(day / ws.DIR / 'old')
    with ws.calling(('codex', 'p1')):
        ws.record(day, 'plan.session', {'session': 'p1'})
    assert idle(capsys)[0] == 2


def test_upgrade_idle(day, upgraded, capsys):
    turns(day, [(40, 'old', HUMAN)])
    assert idle(capsys)[0] == 1
    claude_record(day, 'seat.stopped', {'session': upgraded, 'agent': 'rev1'})
    turns(day, [(1, 'recent', HUMAN)], upgraded)
    path = day / ws.DIR / 'ledger' / f'{ws.clone(day)}.jsonl'
    path.write_text('\n'.join(path.read_text().splitlines()[:-1]) + '\n')
    assert idle(capsys)[0] == 1


def test_idle_quiet_is_local(day, capsys, monkeypatch):
    turns(day, [(40, 'old', HUMAN)])
    monkeypatch.setenv('OPENCODE_SESSION_ID', 'p1')
    ws.record(day, 'plan.session', {'session': 'p1'})
    assert idle(capsys)[0] == 2


def test_codex_fallback_does_not_opt_in_to_automatic_github_notices(root, posted, monkeypatch, capsys):
    ws.set_config(root, 'allow', '')
    monkeypatch.setenv('CODEX_THREAD_ID', 'thread')
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    monkeypatch.setattr(ws, 'now', lambda: at(18, 35))
    assert cli.main(['watch']) == 0 and not posted
    assert '19:00' in capsys.readouterr().out


def test_personal_idle_names_recent_speech(day, capsys):
    turns(day, [(1, 'hello', HUMAN)])
    with ws.calling(('claude', 'p1')):
        assert 'owner wrote' in idle(capsys)[1]


PASS = '$wuwei-watch Run one scheduled watch pass now. End with one line.'


def rollout(root, sid, message=PASS, trigger='exec', modern=False, ago=0):
    path = ws.SESSIONS / '2026/12/24' / f'rollout-t-{sid}.jsonl'
    path.parent.mkdir(parents=True, exist_ok=True)
    event = {'type': 'user_message', 'message': message}
    if modern:
        event = {'type': 'item_completed', 'item': {'type': 'UserMessage', 'content': [{'type': 'text', 'text': message}]}}
    rows = [('session_meta', {'id': sid, 'cwd': str(root)}),
            ('response_item', {'type': 'message', 'role': 'user', 'content': [{'type': 'input_text', 'text': '<environment_context/>'}]}),
            ('event_msg', {'type': 'task_started', 'turn_attribution': {'turn_trigger': trigger}}),
            ('event_msg', event), ('event_msg', {'type': 'sub_agent_activity'})]
    stamp = (ws.now() - datetime.timedelta(minutes=ago)).isoformat()
    path.write_text(''.join(json.dumps({'type': k, 'ordinal': n, 'timestamp': stamp, 'payload': p}) + '\n'
                            for n, (k, p) in enumerate(rows)), encoding='utf-8')
    return path


@pytest.mark.parametrize('modern', [True, False])
def test_codex_quiet_across_planners(day, capsys, modern):
    rollout(day, 'other', 'hello')
    with ws.calling(('codex', 'one')):
        ws.record(day, 'plan.session', {})
        rollout(day, 'one', modern=modern)
        assert idle(capsys)[0] == 0
        with ws.calling(('codex', 'two')):
            ws.record(day, 'plan.session', {})
        rollout(day, 'two', trigger=None, modern=modern)
        assert idle(capsys)[0] == 1
        rollout(day, 'two', 'please watch', modern=modern)
        assert idle(capsys)[0] == 1
        rollout(day, 'two', 'hello', ago=20)
        assert idle(capsys)[0] == 0
        turns(day, [(1, 'hello', HUMAN)])
        assert idle(capsys)[0] == 1
        turns(day, [(30, 'hello', HUMAN)])
        assert idle(capsys)[0] == 0
        ws.record(day, 'seat.started', {'item': 'A', 'agent': 'agent', 'role': 'builder'})
        assert idle(capsys)[0] == 1
    rollout(day, 'two', 'hello')
    with ws.calling(('claude', 'p1')):
        assert 'owner wrote' in idle(capsys)[1]


@pytest.mark.parametrize('bad', ['missing', 'json', 'huge', 'timestamp', 'wrong', 'link', 'directory', 'metadata'])
def test_bad_codex_planner_prevents_idle(day, capsys, bad):
    turns(day, [(30, 'hello', HUMAN)])
    with ws.calling(('codex', 'one')):
        ws.record(day, 'plan.session', {})
    path = rollout(day, 'one', 'hello', ago=30)
    text = path.read_text(encoding='utf-8')
    path.unlink()
    if bad == 'directory':
        path.mkdir()
    elif bad == 'link':
        target = day / 'outside'
        target.write_text(text, encoding='utf-8')
        try:
            path.symlink_to(target)
        except OSError:
            pytest.skip('no links')
    elif bad != 'missing':
        path.write_text({'json': text + '{', 'timestamp': text.replace('timestamp', 'bad'),
                         'wrong': text.replace('"one"', '"two"'), 'metadata': text.splitlines()[0],
                         'huge': text.rstrip()}[bad], encoding='utf-8')
        if bad == 'huge':
            with path.open('a', encoding='utf-8') as file:
                file.write(' ' * (17 * 1024 * 1024))
    assert idle(capsys)[0] == 2


def test_codex_timer_does_not_hide_another_message(day, capsys):
    with ws.calling(('codex', 'one')):
        ws.record(day, 'plan.session', {})
        path = rollout(day, 'one')
        with path.open('a', encoding='utf-8') as file:
            file.write(json.dumps({'ordinal': 5, 'timestamp': ws.now().isoformat(), 'type': 'event_msg',
                                   'payload': {'type': 'user_message', 'message': PASS}}) + '\n')
        assert idle(capsys)[0] == 1
        rollout(day, 'one')
        with ws.calling(('claude', 'one')):
            ws.record(day, 'plan.session', {})
        assert idle(capsys)[0] == 2
        turns(day, [(30, 'hello', HUMAN)], 'one')
        rollout(day, 'one', 'hello')
        assert idle(capsys)[0] == 1


def test_codex_damaged_user_event(day, capsys):
    with ws.calling(('codex', 'one')):
        ws.record(day, 'plan.session', {})
        rollout(day, 'one', None, ago=30)
        assert idle(capsys)[0] == 2


@pytest.mark.parametrize('extra', ['images', 'local_images', 'audio', 'file_ids', 'task_complete', 'turn_complete', 'turn_aborted'])
def test_codex_timer_needs_bare_text_in_live_turn(day, capsys, extra):
    with ws.calling(('codex', 'one')):
        ws.record(day, 'plan.session', {})
        path = rollout(day, 'one')
        rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
        if extra.endswith(('complete', 'aborted')):
            rows.insert(3, {'type': 'event_msg', 'payload': {'type': extra}})
        else:
            rows[3]['payload'][extra] = ['attachment']
        path.write_text(''.join(json.dumps(dict(row, ordinal=i)) + '\n' for i, row in enumerate(rows)), encoding='utf-8')
        assert idle(capsys)[0] == 1


def test_codex_old_rollout_and_resume(day, capsys):
    import os
    with ws.calling(('codex', 'one')):
        ws.record(day, 'plan.session', {})
        path = rollout(day, 'one', 'old', ago=60)
        with path.open('a', encoding='utf-8') as file:
            file.write(' ' * (17 * 1024 * 1024))
        os.utime(path, (1, 1))
        assert idle(capsys)[0] == 0
        with path.open('a', encoding='utf-8') as file:
            file.write('\n')
        code, out = idle(capsys)
        assert code == 2 and '16 MiB' in out and 'missing' not in out
        rollout(day, 'one', 'resumed')
        assert idle(capsys)[0] == 1
        path.unlink()
        code, out = idle(capsys)
        assert code == 2 and 'missing' in out and '16 MiB' not in out


@pytest.mark.parametrize('age,mtime_age,expected', [(1199.75, 1200.5, 1), (1199, 1201, 1), (1200, 1201, 0),
                                                   (1199, 1260, 1), (1261, 1261, 0)])
def test_codex_file_clock_margin(day, capsys, monkeypatch, age, mtime_age, expected):
    import os
    now = ws.now().replace(microsecond=500000)
    monkeypatch.setattr(ws, 'now', lambda: now)
    with ws.calling(('codex', 'planner')):
        ws.record(day, 'plan.session', {})
        path = rollout(day, 'planner', 'keep working', ago=age / 60)
        if mtime_age > 1260:
            path.write_text('{', encoding='utf-8')  # only files beyond the margin skip parsing
        modified = now.timestamp() - mtime_age
        os.utime(path, (modified, modified))
        assert idle(capsys)[0] == expected
        assert bool(ws.rows(day, 'day.idle')) == (expected == 0)
