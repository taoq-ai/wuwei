import datetime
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
    def finish(seconds):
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
    watch('--record', 'nothing changed')
    assert ws.rows(root, 'watch.pass')[-1]['data']['summary'] == 'nothing changed'


def test_only_planned_pr_changes_wake(root, watch, monkeypatch):
    write_plan(root, [{'id': 'I-1', 'repo': 'acme/app', 'status': 'open'}])
    pr = make_pr(checks=None)
    prs = [pr, make_pr(9, body='', head='other') | {'headRefName': 'other'}]
    def listing(args):
        assert args[:2] == ['pr', 'list'] and 'statusCheckRollup' in args[-1]
        return prs
    monkeypatch.setattr(gh, 'run', listing)
    def finish(seconds):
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
    watch('--record', 'nothing changed')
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
    watch('--record', 'nothing changed')
    assert watch('--due') == ['owner answer']


def test_deadline_uses_offset_and_handles_partial_state(root, watch, monkeypatch):
    monkeypatch.setattr(ws, "now", lambda: datetime.datetime.fromisoformat("2020-01-01T08:01:00+00:00"))
    plan.owe(root, 'thread', 'question', 'author', due='2020-01-01T10:00:00+02:00')
    ws.cache_put(root, 'watch', ['invalid'])
    (root / ws.DIR / 'ledger.jsonl').write_text('{}\n')
    assert len(watch('--due')) == 1


def test_a_failed_listing_does_not_close_a_pr(root, watch, monkeypatch):
    write_plan(root, [{'id': 'I-1', 'repo': 'acme/app', 'status': 'open'}])
    monkeypatch.setattr(gh, 'run', lambda args: [make_pr()])
    assert watch('--due') == []
    monkeypatch.setattr(gh, 'run', lambda args: 'unreadable')
    assert watch('--due') == []
    monkeypatch.setattr(gh, 'run', lambda args: [])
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
