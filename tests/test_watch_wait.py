import contextlib
import datetime
import threading
import json
import time

import pytest

from conftest import make_pr, write_plan
from wuwei import __main__ as cli, board, gh, plan, ws


@pytest.fixture
def watch(root, monkeypatch, capsys):
    monkeypatch.chdir(root)
    monkeypatch.delenv('WUWEI_DAY_END', raising=False)

    def run(*args):
        assert cli.main(['watch', *args]) == 0
        return capsys.readouterr().out.splitlines()
    return run


def test_job_completion_wakes_and_stays_due_until_recorded(watch, projects, monkeypatch):
    job = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs/task-1.json'
    job.parent.mkdir(parents=True)
    job.write_text(json.dumps({'status': 'running'}))
    (job.parent / 'partial.json').write_text('{')
    elapsed = []
    monkeypatch.setattr(time, 'monotonic', lambda: sum(elapsed))

    def finish(seconds):
        elapsed.append(seconds)
        assert sum(elapsed) <= 60
        assert 30 <= seconds <= 60
        job.write_text(json.dumps({'status': 'completed'}))
    monkeypatch.setattr(time, 'sleep', finish)
    assert watch('--wait') == watch('--due') == ['job task-1 completed']
    watch('--record', 'checked job')
    assert watch('--due') == []


@pytest.mark.parametrize('args', [(), ('--max', '1h')])
def test_quiet_heartbeat_reads_no_board_or_answers(root, watch, monkeypatch, args):
    elapsed = [0]
    monkeypatch.setattr(time, 'monotonic', lambda: sum(elapsed))
    monkeypatch.setattr(time, 'sleep', elapsed.append)
    for module, name in [(cli, '_answered'), (board, 'replies'), (board, 'compute'), (gh, 'run')]:
        monkeypatch.setattr(module, name, lambda *a: pytest.fail('unexpected read'))
    assert watch('--wait', *args) == [] and sum(elapsed) == 3600
    assert all(30 <= n <= 60 for n in elapsed[1:])
    assert watch('--due') == []
    watch('--ack', 'nothing changed')
    assert ws.rows(root, 'watch.pass')[-1]['data']['summary'] == 'nothing changed'


def test_only_planned_pr_changes_wake(root, watch, monkeypatch):
    write_plan(root, [{'id': 'I-1', 'repo': 'acme/app', 'status': 'open'}])
    pr = make_pr(checks=None)
    prs = [pr, make_pr(9, body='', head='other') | {'headRefName': 'other'}]
    def listing(args, **kwargs):
        assert args[:2] == ['pr', 'list'] and 'statusCheckRollup' in args[-1] and 'isDraft' in args[-1]
        return prs
    monkeypatch.setattr(gh, 'run', listing)
    elapsed = []
    monkeypatch.setattr(time, 'monotonic', lambda: sum(elapsed))

    def finish(seconds):
        elapsed.append(seconds)
        assert sum(elapsed) <= 60
        assert seconds <= 60
        pr.update(statusCheckRollup=make_pr()['statusCheckRollup'])
    monkeypatch.setattr(time, 'sleep', finish)
    ws.cache_put(root, 'prs-acme__app', ['stale'])
    ws.cache_put(root, 'pr-acme__app-42', {'sig': 'stale'})
    assert watch('--wait') == watch('--due') == ['acme/app#42 changed']
    assert not ws.cache_get(root, 'prs-acme__app', 60)
    assert not ws.cache_get(root, 'pr-acme__app-42', 60)
    watch('--record', 'checked')
    prs.pop()
    assert watch('--due') == []
    for change in [dict(headRefOid='new'), dict(reviews=[{'submittedAt': 'today'}])]:
        pr.update(change)
        assert watch('--due') == ['acme/app#42 changed']
        watch('--record', 'checked')
    prs.clear()
    assert watch('--due') == ['acme/app#42 changed']


def test_local_events_once(root, watch, monkeypatch):
    watch('--ack', 'nothing changed')
    ws.record(root, 'seat.stopped', {'agent': 'worker'})
    ws.record(root, 'prompt', {'answers': {'question': 'yes'}})
    reply = plan.owe(root, 'thread', 'question', 'author', within='0m')
    monkeypatch.setenv('WUWEI_DAY_END', '00:00')
    assert set(watch('--due')) == {'worker finished', 'owner answer', f'reply {reply["id"]} due', 'day ended'}
    watch('--record', 'checked')
    assert watch('--due') == []


def test_short_pass_and_dynamic_schedule():
    skill = (ws.PLUGIN / 'skills/wuwei-watch/SKILL.md').read_text()
    rules = (ws.PLUGIN / 'skills/wuwei-rules/SKILL.md').read_text()
    assert len(skill) <= 4733 // 2
    assert '/loop /wuwei-watch' in skill and 'wuwei watch --wait' in skill
    assert skill.index('wuwei watch --due') < skill.index('nothing changed') < skill.index('wuwei status --all')
    assert 'watch --ack "nothing changed"' in skill
    assert 'wuwei-rules' in skill and 'without a delivery receipt' in rules


def test_record_acknowledges_existing_jobs(watch, projects):
    job = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs/old.json'
    job.parent.mkdir(parents=True)
    job.write_text(json.dumps({'status': 'completed'}))
    watch('--record', 'checked')
    assert watch('--due') == []


def test_new_answer_during_a_pass_is_still_due(root, watch):
    assert watch('--due') == []
    ws.record(root, 'prompt', {'answers': {'question': 'yes'}})
    watch('--ack', 'nothing changed')
    assert watch('--due') == ['owner answer']


def test_deadline_uses_offset_and_handles_partial_state(root, watch, monkeypatch):
    monkeypatch.setattr(ws, "now", lambda: datetime.datetime.fromisoformat("2020-01-01T08:01:00+00:00"))
    plan.owe(root, 'thread', 'question', 'author', due='2020-01-01T10:00:00+02:00')
    ws.cache_put(root, 'watch', ['invalid'])
    (root / ws.DIR / 'ledger.jsonl').write_text('{}\n')
    assert len(watch('--due')) == 1


def test_a_failed_listing_does_not_close_a_pr(root, watch, monkeypatch):
    write_plan(root, [{'id': 'I-1', 'repo': 'acme/app', 'status': 'open'}])
    pr = make_pr()
    monkeypatch.setattr(gh, 'run', lambda args, **kw: [pr])
    assert watch('--due') == []
    monkeypatch.setattr(gh, 'run', lambda args, **kw: 'unreadable')
    assert watch('--due') == []
    watch('--record', 'checked')
    monkeypatch.setattr(gh, 'run', lambda args, **kw: [pr])
    assert watch('--due') == []
    monkeypatch.setattr(gh, 'run', lambda args, **kw: [])
    assert watch('--due') == ['acme/app#42 changed']


def test_failed_record_leaves_reasons_pending(root, watch, monkeypatch):
    ws.record(root, 'prompt', {'answers': {'question': 'yes'}})
    assert watch('--due') == ['owner answer']

    def fail(*args):
        raise OSError('write failed')
    monkeypatch.setattr(ws, 'record', fail)
    with pytest.raises(OSError):
        watch('--record', 'checked')
    assert watch('--due') == ['owner answer']


def test_job_link_outside_state_is_ignored(projects, watch, root):
    job = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs/linked.json'
    job.parent.mkdir(parents=True)
    target = root / 'other.json'
    target.write_text(json.dumps({'status': 'completed'}))
    try:
        job.symlink_to(target)
    except OSError:
        pytest.skip('links unavailable')
    assert watch('--due') == []


@pytest.mark.parametrize('finish', [True, False])
def test_slow_listings_respect_deadlines(root, watch, projects, monkeypatch, finish):
    write_plan(root, [{'id': str(n), 'repo': f'acme/app{n}'} for n in range(2)])
    job = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs/slow.json'
    job.parent.mkdir(parents=True)
    elapsed = []
    monkeypatch.setattr(time, 'monotonic', lambda: sum(elapsed))
    monkeypatch.setattr(time, 'sleep', elapsed.append)

    def listing(args, **kwargs):
        if finish:
            job.write_text(json.dumps({'status': 'completed'}))
        elapsed.append(10)
        return []

    monkeypatch.setattr(gh, 'run', listing)
    assert watch('--wait') == (['job slow completed'] if finish else [])
    if finish:
        assert sum(elapsed) <= 60
    else:
        assert sum(elapsed) == 3600


@pytest.mark.parametrize('change', [dict(headRefOid='next'), dict(isDraft=False)])
def test_pending_pr_survives_unreadable_listing(root, watch, monkeypatch, change):
    write_plan(root, [{'id': 'I-1', 'repo': 'acme/app'}])
    pr = make_pr() | dict(isDraft=True)
    monkeypatch.setattr(gh, 'run', lambda args, **kw: [pr])
    assert watch('--due') == []
    pr.update(change)
    assert watch('--wait', '--max', '1s') == ['acme/app#42 changed']
    monkeypatch.setattr(gh, 'run', lambda args, **kw: None)
    assert watch('--due') == ['acme/app#42 changed']


def test_record_can_extend_and_report(root, watch):
    lines = watch('--record', 'checked', '--extend', '1h', '--source', 'session')
    assert 'last pass:' in lines[-1] and ws.rows(root, 'day.extended')


def test_unlinked_pr_matching_scales_per_pr(root, watch, monkeypatch):
    write_plan(root, [{'id': str(n), 'repo': 'acme/app'} for n in range(10)])
    monkeypatch.setattr(gh, 'run', lambda args, **kw: [make_pr(n, body='') for n in range(10)])
    reads, items = [], plan.items
    monkeypatch.setattr(plan, 'items', lambda root: reads.append(root) or items(root))
    assert watch('--due') == []
    assert len(reads) <= 21


def test_owner_lookup_shares_wait_deadline(root, watch, monkeypatch):
    import subprocess

    ws.set_config(root, 'allow', 'owner-on-github')
    monkeypatch.setenv('WUWEI_OWNER', 'the-owner')
    ws.record(root, 'ask.posted', {'id': 'q1', 'url': 'unavailable'})
    elapsed, calls = [], []
    monkeypatch.setattr(time, 'monotonic', lambda: sum(elapsed))
    monkeypatch.setattr(time, 'sleep', elapsed.append)

    def lookup(args, timeout, **kwargs):
        assert args[:3] == ['gh', 'api', 'user']
        calls.append(timeout)
        elapsed.append(timeout)
        raise subprocess.TimeoutExpired(args, timeout)

    monkeypatch.setattr(subprocess, 'run', lookup)
    assert watch('--wait', '--max', '5s') == []
    assert calls == [5] and sum(elapsed) == 5


@pytest.mark.parametrize('source', ['first', 'last', 'head', 'answer', 'stalled', 'job', 'seat', 'prompt', 'reply', 'notice', 'end'])
def test_slow_poll_worst_case(root, watch, projects, monkeypatch, fake, source):
    """Change just after sampling. Concurrent reads share elapsed time, serial reads pay it each time."""
    from test_ask_in import ask, comment

    repos = [f'acme/app{n}' for n in range(4)]
    write_plan(root, [{'id': f'I-{n}', 'repo': repo} for n, repo in enumerate(repos)])
    prs = {repo: make_pr() | {'body': f'WUWEI-Item: I-{n}', 'isDraft': True} for n, repo in enumerate(repos)}
    monkeypatch.setattr(gh, 'run', lambda args, **kw: [prs[args[3]]])
    now = datetime.datetime(2020, 1, 1, 18, 29, 59).astimezone()
    if source == 'end':
        now += datetime.timedelta(minutes=30)
    clock = [0]
    monkeypatch.setattr(ws, 'now', lambda: now + datetime.timedelta(seconds=clock[0]))
    monkeypatch.setattr(time, 'monotonic', lambda: clock[0])
    def sleep(seconds):
        clock[0] += seconds
    monkeypatch.setattr(time, 'sleep', sleep)
    if source in ('notice', 'end'):
        monkeypatch.setenv('WUWEI_DAY_END', '19:00')
    if source == 'reply':
        reply = plan.owe(root, 'thread', 'question', 'author', due=(now + datetime.timedelta(seconds=1)).isoformat())
    watch('--due')
    watch('--ack', 'baseline')
    questions = source in ('head', 'answer')
    if questions:
        monkeypatch.setenv('WUWEI_OWNER', 'the-owner')
        ws.set_config(root, 'allow', 'owner-on-github')
        for n in (7, 8):
            ask(root, fake, 'scope: proceed?', item=None, number=n, qid=f'q{n}')
    target = repos[-1] if source == 'last' else repos[0]
    reason = {'answer': 'owner answer', 'prompt': 'owner answer', 'seat': 'worker finished',
              'notice': 'day end notice', 'end': 'day ended', 'job': 'job slow completed'}.get(source, f'{target}#42 changed')
    if source == 'reply':
        reason = f'reply {reply["id"]} due'
    starts = {}
    wave = threading.Barrier(len(repos) + 3 * questions, timeout=1)

    def read(args, timeout=30, **kw):
        if args[:2] == ['api', 'graphql']:
            return fake(args)
        key = args[3] if args[0] == 'pr' else args[1].split('?')[0]
        start = clock[0]
        starts.setdefault(key, []).append(start)
        if args[0] == 'pr':
            result = [prs[key].copy()]
            if start and key == target and source in ('first', 'last', 'head', 'stalled'):
                result[0].update({'headRefOid': 'new'} if source == 'head' else {'isDraft': False})
        else:
            result = list(fake(args)) if key != 'user' else fake(args)
            if start and source == 'answer' and '/8/' in key:
                result.append(comment(101, 'the-owner', 'Approve q8', number=8))
        with contextlib.suppress(threading.BrokenBarrierError):  # serial reads advance the clock one at a time
            wave.wait()
        if not start and key == target:
            if source == 'job':
                job = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs/slow.json'
                job.parent.mkdir(parents=True)
                job.write_text('{"status":"completed"}')
            if source == 'seat':
                ws.record(root, 'seat.stopped', {'agent': 'worker'})
            if source == 'prompt':
                ws.record(root, 'prompt', {'answers': {'question': 'yes'}})
        if source == 'stalled' and key == repos[-1]:
            clock[0] = start + timeout
            raise gh.GhError('timeout')
        clock[0] = max(clock[0], start + (22 if questions else 20))
        return result

    monkeypatch.setattr(gh, 'run', read)
    assert watch('--wait', '--max', '3m') == [reason]
    assert clock[0] < 60, starts
    if source in ('first', 'last', 'head', 'answer', 'stalled'):
        assert len(starts) == wave.parties
        assert all(times == [0, 30] for times in starts.values()), starts


def test_short_wait_limits_every_listing(root, watch, monkeypatch):
    write_plan(root, [{'id': 'A', 'repo': 'acme/app'}])
    calls = []
    monkeypatch.setattr(time, 'monotonic', lambda: sum(calls))
    monkeypatch.setattr(time, 'sleep', lambda seconds: calls.append(seconds) if seconds else None)
    monkeypatch.setattr(gh, 'run', lambda args, timeout=30: calls.append(timeout) or [])
    assert watch('--wait', '--max', '5s') == []
    assert calls == [5]


def test_job_stops_followup_reads(root, watch, projects, monkeypatch):
    import subprocess

    ws.set_config(root, 'allow', 'owner-on-github')
    monkeypatch.setenv('WUWEI_OWNER', 'the-owner')
    ws.record(root, 'ask.posted', {'id': 'q1', 'url': 'unavailable'})
    job = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs/slow.json'
    job.parent.mkdir(parents=True)
    calls = []

    def lookup(args, **kwargs):
        calls.append(args[2])
        job.write_text('{"status":"completed"}')
        raise subprocess.TimeoutExpired(args, 20)

    monkeypatch.setattr(subprocess, 'run', lookup)
    assert watch('--wait') == ['job slow completed']
    assert calls == ['user']
