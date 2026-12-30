import datetime
import shutil
from concurrent.futures import ThreadPoolExecutor

import pytest
import test_watch_wait
from conftest import claude_record, planned, write_plan
from test_day_end import PLUGIN, at
from test_handover import item, note, resume
from test_hook import stop
from wuwei import hook, report, ws

watch = test_watch_wait.watch


@pytest.fixture(autouse=True)
def planner(root, fake, monkeypatch):
    monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 's1')
    monkeypatch.setattr(ws, 'now', lambda: at(12))
    claude_record(root, 'plan.session', {'session': 's1'})


def earlier(root, monkeypatch, minutes, kind, **data):
    then = ws.now() - datetime.timedelta(minutes=minutes)
    with monkeypatch.context() as patch:
        patch.setattr(ws, 'now', lambda: then)
        return ws.record(root, kind, data)['ts']


def done(root, monkeypatch, minutes=1500, key='A'):
    return earlier(root, monkeypatch, minutes, 'item.done', id=key)


def quiet(root, watch):
    before = ws.ledger(root)
    assert 'checkpoint due' not in watch('--due')
    assert watch('--checkpoint') == ['no checkpoint due']
    assert ws.ledger(root) == before


def test_empty(root, watch, monkeypatch):
    earlier(root, monkeypatch, 7 * 1440, 'day.closed')
    quiet(root, watch)


@pytest.mark.parametrize('host,tool', [('claude', 'Agent'), ('codex', 'spawn_agent')])
def test_oldest_at_one_day(root, watch, monkeypatch, host, tool):
    with ws.calling((host, 'p')):
        ws.record(root, 'plan.session', {'session': 'p'})
        since = done(root, monkeypatch, 1439)
        quiet(root, watch)
        monkeypatch.setattr(ws, 'now', lambda: at(12, 1))
        ws.record(root, 'item.done', {'id': 'B'})
        assert 'checkpoint due' in watch('--due')
        first, launch = watch('--checkpoint')
        row, = ws.rows(root, 'day.checkpoint')
        path = root / ws.DIR / 'days' / ws.local_day() / 'report.md'
        assert path.is_file() and first == f'checkpoint written: {path} (2 items landed since {since})'
        assert row['data'] == {'report': str(path.relative_to(root)), 'count': 2, 'since': since, 'lane': 'default'}
        assert all(t in launch for t in (tool, 'steward', 'background', str(path), since, '/wuwei-close', 'step 3', 'sync'))


def test_reply(root, watch, monkeypatch):
    earlier(root, monkeypatch, 3000, 'reply.owed', id='R-1')
    earlier(root, monkeypatch, 2900, 'day.closed')
    done(root, monkeypatch, key='R-1')
    quiet(root, watch)


@pytest.mark.parametrize('mark', ['day.closed', 'day.checkpoint'])
def test_latest_mark(root, watch, monkeypatch, mark):
    earlier(root, monkeypatch, 3 * 1440, 'day.closed')
    done(root, monkeypatch, 3000)
    ws.record(root, mark, {})
    quiet(root, watch)


def test_second_planner_claims_during_report(root, watch, monkeypatch):
    done(root, monkeypatch)
    close = report.close

    def race(*args, **kwargs):
        path = close(*args, **kwargs)
        monkeypatch.setattr(report, 'close', close)
        with ws.calling(('claude', 's2')):
            ws.record(root, 'plan.session', {'session': 's2'})
            assert 'checkpoint written' in watch('--checkpoint')[0]
        return path

    monkeypatch.setattr(report, 'close', race)
    assert watch('--checkpoint') == ['no checkpoint due']
    row, = ws.rows(root, 'day.checkpoint')
    assert row['session'] == 's2'


def test_busy_lock_skips_without_waiting(root, watch, monkeypatch):
    done(root, monkeypatch)
    lock = ws._cached(root, 'checkpoint', '.lock')
    with ThreadPoolExecutor(1) as pool, lock.open('a+') as handle, ws._locked(handle):
        assert pool.submit(watch, '--checkpoint').result(timeout=3) == ['no checkpoint due']
        assert 'checkpoint due' in pool.submit(watch, '--due').result(timeout=3)
    assert not ws.rows(root, 'day.checkpoint')


def test_claim_keeps_work_and_sync_prevents_another_launch(root, watch, monkeypatch, capsys):
    done(root, monkeypatch)
    write_plan(root, [item('OPEN')])
    planned(root)
    assert 'checkpoint written' in watch('--checkpoint')[0]
    assert not ws.rows(root, 'day.closed') and not note(root).exists() and not hook.closed(root)
    assert 'OPEN' in stop(root)['reason']
    with ws.calling(('claude', 's2')):
        ws.record(root, 'plan.session', {'session': 's2'})
        assert 'continue OPEN' not in resume(capsys)
        clone = root / 'other'
        shutil.copytree(root / ws.DIR, clone / ws.DIR, ignore=shutil.ignore_patterns('cache'))
        monkeypatch.chdir(clone)
        assert ws.clone(clone) != ws.clone(root) and hook.planner(clone)
        quiet(clone, watch)


@pytest.mark.parametrize('caller', [('cli', None), ('claude', 'watcher'), ('opencode', 'p')])
def test_ineligible(root, watch, monkeypatch, caller):
    done(root, monkeypatch)
    with ws.calling(caller):
        if caller[0] == 'opencode':
            ws.record(root, 'plan.session', {'session': 'p'})
        quiet(root, watch)


def test_report_failure_retries(root, watch, monkeypatch):
    done(root, monkeypatch)

    def fail(*args, **kwargs):
        raise OSError('disk full')

    with monkeypatch.context() as patch:
        patch.setattr(report, 'close', fail)
        with pytest.raises(OSError, match='disk full'):
            watch('--checkpoint')
    assert not ws.rows(root, 'day.checkpoint')
    assert 'checkpoint written' in watch('--checkpoint')[0]


def test_ack_only_silences_wakeup(root, watch, monkeypatch):
    since = done(root, monkeypatch)
    ws.record(root, 'day.idle', {})
    assert 'checkpoint due' in watch('--due')
    watch('--ack', 'busy')
    assert 'checkpoint due' not in watch('--due')
    line = f'checkpoint due: 1 items landed since {since}: run wuwei watch --checkpoint'
    assert line in watch()
    watch('--checkpoint')
    assert line not in watch()


def test_day_end_wins(root, watch, monkeypatch):
    done(root, monkeypatch)
    monkeypatch.setenv('WUWEI_DAY_END', '12:00')
    quiet(root, watch)
    assert 'start no new seats' in ' '.join(watch())


def test_report_diff(root, monkeypatch):
    report.close(root)
    ws.record(root, 'item.done', {'id': 'A'})
    monkeypatch.setattr(ws, 'now', lambda: at(13))
    ws.record(root, 'day.checkpoint', {})
    ws.record(root, 'item.done', {'id': 'B'})
    text = report.day(root)
    assert 'Checkpoints: 2.' in text
    assert f'Since the last checkpoint ({at(13):%H:%M} UTC)\nitem.done 1' in text


def test_steward_instructions():
    charter = (PLUGIN / 'charters/steward.md').read_text()
    assert 'since your last retro' in charter and 'seven days' in charter
    skill = (PLUGIN / 'skills/wuwei-watch/SKILL.md').read_text()
    assert 'wuwei watch --checkpoint' in skill and len(skill) <= 2366
    rules = (PLUGIN / 'skills/wuwei-rules/SKILL.md').read_text().split('wuwei watch --checkpoint')[1]
    assert 'background' in rules and 'never wait' in rules and '/wuwei-close' in rules
