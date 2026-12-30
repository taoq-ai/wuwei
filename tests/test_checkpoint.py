import datetime
import shutil
from concurrent.futures import ThreadPoolExecutor

import pytest
import test_watch_wait
from conftest import claude_record, planned, write_plan
from test_day_end import PLUGIN, at
from test_handover import item, note, resume
from test_hook import stop
from wuwei import __main__ as cli
from wuwei import board, gh, hook, report, ws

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
    path = root / ws.DIR / 'days' / ws.local_day() / 'report.md'
    previous = path.stat() if path.exists() else None
    before = ws.ledger(root)
    assert 'checkpoint due' not in watch('--due')
    assert watch('--checkpoint') == ['no checkpoint due']
    assert ws.ledger(root) == before
    assert (path.stat() if path.exists() else None) == previous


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
            assert watch('--checkpoint') == ['no checkpoint due']
        return path

    monkeypatch.setattr(report, 'close', race)
    assert 'checkpoint written' in watch('--checkpoint')[0]
    row, = ws.rows(root, 'day.checkpoint')
    assert row['session'] == 's1'


def test_busy_lock_skips_without_waiting(root, watch, monkeypatch):
    done(root, monkeypatch)
    assert 'checkpoint due' in watch('--due')
    lock = ws._cached(root, 'checkpoint', '.lock')
    with ThreadPoolExecutor(1) as pool, lock.open('a+') as handle, ws._locked(handle):
        assert pool.submit(watch, '--checkpoint').result(timeout=3) == ['no checkpoint due']
        assert 'checkpoint due' in pool.submit(watch, '--due').result(timeout=3)
    assert not ws.rows(root, 'day.checkpoint')
    assert not (root / ws.DIR / 'days').exists()
    watch('--ack', 'busy')
    assert 'checkpoint due' in watch('--due')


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

    assert 'checkpoint due' in watch('--due')

    def fail(*args, **kwargs):
        raise OSError('disk full')

    with monkeypatch.context() as patch:
        patch.setattr(report, 'close', fail)
        with pytest.raises(OSError, match='disk full'):
            watch('--checkpoint')
    assert not ws.rows(root, 'day.checkpoint')
    watch('--ack', 'failed')
    assert 'checkpoint due' in watch('--due')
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
    assert 'path alone' in charter and 'day so far' in charter and 'what changed' in charter
    skill = (PLUGIN / 'skills/wuwei-watch/SKILL.md').read_text()
    assert 'wuwei watch --checkpoint' in skill
    rules = (PLUGIN / 'skills/wuwei-rules/SKILL.md').read_text().split('7. On ')[1]
    assert 'background' in rules and 'never wait' in rules and '/wuwei-close' in rules
    assert 'free slot' in rules and 'builders and gates' in rules and 'retro <hash>' in rules
    assert 'schema' in rules


@pytest.mark.parametrize('args', [['--extend', '1h', '--source', 'owner'], ['--source', 'x'], ['--extend', '3h']])
def test_conflicting_flags(root, watch, monkeypatch, args):
    done(root, monkeypatch)
    before = ws.ledger(root)
    assert cli.main(['watch', '--checkpoint', *args]) == 2
    assert ws.ledger(root) == before and not (root / ws.DIR / 'days').exists()


def test_linked_lock(root, watch, monkeypatch, capsys):
    done(root, monkeypatch)
    lock = ws._cached(root, 'checkpoint', '.lock')
    lock.symlink_to(root / 'outside')
    assert cli.main(['watch', '--checkpoint']) == 2
    assert 'cache' in capsys.readouterr().err and not (root / 'outside').exists()
    assert not (root / ws.DIR / 'days').exists()


def test_missing_time(root, watch, monkeypatch):
    earlier(root, monkeypatch, 3000, 'plan.pass')
    (root / ws.DIR / 'ledger.jsonl').write_text('{"kind":"item.done","data":{"id":"X"}}\n')
    quiet(root, watch)
    done(root, monkeypatch)
    assert 'checkpoint due' in watch('--due')


def test_snapshot_never_reconciles(root, watch, monkeypatch):
    done(root, monkeypatch)
    write_plan(root, [item('OPEN')])
    for module, name in [(board, 'compute'), (gh, 'merged_prs'), (gh, 'open_prs')]:
        monkeypatch.setattr(module, name, lambda *a, **k: pytest.fail('live lookup'))
    assert 'checkpoint written' in watch('--checkpoint')[0]
    path = root / ws.rows(root, 'day.checkpoint')[0]['data']['report']
    assert 'OPEN' in path.read_text() and len(ws.rows(root, 'item.done')) == 1
    monkeypatch.setattr(gh, 'merged_prs', lambda *a, **k: [])
    monkeypatch.setattr(gh, 'open_prs', lambda *a, **k: [])
    assert cli.main(['report', '--day', ws.local_day(), '--snapshot']) == 0


def test_independent_writer(root, watch, monkeypatch):
    done(root, monkeypatch)
    ledger = root / ws.DIR / 'ledger' / f'{ws.clone(root)}.jsonl'
    with ThreadPoolExecutor(1) as pool, ledger.open('a+') as handle, ws._locked(handle):
        assert 'checkpoint written' in pool.submit(watch, '--checkpoint').result(timeout=3)[0]
    assert ws.verify(root) == []


def test_ack_during_digest(root, watch, monkeypatch):
    done(root, monkeypatch)
    digest = ws._digest

    def inside(row):
        if row['kind'] == 'day.checkpoint':
            ws.record(root, 'watch.pass', {'summary': 'still moving'}, wait=False)
        return digest(row)

    monkeypatch.setattr(ws, '_digest', inside)
    assert 'checkpoint written' in watch('--checkpoint')[0]
    assert ws.rows(root, 'watch.pass') and ws.verify(root) == []


def test_manual_publication_excludes_auto(root, watch, monkeypatch):
    done(root, monkeypatch)
    write = ws.atomic_write

    def race(path, *args, **kwargs):
        write(path, *args, **kwargs)
        if path.name == 'report.md':
            monkeypatch.setattr(ws, 'atomic_write', write)
            saved = path.read_bytes()
            assert watch('--checkpoint') == ['no checkpoint due']
            assert saved == path.read_bytes()

    monkeypatch.setattr(ws, 'atomic_write', race)
    report.close(root)
    assert ws.rows(root, 'day.closed') and not ws.rows(root, 'day.checkpoint')


def test_auto_then_manual_same_second(root, watch, monkeypatch):
    done(root, monkeypatch)
    watch('--checkpoint')
    ws.record(root, 'item.done', {'id': 'B'})
    assert [r['data']['id'] for r in ws.landed(root)] == ['B']
    path = report.close(root)
    assert 'item.done 1' in path.read_text()
    assert [r['kind'] for r in ws.ledger(root) if r['kind'] in ws.MARKS] == ['day.checkpoint', 'day.closed']
    monkeypatch.setattr(ws, 'now', lambda: at(14))
    quiet(root, watch)


@pytest.mark.parametrize('returned', [True, False])
def test_one_retry_after_hour(root, watch, monkeypatch, returned):
    since = done(root, monkeypatch)
    _, launch = watch('--checkpoint')
    mark, = ws.rows(root, 'day.checkpoint')
    receipt = 'retro ' + mark['hash']
    assert receipt in launch
    watch('--ack', receipt + ' applied' if returned else 'started')
    monkeypatch.setattr(ws, 'now', lambda: at(12, 59))
    quiet(root, watch)
    monkeypatch.setattr(ws, 'now', lambda: at(13))
    if not returned:
        assert 'checkpoint due' in watch('--due')
        assert since in watch('--checkpoint')[1]
        assert len(ws.rows(root, 'day.checkpoint')) == 1
    monkeypatch.setattr(ws, 'now', lambda: at(15))
    quiet(root, watch)


def test_capacity_before_claim(root, watch, monkeypatch):
    done(root, monkeypatch)
    (root / ws.DIR / 'standards.md').write_text('Seat ceiling: 1\n')
    ws.record(root, 'seat.started', {'role': 'builder', 'agent': 'a'})
    quiet(root, watch)
    watch('--ack', 'full')
    ws.record(root, 'seat.stopped', {'agent': 'a'})
    assert 'checkpoint due' in watch('--due')
    assert 'checkpoint written' in watch('--checkpoint')[0]
    ws.record(root, 'seat.started', {'role': 'steward', 'agent': 'b'})
    assert hook.crowded(root, {})


def test_ineligible_never_touches_claim(root, watch):
    ws._cached(root, 'checkpoint', '.lock').symlink_to(root / 'outside')
    quiet(root, watch)


def test_manual_close_before_lock_invalidates_offer(root, watch, monkeypatch):
    done(root, monkeypatch)
    publication = report.publication

    def race(root, wait):
        monkeypatch.setattr(report, 'publication', publication)
        path = report.close(root)
        assert '## Merges' in path.read_text()
        return publication(root, wait)

    monkeypatch.setattr(report, 'publication', race)
    assert watch('--checkpoint') == ['no checkpoint due']
    assert not ws.rows(root, 'day.checkpoint')
    assert '## Merges' in (root / ws.rows(root, 'day.closed')[0]['data']['report']).read_text()


def test_retry_wakes_another_planner(root, watch, monkeypatch):
    done(root, monkeypatch)
    assert 'checkpoint due' in watch('--due')
    watch('--ack', 'busy')
    with ws.calling(('claude', 'other')):
        ws.record(root, 'plan.session', {'session': 'other'})
        watch('--checkpoint')
    monkeypatch.setattr(ws, 'now', lambda: at(13))
    assert 'checkpoint due' in watch('--due')
