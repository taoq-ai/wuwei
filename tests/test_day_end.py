"""day-end: wuwei idle tells a host when nothing moves; an idle watch pass checkpoints, once a day with the retro; WUWEI_DAY_END
closes the day at a set time unless the owner extends it."""

import datetime
import json
from pathlib import Path

import pytest

from conftest import make_pr, footer, write_plan
from test_ask import Posted, posted  # noqa: F401  (the fixture that answers issue and comment writes)
from test_ask_in import comment
from test_hook import stop
from wuwei import __main__ as cli
from wuwei import ws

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
    ws.record(root, 'plan.session', {'session': session})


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


def test_no_readable_planner_transcript_is_unmeasured_not_idle(day, capsys):
    code, out = idle(capsys)
    assert code == 1 and 'unmeasured' in out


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
    assert cli.main(['close']) == 0 and (day / ws.DIR / 'days' / ws.today() / 'report.md').is_file()
    monkeypatch.setattr(ws, 'now', lambda: at(17, 30))
    assert 'full close due: run /wuwei-close' in idle(capsys)[1]
    (day / ws.DIR / 'retro').mkdir()
    (day / ws.DIR / 'retro' / f'{ws.today()}.md').write_text('# retro\n')  # the steward wrote it at the full close
    code, out = idle(capsys)
    assert code == 0 and 'checkpoint: wuwei close, then wuwei sync' in out and 'full close' not in out
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    (day / ws.DIR / 'retro' / f'{ws.today()}.md').unlink()
    assert 'full close' not in idle(capsys)[1]  # the set end, not 17:00


def test_the_watch_skill_ends_its_loop_and_checkpoints_when_idle():
    text = (PLUGIN / 'skills' / 'wuwei-watch' / 'SKILL.md').read_text()
    assert all(t in text for t in ('wuwei idle', 'CronDelete', '`wuwei close`', '`wuwei sync`', 'full close due', '/wuwei-close'))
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
    ws.record(root, 'seat.started', {'session': 's1', 'agent': 'a1', 'role': 'builder', 'item': 'I-1'})
    assert stop(root) is None  # running seats finish first
    ws.record(root, 'seat.stopped', {'session': 's1', 'agent': 'a1'})
    said = stop(root)
    assert said['decision'] == 'block' and 'the day ended at 19:00' in said['reason'] and '/wuwei-close' in said['reason']
    assert 'no new seats' in said['reason'] and 'day ended' not in str(stop(root))  # once
    assert stop(root, session='other', planner=False) is None


def test_past_the_end_with_the_retro_written_the_stop_says_nothing_of_it(root, fake, monkeypatch):
    monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    monkeypatch.setattr(ws, 'now', lambda: at(19, 5))
    (root / ws.DIR / 'retro').mkdir()
    (root / ws.DIR / 'retro' / f'{ws.today()}.md').write_text('# retro\n')
    assert 'day ended' not in str(stop(root))


@pytest.mark.parametrize('value', ['7pm', '24:00', '19:60', '9:00', ' ', '19:00:00'])
def test_a_day_end_that_is_not_hh_mm_turns_the_time_close_off_and_says_so(root, fake, posted, monkeypatch, capsys, value):  # noqa: F811
    monkeypatch.setenv('WUWEI_DAY_END', value)
    monkeypatch.setattr(ws, 'now', lambda: at(23, 50))
    assert cli.main(['watch']) == 0 and notice(posted) == [] and ws.day_end(root) is None and 'day ended' not in str(stop(root))
    assert ('is not HH:MM' in capsys.readouterr().out) is bool(value.strip()) and f'{ws.day_end(root, "17:00"):%H:%M}' == '17:00'
