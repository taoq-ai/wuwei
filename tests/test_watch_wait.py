from concurrent import futures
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


def test_job_completion_wakes_and_stays_due_until_recorded(root, watch, projects, monkeypatch):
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
        job.write_text(json.dumps({'workspaceRoot': str(root), 'status': 'completed'}), encoding='utf-8')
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


def test_watch_distinguishes_a_killed_seat_from_a_finished_one(root, watch):
    ws.record(root, 'seat.stopped', {'agent': 'worker', 'killed': True})
    assert watch('--due') == ['worker killed']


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
    skill = (ws.PLUGIN / 'skills/wuwei-watch/SKILL.md').read_text(encoding='utf-8')
    rules = (ws.PLUGIN / 'skills/wuwei-rules/SKILL.md').read_text(encoding='utf-8')
    codex, claude = skill.split('### Claude Code')
    assert 'codex exec resume' in codex and 'outside timer' in codex
    assert not any(word in codex for word in ('/loop', 'CronCreate', 'CronDelete', 'ScheduleWakeup'))
    assert 'Claude Code' in claude.split('On exit 0')[1].split('CronDelete')[0]
    assert 'owner stops the outside timer' in skill
    assert "Never mention another session's work." in skill
    assert len(skill) <= 4733 // 2
    assert '/loop /wuwei-watch' in skill and 'wuwei watch --wait' in skill
    assert skill.index('wuwei watch --due') < skill.index('nothing changed') < skill.index('wuwei status') and 'status --all' not in skill
    assert 'watch --ack "nothing changed"' in skill
    assert 'wuwei-rules' in skill and 'without a delivery receipt' in rules


def test_record_acknowledges_existing_jobs(root, watch, projects):
    job = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs/old.json'
    job.parent.mkdir(parents=True)
    job.write_text(json.dumps({'workspaceRoot': str(root), 'status': 'completed'}), encoding='utf-8')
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
    target.write_text(json.dumps({'workspaceRoot': str(root), 'status': 'completed'}), encoding='utf-8')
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
            job.write_text(json.dumps({'workspaceRoot': str(root), 'status': 'completed'}), encoding='utf-8')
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
@pytest.mark.parametrize('blocked', [False, True])
def test_slow_poll_worst_case(root, watch, projects, monkeypatch, fake, source, blocked):
    """Change just after sampling. Concurrent reads share elapsed time, serial reads pay it each time."""
    from test_ask_in import ask, comment

    repos = [f'acme/app{n}' for n in range(4)]
    planned = repos + (['acme/slow'] if blocked else [])
    write_plan(root, [{'id': f'I-{n}', 'repo': repo} for n, repo in enumerate(planned)])
    prs = {repo: make_pr() | {'body': f'WUWEI-Item: I-{n}', 'isDraft': True} for n, repo in enumerate(planned)}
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
    release, started, slow = threading.Event(), threading.Event(), []
    real_wait = futures.wait

    def poll(reads, timeout):
        pending = set(reads)
        while len(pending) > 1:
            done, pending = real_wait(pending, 30, futures.FIRST_COMPLETED)
            assert done
        clock[0] = (clock[0] // 30 + 1) * 30

    def read(args, timeout=30, **kw):
        if args[:2] == ['api', 'graphql']:
            return fake(args)
        key = args[3] if args[0] == 'pr' else args[1].split('?')[0]
        if key == 'acme/slow':
            slow.append(key)
            started.set()
            assert release.wait(60)
            return [prs[key]]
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
            if blocked:
                assert started.wait(30)
            if source == 'job':
                job = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs/slow.json'
                job.parent.mkdir(parents=True)
                job.write_text(json.dumps({'workspaceRoot': str(root), 'status': 'completed'}), encoding='utf-8')
            if source == 'seat':
                ws.record(root, 'seat.stopped', {'agent': 'worker'})
            if source == 'prompt':
                ws.record(root, 'prompt', {'answers': {'question': 'yes'}})
        if source == 'stalled' and key == repos[-1]:
            clock[0] = start + min(29.5, timeout)  # upstream failure just before the next poll
            raise gh.GhError('timeout')
        clock[0] = max(clock[0], start + (22 if questions else 20))
        return result

    monkeypatch.setattr(gh, 'run', read)
    if blocked:
        monkeypatch.setattr(futures, 'wait', poll)
    try:
        assert watch('--wait', '--max', '3m') == [reason]
        assert len(slow) == int(blocked)
        assert clock[0] <= 60 if blocked else clock[0] < 60, starts
    finally:
        release.set()
    if source in ('first', 'last', 'head', 'answer', 'stalled'):
        assert len(starts) == wave.parties
        assert all(times == [0, 30] for times in starts.values()), starts


def test_short_wait_limits_every_listing(root, watch, monkeypatch):
    write_plan(root, [{'id': 'A', 'repo': 'acme/app'}])
    calls, sleeps = [], []
    monkeypatch.setattr(time, 'monotonic', lambda: sum(sleeps))
    monkeypatch.setattr(time, 'sleep', sleeps.append)
    monkeypatch.setattr(gh, 'run', lambda args, timeout=30: calls.append(timeout) or [])
    assert watch('--wait', '--max', '5s') == []
    assert calls == [5] and sum(sleeps) == 5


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
        job.write_text(json.dumps({'workspaceRoot': str(root), 'status': 'completed'}), encoding='utf-8')
        raise subprocess.TimeoutExpired(args, 20)

    monkeypatch.setattr(subprocess, 'run', lookup)
    assert watch('--wait') == ['job slow completed']
    assert calls == ['user']


@pytest.mark.parametrize('source, delays', [('draft', [29.5]), ('draft', [65]), ('head', [65]),
                                             ('checks', [65]), ('review', [65]), ('answer', [16, 16]), ('answer', [1, 35])])
def test_read_survives_poll(root, watch, monkeypatch, source, delays):
    import subprocess
    from test_ask_in import ask, comment
    from conftest import FakeGh

    fake = FakeGh()
    clock, calls, polls = [0], [], []
    blocked, release = threading.Event(), threading.Event()
    real_wait = futures.wait
    monkeypatch.setattr(time, 'monotonic', lambda: clock[0])
    def advance(seconds):
        clock[0] += seconds
    monkeypatch.setattr(time, 'sleep', advance)
    if source == 'answer':
        monkeypatch.setenv('WUWEI_OWNER', 'the-owner')
        ws.set_config(root, 'allow', 'owner-on-github')
        ask(root, fake, 'scope: proceed?', item=None, number=7)
        fake.issue_comments['7'].append(comment(101, 'the-owner', 'Approve q1', number=7))
    else:
        write_plan(root, [{'id': 'I-1', 'repo': 'acme/app'}])
        fake.prs['42'] = make_pr() | {'isDraft': True}
        with monkeypatch.context() as patch:
            patch.setattr(gh, 'run', fake)
            assert watch('--due') == []
        fake.prs['42'].update({'draft': dict(isDraft=False), 'head': dict(headRefOid='next'),
                               'checks': dict(statusCheckRollup=[]), 'review': dict(reviews=[{}])}[source])

    def read(args, timeout, **kwargs):
        result = fake(args[1:])
        if args[2] != 'user':
            calls.append(args[2])
            delay = delays[int(args[2] == 'graphql')]
            finish = clock[0] + min(delay, timeout)
            if clock[0] < 30 < finish:
                blocked.set()
                assert release.wait(2)
            clock[0] = finish
            if delay > timeout:
                raise subprocess.TimeoutExpired(args, timeout)
        return subprocess.CompletedProcess(args, 0, result if isinstance(result, str) else json.dumps(result))

    def tick(reads, timeout):
        assert 0 <= timeout <= 30
        boundary = 30 * (len(polls) + 1)
        if boundary < sum(delays):
            assert blocked.wait(1)
            polls.append(boundary)
            clock[0] = boundary
        else:
            release.set()
            assert not real_wait(reads, 1).not_done

    monkeypatch.setattr(subprocess, 'run', read)
    monkeypatch.setattr(futures, 'wait', tick)
    assert watch('--wait', '--max', '2m') == ['owner answer' if source == 'answer' else 'acme/app#42 changed']
    assert polls == list(range(30, int(sum(delays)), 30))
    assert len(calls) == len(delays)
    assert sum(delays) <= clock[0] <= sum(delays) + 30


@pytest.mark.parametrize('fast', [False, True, None], ids=['slow', 'fast', 'baseline'])
def test_one_listing_spans_polls(root, watch, monkeypatch, fast):
    write_plan(root, [{'id': 'I-1', 'repo': repo} for repo in ('acme/slow', 'acme/fast')])
    baseline = make_pr()
    monkeypatch.setattr(gh, 'run', lambda *a, **kw: [baseline])
    if fast is not None:
        assert watch('--due') == []
    clock, starts = [0], {'slow': [], 'fast': []}
    release, blocked = threading.Event(), threading.Event()
    real_wait = futures.wait
    monkeypatch.setattr(time, 'monotonic', lambda: clock[0])

    def listing(args, **kw):
        name = args[3].split('/')[-1]
        starts[name].append(clock[0])
        if name == 'slow':
            blocked.set()
            assert release.wait(2)
        changed = name == 'slow' or fast and clock[0]
        return [baseline | {'headRefOid': 'new'} if changed else baseline]

    def tick(reads, timeout):
        assert blocked.wait(1)
        assert 0 < timeout <= 30
        done, pending = real_wait(reads, 1, futures.FIRST_COMPLETED)
        assert done
        clock[0] += timeout
        if clock[0] >= 90:
            release.set()
            assert not real_wait(pending, 1).not_done

    monkeypatch.setattr(gh, 'run', listing)
    monkeypatch.setattr(futures, 'wait', tick)
    try:
        if fast is None:
            assert watch('--wait', '--max', '90s') == []
        else:
            assert watch('--wait', '--max', '2m') == [f'acme/{"fast" if fast else "slow"}#42 changed']
        assert starts['slow'] == [0]
        assert starts['fast'] == ([0, 30] if fast else [0, 30, 60])
        assert clock[0] == (60 if fast else 90)
    finally:
        release.set()


def test_stalled_listing_retries_before_wait_ends(root, watch, monkeypatch):
    import subprocess

    write_plan(root, [{'id': 'I-1', 'repo': 'acme/app'}])
    pr = make_pr() | {'isDraft': True}
    with monkeypatch.context() as patch:
        patch.setattr(gh, 'run', lambda args: [pr])
        assert watch('--due') == []
    pr['isDraft'] = False
    elapsed, starts = [], []

    def listing(args, timeout, **kwargs):
        starts.append(sum(elapsed))
        if len(starts) == 1:
            elapsed.append(timeout)
            raise subprocess.TimeoutExpired(args, timeout)
        elapsed.append(1)
        return subprocess.CompletedProcess(args, 0, json.dumps([pr]))

    monkeypatch.setattr(time, 'monotonic', lambda: sum(elapsed))
    monkeypatch.setattr(time, 'sleep', elapsed.append)
    monkeypatch.setattr(subprocess, 'run', listing)
    assert watch('--wait', '--max', '2m') == ['acme/app#42 changed']
    assert len(starts) == 2 and 60 < starts[1] < 120
    assert sum(elapsed) <= starts[1] + 1 + 30


@pytest.mark.parametrize('cause', ['silent', 'missing', 'malformed'])
def test_private_watch_recovers_once(root, watch, monkeypatch, cause):
    write_plan(root, [dict(id='LOST', title='lost'), dict(id='AWAY', lane='blue')])
    now = ws.now()
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        if cause == 'missing':
            (root / ws.DIR / 'ledger.jsonl').write_text(json.dumps(dict(kind='item.added', data=dict(id='LOST'))))
        elif cause == 'malformed':
            (root / ws.DIR / 'ledger.jsonl').write_text('{')
        else:
            ws.record(root, 'item.added', dict(id='LOST'))
            monkeypatch.setattr(ws, 'now', lambda: now + datetime.timedelta(hours=25))
    with ws.calling(('claude', 'b')):
        ws.record(root, 'plan.session', {})
        assert watch('--wait', '--max', '1s')
        line, = watch('--due')
        assert 'LOST' in line and 'silent' in line
        assert 'LOST' not in str(watch())
        ws.record(root, 'item.updated', dict(id='LOST'))
    with ws.calling(('claude', 'c')):
        ws.record(root, 'plan.session', {})
        assert watch('--due') == []
        monkeypatch.setattr(ws, 'now', lambda: now + datetime.timedelta(hours=50))
        assert 'LOST' in str(watch())
        assert 'LOST' not in str(watch())


def test_private_watch_filters_events_and_shares_lane_replies(root, watch, monkeypatch):
    write_plan(root, [dict(id='I-1', repo='acme/app'), dict(id='I-2', repo='acme/app')])
    prs = [make_pr(), make_pr(43, body='WUWEI-Item: I-2')]
    monkeypatch.setattr(gh, 'run', lambda *a, **k: prs)
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'item.added', dict(id='I-1'))
    with ws.calling(('claude', 'b')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'item.added', dict(id='I-2'))
        assert watch('--due') == []
    with ws.calling(('claude', 'a')):
        ws.record(root, 'seat.stopped', dict(agent='foreign'))
        reply = plan.owe(root, 'thread', 'question', 'author', within='0m')
        monkeypatch.setenv('WUWEI_LANE', 'blue')
        plan.owe(root, 'thread2', 'other', 'author', within='0m')
        plan.owe(root, 'thread3', 'extra', 'author', within='0m')
        monkeypatch.delenv('WUWEI_LANE')
        for pr in prs:
            pr.update(headRefOid='new')
    with ws.calling(('claude', 'b')):
        assert set(watch('--due')) == {'acme/app#43 changed', f'reply {reply["id"]} due'}
        assert 'replies owed: 1' in str(watch())


def test_private_registered_job_and_session(root, watch, projects):
    state = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs'
    state.mkdir(parents=True)
    for job, sid in [('mine', 'b'), ('other', 'b'), ('gate', 'a')]:
        (state / f'{job}.json').write_text(json.dumps({'workspaceRoot': str(root), 'status': 'completed', 'sessionId': sid}), encoding='utf-8')
    write_plan(root, [dict(id=i, title=i, promise='ready', acceptance=['works'], host='session') for i in ('J', 'S', 'R')])
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        assert cli.main(['plan', 'run', 'J', '--job', str(state / 'mine.json')]) == 0
        assert cli.main(['plan', 'session', 'S', 'worker']) == 0
        assert cli.main(['plan', 'run', 'R', '--reason', 'done']) == 0
        watch()
        assert set(watch('--due')) == {'job mine completed', 'job gate completed'}
        assert {r['item'] for r in board.personal(root, board.rows(root))} == {'J', 'S', 'R'}


def test_private_activity_renews_all_claims(root, watch, monkeypatch):
    now = ws.now()
    write_plan(root, [dict(id='RECENT')])
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'item.added', dict(id='RECENT'))
        monkeypatch.setattr(ws, 'now', lambda: now + datetime.timedelta(hours=5))
        ws.record(root, 'watch.pass', {})
    with ws.calling(('claude', 'b')):
        ws.record(root, 'plan.session', {})
        monkeypatch.setattr(ws, 'now', lambda: now + datetime.timedelta(hours=28))
        assert watch('--due') == []
        monkeypatch.setattr(ws, 'now', lambda: now + datetime.timedelta(hours=30))
        assert 'RECENT' in str(watch('--due'))


def test_private_transfer_forgets_old_watch_links(root, watch, monkeypatch):
    write_plan(root, [dict(id=i, repo='acme/app') for i in ('I-1', 'I-2')])
    pr = make_pr()
    monkeypatch.setattr(gh, 'run', lambda *a, **k: [pr])
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        for item in ('I-1', 'I-2'):
            ws.record(root, 'item.added', dict(id=item))
        assert watch('--due') == []
        pr['headRefOid'] = 'updated'
        assert watch('--due') == ['acme/app#42 changed']
    with ws.calling(('claude', 'b')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'item.updated', dict(id='I-1'))
    with ws.calling(('claude', 'a')):
        monkeypatch.setattr(gh, 'run', lambda *a, **k: None)
        assert watch('--due') == []
        monkeypatch.setattr(gh, 'run', lambda *a, **k: [pr])
        assert watch('--due') == []


def test_private_ack_does_not_consume_a_peers_events(root, watch):
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        assert watch('--due') == []
        ws.record(root, 'seat.stopped', dict(agent='first'))
    with ws.calling(('claude', 'b')):
        ws.record(root, 'plan.session', {})
        assert watch('--due') == []
        watch('--ack', 'quiet')
    with ws.calling(('claude', 'a')):
        assert watch('--due') == ['first finished']


def test_one_ranked_handoff_names_every_id(root, watch, capsys):
    write_plan(root, [dict(id=f'Q-{i:03}', score=i, title='item') for i in range(100)])
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        assert watch('--wait', '--max', '1s') and not ws.rows(root, 'watch.unheld')
        line, = watch('--due')
        assert '100' in line and 'silent' in line
        assert ', '.join(f'Q-{i:03}' for i in reversed(range(100))) in line and line.count('Q-') == 100
        assert len(ws.rows(root, 'watch.unheld')) == 1
        assert cli.main(['plan']) == 0 and capsys.readouterr().out.count('Q-') == 100
    with ws.calling(('claude', 'b')):
        ws.record(root, 'plan.session', {})
        assert watch('--due') == []


@pytest.mark.parametrize('kind', ['seat.started', 'pr.raised'])
def test_registered_builder_must_be_a_planner_to_hold(root, watch, fake, capsys, kind):
    write_plan(root, [dict(id='I-1', title='change', repo='acme/app', host='session')])
    with ws.calling(('claude', 'planner')):
        ws.record(root, 'plan.session', {})
        assert cli.main(['plan', 'session', 'I-1', 'worker']) == 0
        capsys.readouterr()
    with ws.calling(('claude', 'worker')):
        if kind == 'pr.raised':
            from test_hook import plan_pass
            fake.prs['42'] = make_pr()
            plan_pass(root, 'worker', 'gh pr create', 'https://github.com/acme/app/pull/42')
        else:
            ws.record(root, kind, dict(item='I-1', agent='agent', role='builder'))
        assert cli.main(['status']) == 0 and ('I-1' in capsys.readouterr().out) == (kind == 'seat.started')
    with ws.calling(('claude', 'planner')):
        assert cli.main(['status']) == 0 and ('I-1' in capsys.readouterr().out) == (kind == 'pr.raised')


def test_private_pending_question_stays_with_holder(root, watch, monkeypatch):
    monkeypatch.delenv('WUWEI_OWNER', raising=False)
    write_plan(root, [dict(id='ASK', status='parked')])
    with ws.calling(('codex', 'a')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'item.added', dict(id='ASK'))
        ws.record(root, 'ask.posted', dict(id='q', item='ASK', url='unavailable'))
        assert watch('--due') == [cli.OWNER_LOGIN]
    with ws.calling(('codex', 'b')):
        ws.record(root, 'plan.session', {})
        assert watch('--due') == [] and cli.OWNER_LOGIN not in watch()


def test_sessionless_watch_keeps_the_existing_pr_baseline(root, watch, monkeypatch):
    import hashlib
    write_plan(root, [dict(id='I-1', repo='acme/app')])
    pr = make_pr()
    monkeypatch.setattr(gh, 'run', lambda *a, **k: [pr])
    prior = {'acme/app#42 changed': hashlib.sha256(json.dumps(pr, sort_keys=True).encode()).hexdigest()}
    ws.cache_put(root, 'watch', dict(seen=prior, current=prior))
    assert watch('--due') == []


def test_wrong_lane_run_leaves_claim(root, watch, monkeypatch, capsys):
    write_plan(root, [dict(id='TASK', title='code')])
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'item.added', dict(id='TASK'))
    with ws.calling(('claude', 'b')):
        ws.record(root, 'plan.session', {})
        monkeypatch.setenv('WUWEI_LANE', 'blue')
        assert cli.main(['plan', 'run', 'TASK', '--reason', 'work']) == 0
        capsys.readouterr()
        monkeypatch.delenv('WUWEI_LANE')
    with ws.calling(('claude', 'a')):
        assert cli.main(['status']) == 0 and 'TASK' in capsys.readouterr().out


def test_lane_destination_gets_handoff(root, watch, monkeypatch, capsys):
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        assert cli.main('plan add TASK work --lane blue --value 1 --time 1 --risk 1 --size 1'.split()) == 0
        capsys.readouterr()
        assert watch('--due') == []
    with ws.calling(('claude', 'b')):
        monkeypatch.setenv('WUWEI_LANE', 'blue')
        ws.record(root, 'plan.session', {})
        assert 'TASK' in str(watch('--due'))


@pytest.mark.parametrize('host', ['codex', 'claude'])
def test_job_registration_overrides_session_id(root, projects, watch, host):
    state = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs'
    state.mkdir(parents=True)
    for job in ['AWAY-99', 'gate', 'OTHER']:
        (state / f'{job}.json').write_text(json.dumps({'workspaceRoot': str(root), 'status': 'completed', 'sessionId': 'a'}), encoding='utf-8')
    write_plan(root, [dict(id=i, lane=lane, job=str(state / '../jobs' / f'{i}.json')) for i, lane in [('AWAY-99', 'blue'), ('OTHER', 'default')]])
    with ws.calling(('claude', 'peer')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'item.added', dict(id='OTHER'))
    with ws.calling((host, 'a')):
        ws.record(root, 'plan.session', {})
        assert watch('--due') == (['job gate completed'] if host == 'claude' else [])


def test_identified_record_seeds_jobs(root, watch, projects):
    path = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs/gate.json'
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({'workspaceRoot': str(root), 'status': 'completed', 'sessionId': 'a'}), encoding='utf-8')
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        watch('--record', 'checked')
        assert watch('--due') == []


def test_handoff_preserves_code_work(root, watch):
    write_plan(root, [dict(id='CODE', title='code')])
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        line, = watch('--due')
        assert 'plan run' not in line and all(word in line for word in ('seat', 'job', 'pull request'))
        assert 'kind' not in plan.find(root, 'CODE')


@pytest.mark.skipif(not hasattr(time, 'tzset'), reason='requires a selectable local time zone')
def test_reply_without_offset_uses_local_time(root, watch, monkeypatch):
    try:
        with monkeypatch.context() as m:
            m.setenv('TZ', 'PST8')
            time.tzset()
            m.setattr(ws, 'now', lambda: datetime.datetime.fromisoformat('2026-07-14T12:00:00+00:00'))
            write_plan(root, [dict(id='R-1', kind='reply', due='2026-07-14T10:00:00')])
            assert watch('--due') == []
    finally:
        time.tzset()


def test_record_follows_successful_processing(root, watch, monkeypatch):
    def fail(root):
        raise ValueError('failed')
    monkeypatch.setattr(cli, '_day', fail)
    assert cli.main(['watch', '--record', 'checked']) == 2
    assert not ws.rows(root, 'watch.pass')


def test_nonplanner_cannot_consume_handoff(root, watch):
    write_plan(root, [dict(id='UNHELD')])
    with ws.calling(('claude', 'child')):
        assert watch('--due') == []
    with ws.calling(('claude', 'parent')):
        ws.record(root, 'plan.session', {})
        assert 'UNHELD' in str(watch('--due'))


@pytest.mark.parametrize('change', ['move', 'restore'])
def test_handoff_after_new_event(root, watch, monkeypatch, capsys, change):
    add = 'plan add TASK work --value 1 --time 1 --risk 1 --size 1 --lane'.split()
    with ws.calling(('claude', 'a')):
        assert cli.main([*add, 'blue']) == 0
    with ws.calling(('claude', 'b')):
        monkeypatch.setenv('WUWEI_LANE', 'blue')
        ws.record(root, 'plan.session', {})
        capsys.readouterr()
        assert 'TASK' in str(watch('--due'))
        assert watch('--due') == []
        if change == 'move':
            monkeypatch.delenv('WUWEI_LANE')
            assert cli.main([*add, 'green']) == 0
            monkeypatch.setenv('WUWEI_LANE', 'green')
        else:
            assert cli.main(['plan', 'park', 'TASK', '--reason', 'later']) == 0
            assert cli.main(['plan', 'restore', 'TASK']) == 0
        capsys.readouterr()
        assert 'TASK' in str(watch('--due'))
        assert watch('--due') == []


def test_an_id_of_something_else_is_no_new_event(root, watch):
    from conftest import answered
    from wuwei import hook
    with ws.calling(('claude', 'b')):
        ws.record(root, 'plan.session', {})
        event = answered(root, ['scope: lunch?'], {'scope: lunch?': 'Yes'}, 'a')
        name = event['tool_use_id']
        write_plan(root, [dict(id=name, added='2026-10-01')])
        assert name in str(watch('--due'))

        def last():
            return board.flow(root, [dict(item=name, pr=None, gaps=[])])[0]['last']
        before = last()
        hook.handle(root, 'PostToolUse', event)
        assert ws.rows(root, 'prompt')[-1]['data']['id'] == name
        assert name not in str(watch('--due')) and last() == before


def test_a_seat_started_during_the_reads_keeps_its_item(root, watch, monkeypatch):
    from wuwei import hook
    write_plan(root, [dict(id='NEXT', repo='acme/app'), dict(id='BUSY')])
    event = dict(session_id='a', tool_name='Agent', tool_input=dict(subagent_type='builder', prompt='Item: BUSY'))

    def listing(*args, **kwargs):
        with ws.calling(('claude', 'a')):
            hook.handle(root, 'PostToolUse', dict(event, tool_response=dict(agentId='one')))
        return []
    with ws.calling(('claude', 'b')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'item.updated', dict(id='NEXT'))
        monkeypatch.setattr(gh, 'run', listing)
        assert 'BUSY' not in str(watch('--due')) and board.running(root)
        monkeypatch.setattr(gh, 'run', lambda *args, **kwargs: [])
        later = ws.now() + datetime.timedelta(hours=25)
        monkeypatch.setattr(ws, 'now', lambda: later)
        assert 'BUSY' in str(watch('--due'))


@pytest.mark.parametrize('role', ['builder', 'sentinel-arch'])
def test_live_seat_across_lanes(root, watch, monkeypatch, capsys, role):
    from wuwei import hook
    add = 'plan add TASK work --value 1 --time 1 --risk 1 --size 1 --promise ready --accept works'.split()
    with ws.calling(('claude', 'a')):
        assert cli.main(add) == 0
        event = dict(session_id='a', tool_name='Agent', tool_input=dict(subagent_type=role, prompt='Item: TASK'))
        hook.handle(root, 'PostToolUse', dict(event, tool_response=dict(agentId='one')))
        assert board.running(root)
        assert cli.main([*add, '--lane', 'blue']) == 0
    with ws.calling(('claude', 'b')):
        monkeypatch.setenv('WUWEI_LANE', 'blue')
        ws.record(root, 'plan.session', {})
        capsys.readouterr()
        assert watch('--due') == []
        assert 'held by session a' in str(hook.handle(root, 'PreToolUse', dict(event, session_id='b')))


def test_peer_words_stay_out_of_updates(root, watch, capsys, fake):
    from test_hook import plan_pass
    write_plan(root, [dict(id='PRIVATE TASK', title='secret', repo='acme/app')])
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'seat.started', dict(item='PRIVATE TASK', role='builder', agent='private'))
        ws.record(root, 'seat.stopped', dict(agent='private'))
        ws.record(root, 'prompt', dict(answers={'scope: general?': 'secret'}))
        ws.record(root, 'watch.pass', dict(summary='secret'))
        ws.record(root, 'seat.started', dict(item='PRIVATE TASK', role='builder', agent='second'))
    with ws.calling(('claude', 'b')):
        assert plan_pass(root, 'b') is None
        assert watch('--due') == []
        assert watch() == ['last pass: never; replies owed: 0 (0 overdue)']
        assert cli.main(['idle']) == 1
        text = capsys.readouterr().out
        assert 'work in progress' in text and 'PRIVATE' not in text and 'secret' not in text


def test_workspace_jobs_and_registration(root, watch, projects):
    state = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs'
    state.mkdir(parents=True)
    for name, folder in [('local', root), ('foreign', root.parent), ('unknown', None)]:
        (state / f'{name}.json').write_text(json.dumps({'status': 'completed', 'sessionId': 'a',
                                                         'workspaceRoot': str(folder) if folder else None}), encoding='utf-8')
    job = root / 'builder.json'
    outside = root.parent / 'outside.json'
    for path in [job, outside]:
        path.write_text(json.dumps({'wuwei': True, 'status': 'completed'}), encoding='utf-8')
    write_plan(root, [{'id': 'J', 'job': job.name}, {'id': 'X', 'job': str(outside), 'status': 'done'}])
    assert set(watch('--due')) == {'job local completed', 'job builder.json completed'}
    watch('--ack', 'read')
    assert watch('--due') == []
    with ws.calling(('claude', 'a')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'item.added', {'id': 'J'})
        assert set(watch('--due')) == {'job local completed', 'job builder.json completed'}


def test_registered_link_is_ignored(root, watch):
    target = root / 'target.json'
    target.write_text(json.dumps({'status': 'completed'}), encoding='utf-8')
    try:
        (root / 'link.json').symlink_to(target)
    except OSError:
        pytest.skip('no links')
    write_plan(root, [{'id': 'L', 'job': 'link.json'}])
    assert watch('--due') == []


def test_registered_workspace_roots(root, projects, watch):
    jobs = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs'
    jobs.mkdir(parents=True)
    records = {'nested': root / 'worktrees/codex-123', 'sibling': root.with_name(root.name + '-other'),
               'outside': root.parent, 'local': root, 'missing': None}
    for name, folder in records.items():
        (jobs / f'{name}.json').write_text(json.dumps({'workspaceRoot': str(folder) if folder else None,
                                                       'status': 'completed', 'wuwei': True}), encoding='utf-8')
    write_plan(root, [{'id': name, 'job': str(jobs / f'{name}.json')} for name in records])
    expected = {'job nested completed', 'job local completed'}
    assert set(watch('--due')) == expected
    with ws.calling(('codex', 'planner')):
        ws.record(root, 'plan.session', {})
        for name in records:
            ws.record(root, 'item.added', {'id': name})
        assert set(watch('--due')) == expected


@pytest.mark.parametrize('names,status', [(('first/job.json', 'other/job.json'), 'completed'),
                                          (('job.1', 'job.2'), 'completed'), (('build.a', 'build.b'), 'failed')])
def test_background_job_identity(root, watch, names, status):
    for name in names:
        path = root / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({'wuwei': True, 'status': status}), encoding='utf-8')
        write_plan(root, [{'id': 'J', 'job': str(path)}])
        assert watch('--due') == [f'job {name} {status}']
        watch('--ack', 'read')
        assert watch('--due') == []


def test_workspace_alias(root, projects, watch):
    alias = root.with_name('alias')
    folder = root / 'jobs'
    folder.mkdir()
    try:
        alias.symlink_to(root, target_is_directory=True)
        (root / 'link').symlink_to(folder, target_is_directory=True)
    except OSError:
        pytest.skip('no directory links')
    jobs = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs'
    jobs.mkdir(parents=True)
    (jobs / 'gate.json').write_text(json.dumps({'workspaceRoot': str(alias), 'status': 'completed'}), encoding='utf-8')
    for name in ('ok', 'linked', 'plain'):
        (folder / f'{name}.json').write_text(json.dumps({'status': 'completed', 'wuwei': name != 'plain'}), encoding='utf-8')
    write_plan(root, [{'id': name, 'job': str(alias / sub / f'{name}.json')} for name, sub in
                      [('ok', 'jobs'), ('linked', 'link'), ('plain', 'jobs')]])
    assert set(watch('--due')) == {'job gate completed', 'job jobs/ok.json completed'}


@pytest.mark.parametrize('kind', ['companion', 'registered', 'background'])
def test_jobs_follow_workspace_boundaries(root, projects, watch, kind, tmp_path_factory):
    jobs = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs'
    jobs.mkdir(parents=True)
    checkout, independent, linked = (root / name for name in ('checkout', 'independent', 'linked'))
    (checkout / '.git').mkdir(parents=True)
    elsewhere = tmp_path_factory.mktemp('elsewhere')
    for folder in (independent, elsewhere):
        (folder / ws.DIR).mkdir(parents=True)
        (folder / ws.DIR / 'config.toml').write_text('', encoding='utf-8')
    gitdir = elsewhere / '.git/worktrees/linked'
    gitdir.mkdir(parents=True)
    linked.mkdir()
    (linked / '.git').write_text(f'gitdir: {gitdir}\n', encoding='utf-8')
    (gitdir / 'commondir').write_text('../..\n', encoding='utf-8')
    assert ws.find(linked) == elsewhere
    items = []
    for folder in (checkout, independent, linked, root / 'removed'):
        path = folder / 'task.json' if kind == 'background' else jobs / f'{folder.name}.json'
        if path.parent.exists():
            record = {'wuwei': True} if kind == 'background' else {'workspaceRoot': str(folder)}
            path.write_text(json.dumps({**record, 'status': 'completed'}), encoding='utf-8')
        if kind != 'companion':
            items.append({'id': folder.name, 'job': str(path)})
    write_plan(root, items)
    expected = {'job checkout/task.json completed'} if kind == 'background' else {'job checkout completed', 'job removed completed'}
    assert set(watch('--due')) == expected


def test_owned_registration_with_parent_step(root, projects, watch):
    jobs = projects.parent / 'plugins/data/codex-openai-codex/state/work/jobs'
    jobs.mkdir(parents=True)
    (jobs / 'ours.json').write_text(json.dumps({'workspaceRoot': str(root), 'status': 'completed'}), encoding='utf-8')
    write_plan(root, [{'id': 'J', 'job': str(jobs / '../jobs/ours.json')}])
    with ws.calling(('codex', 'planner')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'item.added', {'id': 'J'})
        assert watch('--due') == ['job ours completed']


def test_stamp_queued_writes(root, stamp, monkeypatch, capsys):
    ws.set_config(root, 'allow', 'owner-on-github')
    monkeypatch.setenv('WUWEI_OWNER', 'owner')
    ws.record(root, 'ask.posted', {'id': 'q', 'url': 'issue'})
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now)
    monkeypatch.setattr(ws, 'day_end', lambda root: now - datetime.timedelta(hours=1))
    writes = []
    def first():
        nonlocal now
        writes.append(1)
        now += datetime.timedelta(seconds=6)
    monkeypatch.setattr(cli, '_answered', lambda *a: [first, lambda: writes.append(2)])
    monkeypatch.setattr(cli, '_login', lambda: 'bot')
    args = ['watch', '--wait', '--max', '10s']
    stamp(*args)
    assert cli.main(args) == 0 and writes == [1]
    out, err = capsys.readouterr()
    assert set(out.splitlines()) == {'owner answer pending', 'day ended'} and err.count('doors are OFF') == 1


def test_stamp_extend(root, stamp):
    args = ['watch', '--extend', '1h', '--source', 'chat']
    stamp(*args)
    assert cli.main(args) == 2 and not ws.rows(root, 'day.extended')
