import datetime

import pytest
from conftest import OLD, footer, make_pr, write_plan
from test_evidence import attest, standard
from wuwei import board, evidence, gh, plan, ws
from wuwei.__main__ import main


@pytest.fixture
def digest(root, monkeypatch, capsys):
    monkeypatch.chdir(root)

    def read(*args):
        capsys.readouterr()
        assert main(['digest', *args]) == 0
        return capsys.readouterr().out
    return read


def merged(fake, n, item='I-1'):
    fake.prs[str(n)] = dict(make_pr(n, state='MERGED', body=footer(item)), mergedAt=ws.now().isoformat(timespec='seconds'))


def test_three_once(root, digest, fake):
    standard(root)
    assert digest() == ''
    merged(fake, 1)
    merged(fake, 2, 'other')
    ws.record(root, 'merge.checked', {'pr': 'acme/app#1'})
    ws.record(root, 'item.done', {'id': 'other', 'reason': 'merged as acme/app#2'})
    main(['plan', 'run', 'I-1', '--reason', 'ok https://example.org/run'])
    out = digest()
    assert len(out.splitlines()) == 3
    for url in ('https://github.com/acme/app/pull/1', 'https://github.com/acme/app/pull/2', 'https://example.org/run'):
        assert out.count(url) == 1
    assert digest() == ''
    main(['plan', 'done', 'I-1', '--reason', 'final'])
    assert 'final' in digest('--since', ws.today())
    assert 'final' in digest()
    assert digest() == ''
    assert main(['digest', '--since', 'bad']) == 2


def test_outage(root, fake, digest, monkeypatch):
    merged(fake, 3)
    later = ws.now() + datetime.timedelta(hours=1)
    monkeypatch.setattr(ws, 'now', lambda: later)
    with monkeypatch.context() as patch:
        patch.setattr(gh, 'merged_prs', lambda *a, **k: (_ for _ in ()).throw(gh.GhError('offline')))
        assert 'merges unknown' in digest()
        assert digest() == ''
    assert '/pull/3' in digest()
    assert digest() == ''


def test_in_flight(root, fake, digest, monkeypatch):
    read = gh.merged_prs

    def during(*args, **kwargs):
        result = read(*args, **kwargs)
        if not fake.prs:
            record_run(root, 'R', 'during')
        merged(fake, 5)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(gh, 'merged_prs', during)
        assert digest() == ''
    with monkeypatch.context() as patch:
        patch.setattr('sys.stdout.flush', lambda: (_ for _ in ()).throw(BrokenPipeError()))
        with pytest.raises(BrokenPipeError):
            board.digest(root)
    out = digest()
    assert 'during' in out and '/pull/5' in out
    assert digest() == ''


def test_scope(root, fake, digest, monkeypatch):
    write_plan(root, [{'id': i, 'title': i, 'repo': 'acme/app'} for i in ('A', 'B')])
    for n, i in enumerate('AB', 1):
        with ws.calling(('claude', i)):
            ws.record(root, 'plan.session', {})
            ws.record(root, 'item.added', {'id': i})
            record_run(root, i, 'result' + i)
        merged(fake, n, i)
    later = ws.now() + datetime.timedelta(minutes=1)
    monkeypatch.setattr(ws, 'now', lambda: later)
    for n, i in enumerate('AB', 1):
        with ws.calling(('claude', i)):
            out = digest()
            assert 'result' + i in out and f'/pull/{n}' in out and len(out.splitlines()) == 2
            assert digest() == ''
    assert len(digest().splitlines()) == 4


def test_wait_stale_and_safe(root, fake, digest, monkeypatch):
    standard(root)
    (root / ws.DIR / 'canary').write_text('hidden', encoding='utf-8')
    stamp = ws.record(root, 'seat.started', {'item': 'I-1', 'role': 'builder'})['ts']
    assert digest() == ''
    later = ws.now() + datetime.timedelta(hours=5)
    monkeypatch.setattr(ws, 'now', lambda: later)
    out = digest()
    assert 'stale' in out and 'builder started' in out and board.when(stamp).strftime('%d %b %H:%M') in out
    assert digest() == ''
    plan.mark(root, 'I-1', 'parked', 'owner: choose\n\033hidden')
    out = digest()
    assert 'choose' in out and 'hidden' not in out and '\033' not in out and len(out.splitlines()) == 1
    assert digest() == ''
    for n in range(14):
        record_run(root, f'R-{n}', 'hidden\n' + 'x' * 600)
    out = digest()
    assert '2 left out' in out and len(out.splitlines()) == 13 and 'hidden' not in out and len(out) < 4000


@pytest.mark.parametrize('case', ['clean', 'draft', 'old', 'gap', 'owner', 'young'])
def test_stall(root, fake, digest, monkeypatch, case):
    standard(root)
    for gate in ('arch', 'quality', 'security'):
        attest(root, gate)
    fake.prs['42'] = dict(make_pr(reviews=[('peer', 'APPROVED', OLD if case == 'old' else 'a' * 40)],
                                   checks='FAILURE' if case == 'gap' else 'SUCCESS'), isDraft=case == 'draft')
    if case == 'owner':
        monkeypatch.setattr(evidence, 'owner_due', lambda *a: 'rule')
    later = ws.now() + datetime.timedelta(hours=1 if case == 'young' else 5)
    monkeypatch.setattr(ws, 'now', lambda: later)
    for out in (board.text(board.compute(root)), digest()):
        assert ('stalled: approved, no gaps, not merged' in out) == (case == 'clean'), out
        if case in ('draft', 'old', 'gap'):
            assert 'stale:' in out
        if case == 'owner':
            assert 'owner review needed' in out and 'stale' not in out
    assert digest() == ''


def test_workspace_question_until_answer(root, fake, digest):
    ws.record(root, 'ask.posted', {'id': 'q', 'question': 'ship?', 'url': 'https://example.org/q'})
    with ws.calling(('claude', 'A')):
        assert digest() == ''
    assert 'ship?' in digest()
    assert digest() == ''
    ws.record(root, 'prompt', {'id': 'q', 'answers': {'ship?': 'yes'}})
    assert digest('--since', ws.today()) == ''


def test_window_and_late_sync(root, fake, digest, monkeypatch):
    now = ws.now()
    with monkeypatch.context() as patch:
        patch.setattr(ws, 'now', lambda: now - datetime.timedelta(days=2))
        merged(fake, 9)
        record_run(root, 'R', 'old')
    assert digest() == ''
    assert 'old' in digest('--since', (now - datetime.timedelta(days=3)).isoformat())
    with monkeypatch.context() as patch:
        patch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=3))
        patch.setattr(ws, 'clone', lambda root: 'other')
        record_run(root, 'R', 'late')
    assert 'late' in digest()
    assert digest() == ''


def test_two_readers(root, fake, capsys, monkeypatch):
    import concurrent.futures
    import threading

    monkeypatch.chdir(root)
    both = threading.Barrier(2)

    def hold_first(*args, **kwargs):
        try:
            both.wait(timeout=0.5)
        except threading.BrokenBarrierError:
            pass  # the second reader waits on the digest lock
        return []

    monkeypatch.setattr(gh, 'merged_prs', hold_first)
    record_run(root, 'R', 'once')
    capsys.readouterr()
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        list(pool.map(board.digest, [root, root]))
    assert capsys.readouterr().out.count('once') == 1


def test_owner_merge_wait(root, fake, digest, monkeypatch):
    standard(root)
    ws.set_config(root, 'allow', 'auto-merge')
    fake.prs['42'] = dict(make_pr(files=('infra/main.tf', 'tests/test_app.py'), reviews=[('owner', 'APPROVED')]), mergeableState='clean')
    for gate in ('arch', 'quality', 'security'):
        attest(root, gate)
    later = ws.now() + datetime.timedelta(hours=5)
    monkeypatch.setattr(ws, 'now', lambda: later)
    for out in (board.text(board.compute(root)), digest()):
        assert 'owner merge needed' in out and 'stalled' not in out and 'stale' not in out
    assert digest() == ''


def test_digest_reuses_board_evidence(root, fake, digest, capsys):
    standard(root)
    fake.prs['42'] = make_pr()
    board.compute(root)
    assert 'reading acme/app' in capsys.readouterr().err
    fake.calls.clear()
    board.digest(root)
    assert not capsys.readouterr().err
    assert ['api', 'repos/acme/app/pulls/42'] not in fake.calls
    ws.set_config(root, 'allow', 'auto-merge')
    board.digest(root)
    assert ['api', 'repos/acme/app/pulls/42'] in fake.calls


def test_merge_closes_only_existing_item(root, fake, digest):
    standard(root)
    merged(fake, 4)
    assert '/pull/4' in digest()
    assert plan.find(root, 'I-1')['status'] == 'done'


def test_stall_link_and_resumption(root, fake, digest, monkeypatch):
    standard(root)
    fake.prs['42'] = make_pr(reviews=[('peer', 'APPROVED')])
    for gate in ('arch', 'quality', 'security'):
        attest(root, gate)
    later = ws.now() + datetime.timedelta(hours=5)
    monkeypatch.setattr(ws, 'now', lambda: later)
    assert 'https://github.com/acme/app/pull/42' in digest()
    ws.record(root, 'pr.raised', {'item': 'I-1', 'pr': 'acme/app#42'})
    assert digest() == ''
    later += datetime.timedelta(hours=5)
    assert 'stalled' in digest()


def test_stale_session_builder_keeps_board_reason(root, fake, digest, monkeypatch):
    stamp = ws.now()
    write_plan(root, [{'id': 'S', 'title': 'task', 'repo': 'acme/app', 'host': 'session', 'session': 'worker', 'added': stamp.isoformat()}])
    monkeypatch.setattr(ws, 'now', lambda: stamp + datetime.timedelta(hours=5))
    assert 'no PR from builder session worker' in digest()


def test_stale_merge_cannot_close_a_new_item(root, fake, digest):
    write_plan(root, [{'id': 'I-1', 'title': 'task', 'repo': 'acme/app', 'added': ws.now().isoformat()}])
    merged(fake, 4)
    fake.prs['4']['mergedAt'] = (ws.now() - datetime.timedelta(hours=1)).isoformat()
    assert '/pull/4' in digest()
    assert plan.find(root, 'I-1').get('status', 'open') == 'open'


def test_crowded_first_message(root, fake, digest, monkeypatch):
    now = datetime.datetime(2026, 12, 24, 18, 12, tzinfo=datetime.UTC)
    monkeypatch.setattr(ws, 'now', lambda: now)
    (root / ws.DIR / 'standards.md').write_text('WIP limit: 15\n', encoding='utf-8')
    items = [{'id': f'W-{n}', 'title': f'Export {n}', 'repo': 'acme/app', 'status': 'open',
              'approved': True, 'added': '2026-12-23'} for n in range(125)]
    for n in range(13):
        items[n].update(host='session', session=f'worker-{n}', added='2026-12-24T18:00Z' if n else '2026-12-24T12:12Z')
    for item in items[1:9]:
        item.update(promise='Export totals', acceptance=['Counts agree'])
    (root / 'job.json').write_text('{"status":"completed"}', encoding='utf-8')
    items[13].update(after=['W-0'])
    items[14].update(approved=False)
    for n in range(3):
        merged(fake, n+1, f'M-{n}')
        items.append({'id': f'M-{n}', 'title': 'done', 'repo': 'acme/app', 'status': 'done'})
    write_plan(root, items)
    for sid, ids in [('east', ['M-0', 'M-1', 'W-1', 'W-13', 'W-14', 'W-90']), ('west', ['M-2', 'W-2'])]:
        with ws.calling(('claude', sid)):
            ws.record(root, 'plan.session', {})
            for item in ids:
                ws.record(root, 'item.added', {'id': item})
            run = 'W-1' if sid == 'east' else 'W-2'
            for n in range(3 if sid == 'east' else 4, 9, 2):
                assert main(['plan', 'run', f'W-{n}', '--job', 'job.json', '--reason', 'starting']) == 0
            assert main(['plan', 'run', run, '--job', 'job.json']) == 0
            for reason in ('incomplete', 'verified'):
                assert main(['plan', 'run', run, '--reason', reason]) == 0
            assert main(['plan', 'run', run, '--job', 'job.json', '--reason', 'retry']) == 0
    ws.record(root, 'ask.posted', {'id': 'q', 'question': 'Ship today?', 'url': 'https://example.org/q'})
    # Session builders hold WIP slots. The claims above belong to two planner sessions.
    assert sum('queued: 13 items' in g['text'] for r in board.compute(root) for g in r['gaps']) > 100
    first = 'Merged: feat: change 1 https://github.com/acme/app/pull/1\n'
    second = 'Merged: feat: change 2 https://github.com/acme/app/pull/2\n'
    results = 'Export 1: incomplete (W-1)\nExport 1: verified (W-1)\n'
    assert digest() == (first + 'Ship today? https://example.org/q\n'
                        'Export 0: stale: no PR from builder session worker-0 (added 24 Dec 12:12 UTC) W-0\n'
                        + second + 'Merged: feat: change 3 https://github.com/acme/app/pull/3\n'
                        + results + 'Export 2: incomplete (W-2)\nExport 2: verified (W-2)\n')
    assert digest() == ''
    with ws.calling(('claude', 'east')):
        assert digest() == first + second + results
        assert digest() == ''


def test_overflow_retries_only_results(root, fake, digest, monkeypatch):
    for n in range(1, 15):
        merged(fake, n)
    for n in range(11):
        for state in ('pending', 'finished'):
            record_run(root, f'R-{n}', f'{state} {n}')
    ws.record(root, 'ask.posted', {'id': 'q', 'question': 'Ship?', 'url': 'https://example.org/q'})
    later = ws.now() + datetime.timedelta(hours=1)
    monkeypatch.setattr(ws, 'now', lambda: later)
    first = digest()
    assert first.count('Merged:') == 11 and first.splitlines()[1] == 'Ship? https://example.org/q' and first.endswith('25 left out\n')
    second = digest()
    assert second.startswith('Merged: feat: change 12 ') and second.count('Merged:') == 3
    assert second.count('finished') == 4 and second.endswith('13 left out\n')
    assert digest().endswith('1 left out\n')
    assert digest() == 'Run: finished 10 (R-10)\n'
    assert digest() == ''


def test_run_owed_and_holds(root, fake, digest, monkeypatch):
    now = datetime.datetime(2026, 12, 24, 12, 12, tzinfo=datetime.UTC)
    monkeypatch.setattr(ws, 'now', lambda: now)
    items = [{'id': i, 'title': i, 'repo': 'acme/app', 'kind': 'run', 'added': ws.today(),
              'reason': 'long history; code merged as acme/app#7, run owed'} for i in ('owed', 'blocked', 'held', 'date')]
    items[1].update(after=['owed'])
    items[2].update(repo='acme/paused')
    board.andon(root, 'acme/paused', 'pause')
    items[3].update(status='parked', reason='next month')
    write_plan(root, items)
    ws.record(root, 'item.open', {'id': 'owed'})
    now += datetime.timedelta(hours=6)
    assert digest() == 'owed: stalled: run still owed (item open 24 Dec 12:12 UTC) owed\n'


@pytest.mark.parametrize('case', ['clean', 'draft', 'red', 'owner'])
def test_auto_merge_matches_unlisted_check(root, fake, case):
    standard(root)
    ws.set_config(root, 'allow', 'auto-merge')
    files = ('infra/main.tf' if case == 'owner' else 'src/app.py', 'tests/test_app.py')
    fake.prs['42'] = dict(make_pr(files=files, checks='FAILURE' if case == 'red' else 'SUCCESS',
                                   reviews=[('owner', 'APPROVED')]), isDraft=case == 'draft', mergeableState='clean')
    for gate in ('arch', 'quality', 'security'):
        attest(root, gate)
    original = {}
    expected = evidence.gaps(root, 'acme/app', 42, None, original)
    found, audit = evidence.check(root, 'acme/app', 42, gh.open_prs('acme/app')[0])
    assert (found, audit) == (expected, original)
    assert bool(audit and not found) == (case == 'clean')


def test_owner_before_stopped_builder_and_job(root, fake, digest, monkeypatch):
    stamp = ws.now()
    items = [{'id': i, 'title': i, 'repo': 'acme/app', 'status': 'open', 'added': ws.today()} for i in ('build', 'job', 'wait', 'review')]
    items[1].update(kind='run', job='job.json')
    (root / 'job.json').write_text('{"status":"failed"}', encoding='utf-8')
    items[2].update(status='parked', reason='owner: confirm')
    write_plan(root, items)
    for i, role in [('build', 'builder'), ('review', 'reviewer')]:
        ws.record(root, 'seat.started', {'item': i, 'role': role})
        ws.record(root, 'seat.stopped', {'item': i, 'role': role})
    monkeypatch.setattr(ws, 'now', lambda: stamp + datetime.timedelta(hours=6))
    lines = digest().splitlines()
    assert len(lines) == 3 and lines[0].startswith('wait: waiting on owner: confirm')
    assert any('build: stale: no pull request yet (builder stopped' in line for line in lines)
    assert any('job: stale: run unfinished' in line for line in lines)


def test_cut_at_word_keeps_link(root, fake, digest):
    merged(fake, 1)
    fake.prs['1']['title'] = 'clear ' * 19 + 'description'
    assert digest() == 'Merged: ' + 'clear ' * 8 + 'clear... https://github.com/acme/app/pull/1\n'
    merged(fake, 2)
    fake.prs['2']['title'] = 'x' * 160
    assert digest() == 'Merged: ' + 'x' * 57 + '... https://github.com/acme/app/pull/2\n'


def test_andon_holds_session(root, fake, digest, monkeypatch):
    stamp = ws.now()
    write_plan(root, [{'id': 'S', 'title': 'task', 'repo': 'acme/app', 'host': 'session', 'session': 'worker', 'added': stamp.isoformat()}])
    board.andon(root, 'acme/app', 'hold')
    monkeypatch.setattr(ws, 'now', lambda: stamp + datetime.timedelta(hours=6))
    assert digest() == ''


def test_andon_holds_pr(root, fake, digest, monkeypatch):
    standard(root)
    fake.prs['42'] = make_pr()
    board.andon(root, 'acme/app', 'hold')
    later = ws.now() + datetime.timedelta(hours=6)
    monkeypatch.setattr(ws, 'now', lambda: later)
    assert digest() == ''


def test_old_run_started_work(root, fake, digest, monkeypatch):
    standard(root)
    main(['plan', 'run', 'I-1', '--reason', 'first attempt'])
    later = ws.now() + datetime.timedelta(days=2)
    monkeypatch.setattr(ws, 'now', lambda: later)
    assert 'stale: run unfinished (item open' in digest()


def test_owner_turns_and_result_retry(root, fake, digest):
    write_plan(root, [{'id': f'Q-{n}', 'title': 'Choose', 'status': 'parked', 'reason': 'owner: confirm'} for n in range(5)])
    for n in range(13):
        record_run(root, f'R-{n}', 'done')
    first = digest()
    assert first.count('Run:') == 7 and first.count('waiting on owner') == 5 and first.endswith('6 left out\n')
    assert digest() == ''.join(f'Run: done (R-{n})\n' for n in range(7, 13))
    assert digest() == ''


def test_job_start_is_work_without_result(root, fake, digest, monkeypatch):
    write_plan(root, [{'id': 'X', 'title': 'Export', 'repo': 'acme/app', 'promise': 'Export', 'acceptance': ['Counts agree']}])
    (root / 'job.json').write_text('{"status":"completed"}', encoding='utf-8')
    assert main(['plan', 'run', 'X', '--job', 'job.json', '--reason', 'starting']) == 0
    assert ws.rows(root, 'item.open')[-1]['data']['job'] is True
    assert digest() == ''
    later = ws.now() + datetime.timedelta(hours=6)
    monkeypatch.setattr(ws, 'now', lambda: later)
    assert 'stale: run unfinished (item open' in digest()
    record_run(root, 'X', 'old format')
    assert digest() == 'Export: old format (X)\n'


def test_newest_includes_done_and_keeps_merge_evidence(root, fake, digest):
    standard(root)
    merged(fake, 1)
    main(['plan', 'run', 'I-1', '--reason', 'partial'])
    main(['plan', 'done', 'I-1', '--reason', 'all counts agree'])
    assert digest() == 'Merged: feat: change 1 https://github.com/acme/app/pull/1\nchange: partial (I-1)\nchange: all counts agree (I-1)\n'
    assert digest() == ''


def test_stale_work_gets_an_alert_slot(root, fake, digest, monkeypatch):
    stamp = ws.now()
    write_plan(root, [{'id': 'S', 'title': 'task', 'repo': 'acme/app', 'host': 'session', 'session': 'worker', 'added': stamp.isoformat()}])
    monkeypatch.setattr(ws, 'now', lambda: stamp + datetime.timedelta(hours=6))
    for n in range(12):
        merged(fake, n+1)
    first = digest()
    assert first.count('Merged:') == 11 and 'stale:' in first
    assert digest().count('Merged:') == 1
    assert digest() == ''


@pytest.mark.parametrize('case', ['long', 'done', 'session', 'links', 'overflow'])
def test_evidence_survives(root, fake, digest, case):
    write_plan(root, [{'id': 'X', 'title': 'Export', 'repo': 'acme/app', 'host': 'session'}])
    urls = ['https://example.org/' + str(n) + ('x' * 170 if case == 'overflow' else '') for n in range(2)]
    main(['plan', 'run', 'X', '--reason', 'passed ' * 25 + urls[0] if case == 'long' else 'first ' + urls[0]])
    if case in ('links', 'overflow'):
        main(['plan', 'run', 'X', '--reason', 'second ' + urls[1]])
    evidence_hash = ws.rows(root, 'item.open')[0]['hash']
    if case in ('done', 'session'):
        main(['plan', case, 'X', *(['worker'] if case == 'session' else [])])
    out = digest()
    assert len(out.splitlines()[0]) <= 300
    if case in ('done', 'session'):
        assert out == f'Export: first {urls[0]} (X)\n'
        assert ws.rows(root, 'digest')[-1]['data']['sent'] == [evidence_hash]
    if case in ('links', 'overflow'):
        assert urls[1] in out and 'second' in out and 'first' in out
    if case == 'overflow':
        assert len(out.splitlines()) == 2
    assert urls[0] in out and digest() == ''


def test_skew_and_append_order(root, fake, digest, monkeypatch):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    standard(root)
    assert digest() == ''
    stamp -= datetime.timedelta(minutes=1)
    merged(fake, 4, 'other')
    plan.mark(root, 'I-1', 'parked', 'owner: choose')
    assert '/pull/4' in digest()
    assert digest() == ''


def test_clock_rollback_wait(root, fake, digest, monkeypatch):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    standard(root)
    assert digest() == ''
    stamp -= datetime.timedelta(minutes=1)
    plan.mark(root, 'I-1', 'parked', 'owner: choose')
    assert 'choose' in digest()
    assert digest() == ''
    plan.mark(root, 'I-1', 'open')
    assert digest() == ''
    plan.mark(root, 'I-1', 'parked', 'owner: choose')
    assert 'choose' in digest()


def test_last_repo_closes(root, fake, digest, monkeypatch):
    ws.write_config(root, {**ws.DEFAULTS, 'repos': []})
    standard(root)
    for n in range(14):
        merged(fake, n+1)
    assert digest().count('Merged:') == 12
    assert plan.find(root, 'I-1')['status'] == 'done'
    later = ws.now() + datetime.timedelta(hours=3)
    monkeypatch.setattr(ws, 'now', lambda: later)
    assert digest().count('Merged:') == 2
    assert digest() == ''


def test_cached_open_reconciles(root, fake, digest, monkeypatch):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    write_plan(root, [{'id': 'I-1', 'title': 'change', 'repo': 'acme/app', 'added': ws.today()}])
    ws.record(root, 'seat.started', {'item': 'I-1', 'role': 'builder'})
    fake.prs['42'] = make_pr()
    digest()
    stamp += datetime.timedelta(seconds=2)
    merged(fake, 42)
    stamp += datetime.timedelta(seconds=3)
    assert 'Merged:' in digest()
    stamp += datetime.timedelta(hours=6)
    assert digest() == ''
    assert plan.find(root, 'I-1')['status'] == 'done'


@pytest.mark.parametrize('preview', [True, False])
def test_per_item_date(root, fake, digest, preview):
    old = (ws.now() - datetime.timedelta(days=3)).date().isoformat()
    write_plan(root, [{'id': i, 'title': i, 'repo': 'acme/app', 'added': date} for i, date in [('I-1', ws.today()), ('A', old)]])
    merged(fake, 1)
    fake.prs['1']['mergedAt'] = (ws.now() - datetime.timedelta(hours=26)).isoformat()
    if preview:
        digest('--since', old)
    else:
        board.compute(root)
    assert plan.find(root, 'I-1').get('status', 'open') == 'open'


def test_unapproved_run(root, fake, digest, monkeypatch):
    write_plan(root, [{'id': 'A', 'title': 'task', 'kind': 'run', 'repo': 'acme/app', 'approved': False}])
    record_run(root, 'A', 'previous')
    later = ws.now() + datetime.timedelta(days=2)
    monkeypatch.setattr(ws, 'now', lambda: later)
    assert digest() == ''


@pytest.fixture
def clean_pr(root, fake, monkeypatch):
    standard(root)
    fake.prs['42'] = dict(make_pr(reviews=[('peer', 'APPROVED')]), mergeableState='clean')
    for gate in ('arch', 'quality', 'security'):
        attest(root, gate)
    later = ws.now() + datetime.timedelta(hours=5)
    monkeypatch.setattr(ws, 'now', lambda: later)


def test_stall_capacity(root, fake, clean_pr, digest):
    for n in range(12):
        merged(fake, n+1, 'other')
    first = digest()
    assert first.endswith('1 left out\n') and 'stalled: approved' in first
    assert digest().count('Merged:') == 1
    assert digest() == ''


def test_stall_recovery(root, fake, clean_pr, digest, monkeypatch):
    assert 'stalled: approved' in digest()
    with monkeypatch.context() as patch:
        patch.setattr(gh, 'merged_prs', lambda *a, **k: (_ for _ in ()).throw(gh.GhError('offline')))
        assert 'merges unknown' in digest()
        assert digest() == ''
    assert digest() == ''


def test_stall_all(root, fake, clean_pr, digest, capsys):
    fake.prs['42']['createdAt'] = (ws.now() - datetime.timedelta(days=5)).isoformat()
    main(['status', '--all'])
    out = capsys.readouterr().out
    assert 'open 5 days' in out and 'stalled: approved' in out
    assert 'stalled: approved' in digest()


def test_stall_auto(root, fake, clean_pr, digest):
    ws.set_config(root, 'allow', 'auto-merge')
    assert 'stalled: approved' in digest()


def test_one_pr_alert(root, fake, clean_pr, digest):
    write_plan(root, [{'id': i, 'title': i, 'repo': 'acme/app'} for i in ('I-1', 'I-2')])
    fake.prs['42']['body'] += '\n' + footer('I-2')
    assert digest().count('/pull/42') == 1


def test_quiet_mark(root, fake, digest):
    assert digest() == digest() == ''
    assert len(ws.rows(root, 'digest')) == 1


@pytest.mark.parametrize('encoding', [None, 'ascii'])
def test_stream(root, fake, monkeypatch, encoding):
    import io
    merged(fake, 1)
    fake.prs['1']['title'] = 'café [view](https://fake.invalid/x)'
    from types import SimpleNamespace
    capture = io.StringIO()
    stream = io.TextIOWrapper(io.BytesIO(), encoding=encoding) if encoding else SimpleNamespace(write=capture.write, flush=capture.flush)
    monkeypatch.setattr('sys.stdout', stream)
    board.digest(root)
    out = stream.buffer.getvalue().decode(encoding) if encoding else capture.getvalue()
    assert 'fake.invalid' not in out and '/pull/1' in out
    assert ('caf\\xe9' if encoding else 'café') in out


def test_offset_event_and_role(root, fake, digest, monkeypatch):
    stamp = datetime.datetime.fromisoformat('2026-12-25T04:36:00+05:00')
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    write_plan(root, [{'id': 'S', 'title': 'task', 'repo': 'acme/app', 'host': 'session', 'session': 'worker'}])
    ws.record(root, 'seat.stopped', {'item': 'S', 'role': 'reviewer'})
    stamp += datetime.timedelta(hours=6)
    assert 'reviewer stopped 24 Dec 23:36 UTC' in digest()


def test_maximum_link(root, fake, digest):
    url = 'https://example.org/' + 'a' * 270
    record_run(root, 'R', 'logs ' + url)
    assert url in digest()
    assert digest() == ''


def test_closed_repo_window(root, fake, digest):
    ws.write_config(root, {**ws.DEFAULTS, 'repos': []})
    write_plan(root, [{'id': 'X', 'title': 'X', 'repo': 'acme/app', 'status': 'done', 'changed': ws.now().isoformat()},
                      {'id': 'Y', 'title': 'Y', 'repo': 'acme/old', 'status': 'parked', 'changed': '2001-01-01'}])
    merged(fake, 1)
    assert digest() == 'Merged: feat: change 1 https://github.com/acme/app/pull/1\n'


def test_refresh_quiet_mark(root, fake, digest, monkeypatch):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    assert digest() == ''
    stamp += datetime.timedelta(hours=2)
    assert digest() == ''
    assert len(ws.rows(root, 'digest')) == 2


def test_queued_former_builder(root, fake, digest, monkeypatch):
    stamp = ws.now()
    (root / ws.DIR / 'standards.md').write_text('WIP limit: 0\n', encoding='utf-8')
    standard(root)
    ws.record(root, 'seat.started', {'item': 'I-1', 'role': 'builder'})
    monkeypatch.setattr(ws, 'now', lambda: stamp + datetime.timedelta(hours=7))
    assert digest() == ''


def test_board_outage_without_merge_failure(root, fake, clean_pr, digest, monkeypatch):
    assert 'stalled' in digest()
    ws.cache_put(root, evidence.pr_key('acme/app'), None)
    with monkeypatch.context() as patch:
        patch.setattr(gh, 'open_prs', lambda repo: (_ for _ in ()).throw(gh.GhError('offline')))
        assert digest() == 'merges unknown\n'
    assert digest() == ''


def test_mark_survives_long_outage(root, fake, digest, monkeypatch):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    assert digest() == ''
    merged(fake, 5)
    stamp += datetime.timedelta(hours=4)
    with monkeypatch.context() as patch:
        patch.setattr(gh, 'merged_prs', lambda *args: (_ for _ in ()).throw(gh.GhError('offline')))
        assert digest() == 'merges unknown\n'
    assert '/pull/5' in digest()


def test_session_event(root, fake, digest, monkeypatch):
    stamp = ws.now()
    write_plan(root, [{'id': 'X', 'title': 'Export', 'repo': 'acme/app', 'host': 'session'}])
    main(['plan', 'session', 'X', 'worker'])
    monkeypatch.setattr(ws, 'now', lambda: stamp + datetime.timedelta(hours=7))
    assert 'item open' in digest()


def test_unreadable_board_cannot_infer_missing_pr(root, fake, digest, monkeypatch):
    stamp = ws.now()
    standard(root)
    ws.record(root, 'seat.started', {'item': 'I-1', 'role': 'builder'})
    monkeypatch.setattr(ws, 'now', lambda: stamp + datetime.timedelta(hours=7))
    monkeypatch.setattr(gh, 'open_prs', lambda repo: (_ for _ in ()).throw(gh.GhError('offline')))
    assert digest() == 'merges unknown\n'


def test_old_pending_merge_keeps_read_window(root, fake, digest, monkeypatch):
    stamp = ws.now().replace(microsecond=0)
    calls = []
    read = gh.merged_prs

    def track(repo, since):
        calls.append(board.when(since))
        return read(repo, since)

    monkeypatch.setattr(gh, 'merged_prs', track)
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    for n in range(12):
        merged(fake, n+1)
    merged(fake, 13)
    fake.prs['13']['mergedAt'] = (stamp - datetime.timedelta(hours=6)).isoformat()
    for n in range(1, 13):
        fake.prs[str(n)]['mergedAt'] = (stamp - datetime.timedelta(hours=7)).isoformat()
    assert digest().endswith('1 left out\n')
    assert '/pull/13' in digest()
    assert digest() == ''
    assert calls == [stamp - datetime.timedelta(hours=h) for h in (24, 6, 1)]


def test_open_repo_read_outlives_plan_edit(root, fake, digest):
    ws.write_config(root, {**ws.DEFAULTS, 'repos': []})
    write_plan(root, [{'id': 'X', 'title': 'X', 'repo': 'acme/app', 'changed': '2001-01-01'}])
    merged(fake, 7)
    assert '/pull/7' in digest()


def test_link_only_and_too_long(root, fake, digest):
    url = 'https://example.org/' + 'a' * 280
    record_run(root, 'R', url)
    assert 'see R (R)' in digest()
    record_run(root, 'R', url + 'b')
    token = ws.rows(root, 'item.open')[-1]['hash']
    assert 'see R' in digest()
    assert token in ws.rows(root, 'digest')[-1]['data']['sent']
    assert digest() == ''


def test_long_result_and_older_link(root, fake, digest):
    write_plan(root, [{'id': 'X', 'title': 'Long description ' * 21, 'repo': 'acme/app'}])
    main(['plan', 'run', 'X', '--reason', 'ok https://good.org/result'])
    reason = 'FAILED ' + 'x' * 310
    main(['plan', 'run', 'X', '--reason', reason + ' https://example.org/' + 'a' * 281])
    out = digest()
    assert reason[:137] in out and 'see X' in out
    assert 'https://good.org/result' in out and max(map(len, out.splitlines())) <= 300
    assert len(out.splitlines()[1].split(': FAILED')[0]) <= 60 and digest() == ''


@pytest.mark.parametrize('link', ['', ' https://example.org/run'])
def test_failed_not_hidden(root, fake, digest, link):
    write_plan(root, [{'id': 'X', 'title': 'Long description ' * 21}])
    record_run(root, 'X', 'FAILED' + link)
    assert 'FAILED' + link + ' (X)' in digest()
    assert digest() == ''


def test_burst(root, fake, clean_pr, digest, monkeypatch):
    import re
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    merged(fake, 100, 'other')
    stamp += datetime.timedelta(seconds=1)
    record_run(root, 'X', 'ok https://good.org/result')
    messages = []
    for poll in range(5):
        for n in range(101 + 12*poll, 113 + 12*poll):
            stamp += datetime.timedelta(seconds=1)
            merged(fake, n, 'other')
        fake.prs = dict(reversed(list(fake.prs.items())))
        messages.append(digest())
    assert messages[0].splitlines()[:3:2] == ['Merged: feat: change 100 https://github.com/acme/app/pull/100',
                                           'Run: ok https://good.org/result (X)']
    assert 'stalled: approved' in messages[0]
    messages.append(digest())
    text = ''.join(messages)
    assert text.count('stalled: approved') == text.count('good.org/result') == 1
    assert list(map(int, re.findall(r'Merged: .*?/pull/(\d+)', text))) == list(range(100, 161))
    assert digest() == ''


def test_stall_between_polls(root, fake, clean_pr, digest, monkeypatch):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    assert 'stalled: approved' in digest()
    for _ in range(2):
        ws.record(root, 'pr.raised', {'pr': 'acme/app#42'})
        stamp += datetime.timedelta(hours=6)
        assert 'stalled: approved' in digest()
        assert digest() == ''


def test_unplanned_pr_in_scope(root, fake, digest):
    merged(fake, 7, 'other')
    with ws.calling(('claude', 'east')):
        ws.record(root, 'plan.session', {})
        ws.record(root, 'pr.raised', {'pr': 'acme/app#7'})
        assert '/pull/7' in digest()
    with ws.calling(('claude', 'west')):
        assert digest() == ''


def test_pr_approval_independent_of_plan(root, fake, clean_pr, digest):
    write_plan(root, [{'id': 'I-1', 'title': 'Change', 'repo': 'acme/app', 'tier': 'standard', 'approved': False}])
    assert 'stalled: approved' in digest()


def test_stall_kind_without_clock_change(root, fake, clean_pr, digest, monkeypatch):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    for kind in ('raised', 'updated'):
        with monkeypatch.context() as patch:
            patch.setattr(ws, 'now', lambda: stamp - datetime.timedelta(hours=4))
            ws.record(root, 'pr.' + kind, {'pr': 'acme/app#42'})
        assert 'stalled: approved' in digest()
        assert digest() == ''


def test_long_link_alongside_short_one(root, fake, digest):
    url = 'https://example.org/result'
    record_run(root, 'R', f'FAILED {url} https://example.org/' + 'a' * 310)
    assert digest() == f'Run: FAILED {url} see R (R)\n'
    assert digest() == ''


def test_joint_link_limit(root, fake, digest):
    links = ['https://example.org/' + c * 150 for c in 'ab']
    record_run(root, 'R', 'failed ' + ' '.join(links))
    assert digest() == f'Run: failed {links[0]} see R (R)\n'
    assert digest() == ''


def test_oldest_result_sets_queue_position(root, fake, digest, monkeypatch):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    record_run(root, 'X', 'started checks')
    stamp += datetime.timedelta(seconds=1)
    merged(fake, 1)
    stamp += datetime.timedelta(seconds=1)
    record_run(root, 'X', 'completed checks')
    assert digest() == 'Run: started checks (X)\nMerged: feat: change 1 https://github.com/acme/app/pull/1\nRun: completed checks (X)\n'
    assert digest() == ''


def record_run(root, item, reason):
    import contextlib
    import io
    rows = plan.items(root)
    if not any(r['id'] == item for r in rows):
        write_plan(root, rows + [{'id': item, 'title': 'Run', 'repo': 'acme/app', 'approved': False}])
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(['plan', 'run', item, '--reason', reason]) == 0


@pytest.mark.parametrize('seed', [11, 23])
def test_delivery_property(root, fake, clean_pr, digest, monkeypatch, seed, tmp_path_factory):
    import copy
    import shutil

    replica = shutil.copytree(root, tmp_path_factory.mktemp('replica') / 'workspace')
    prs = copy.deepcopy(fake.prs)
    with monkeypatch.context() as patch:
        first = delivery_trace(root, fake, digest, patch, seed, False)
    fake.prs = prs
    monkeypatch.chdir(replica)
    assert delivery_trace(replica, fake, digest, monkeypatch, seed, True) == first


def delivery_trace(root, fake, digest, monkeypatch, seed, shuffle):
    messages = []
    import random
    rng = random.Random(seed)
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    ids = [f'R-{n}' for n in range(12)]
    rows = [{'id': i, 'title': 'Result' * (55 if n % 2 else 1), 'repo': 'acme/app', 'approved': False}
            for n, i in enumerate(ids)]
    rows += [{'id': i, 'title': i, 'repo': 'acme/app'} for i in ('I-1', 'I-2')]
    fake.prs['42']['body'] += '\n' + footer('I-2')
    if shuffle:
        random.Random(seed).shuffle(rows)
    write_plan(root, rows)
    queue, waits, stalls = [], [], ['stalled: approved']
    for poll in range(20):
        if poll < 5:
            rng.shuffle(ids)
            for n, item in enumerate(ids):
                stamp += datetime.timedelta(seconds=1)
                length = 230 if seed == 11 else (20, 69, 230, 301)[n % 4]
                url = 'https://example.org/'.ljust(length, 'x')
                reason = f'FAILED-{poll}-{n} ' + 'a' * 170
                record_run(root, item, rng.choice([reason + ' ' + url, url + '\n' + reason]))
                queue.append((poll + len(queue)//4, reason[:40], url if length <= 230 else 'see ' + item))
            for n in range(2):
                stamp += datetime.timedelta(seconds=1)
                number = 100 + 2*poll + n
                merged(fake, number, 'other')
                queue.append((poll + len(queue)//4, f'change {number} ', f'https://github.com/acme/app/pull/{number}'))
            for n in range(4):
                stamp += datetime.timedelta(seconds=1)
                key = f'q{poll}-{n}'
                ws.record(root, 'ask.posted', {'id': key, 'question': key, 'url': 'https://example.org/q'})
                waits.append(key)
        if shuffle:
            assert digest('--since', (stamp - datetime.timedelta(days=1)).isoformat())
        messages.append(digest())
        lines = messages[-1].splitlines()
        expected = []
        while len(expected) < 12 and (queue or waits or stalls):
            for pending in (queue, waits, stalls):
                if pending and len(expected) < 12:
                    expected.append(pending.pop(0))
        for turn, entry in enumerate(expected):
            if isinstance(entry, str):
                assert entry in lines[turn]
            else:
                deadline, label, link = entry
                assert poll <= deadline and label in lines[turn]
                assert link in lines[turn] if link.startswith('see ') else link in lines[turn].split(' ')
                assert len(lines[turn]) <= 300
        assert lines[len(expected):] == ([f'{len(queue)} left out'] if queue else [])
        if not queue:
            break
    assert not queue and digest() == ''
    for key in ('I-2', 'I-1'):
        stamp += datetime.timedelta(seconds=1)
        plan.mark(root, key, 'parked', 'owner: choose ' + key)
    with monkeypatch.context() as patch:
        patch.setattr(gh, 'merged_prs', lambda *args, **kwargs: (_ for _ in ()).throw(gh.GhError('offline')))
        assert digest().splitlines() == ['merges unknown', 'I-2: waiting on owner: choose I-2 I-2', 'I-1: waiting on owner: choose I-1 I-1']
        assert digest() == ''
    ws.record(root, 'prompt', {'id': 'q0-0', 'answers': {'q0-0': 'yes'}})
    for key in ('I-1', 'I-2'):
        plan.mark(root, key, 'open')
        ws.record(root, 'seat.started', {'item': key, 'role': 'builder'})
    assert digest() == ''
    stamp += datetime.timedelta(hours=6)
    messages.append(digest())
    assert messages[-1].count('builder started') == 1
    assert digest() == ''
    return messages


@pytest.mark.parametrize('case', ['link', 'shared', 'backlog'])
def test_delivery_edges(root, fake, clean_pr, digest, monkeypatch, case):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    write_plan(root, [{'id': i, 'title': 'Long title ' * 30, 'repo': 'acme/app'} for i in ('I-1', 'I-2', 'X')])
    fake.prs['42']['body'] += '\n' + footer('I-2')
    assert 'stalled: approved' in digest()
    if case == 'shared':
        ws.record(root, 'seat.started', {'item': 'I-1', 'role': 'builder'})
        stamp += datetime.timedelta(hours=6)
        assert 'builder started' in digest()
        write_plan(root, plan.items(root)[::-1])
        assert digest() == ''
    elif case == 'link':
        url = 'https://example.org/'.ljust(230, 'x')
        record_run(root, 'X', 'FAILED ' + url)
        assert 'FAILED ' + url in digest()
    else:
        for poll in range(3):
            record_run(root, 'X', f'audit-{poll}')
            for n in range(12):
                stamp += datetime.timedelta(seconds=1)
                merged(fake, 100 + 12*poll+n, 'other')
            out = digest()
            assert f'audit-{poll}' in out


def test_recurring_property(root, fake, digest, monkeypatch):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    ids = [f'R-{n}' for n in range(12)]
    write_plan(root, [{'id': i, 'title': 'Result', 'repo': 'acme/app'} for i in ids])
    for n in range(4):
        for item in ids:
            stamp += datetime.timedelta(seconds=1)
            record_run(root, item, f'build {n} https://example.org/{n}' + 'x'*170)
        if not n:
            stamp += datetime.timedelta(seconds=1)
            merged(fake, 1, 'other')
            merged(fake, 2, 'other')
            record_run(root, 'audit', 'FAILED')
        stamp += datetime.timedelta(seconds=1)
        if n == 0:
            continue
        out = digest()
        if n == 2:
            assert '/pull/1' in out and '/pull/2' in out and 'FAILED' in out


def test_display_id_only(root, fake, digest):
    prefix = 'R-' + 'a' * 55
    for extra in ('abc', 'a'*244, 'b'*244):
        record_run(root, prefix + extra, 'FAILED')
    assert digest() == ''.join(f'Run: FAILED ({prefix}{suffix})\n' for suffix in ('abc', '...', '...'))
    assert len(set(ws.rows(root, 'digest')[-1]['data']['sent'])) == 3
    assert digest() == ''


def test_line_limits(root, fake, digest):
    url = 'https://example.org/'.ljust(255, 'x')
    record_run(root, 'R', 'x'*150 + ' ' + url)
    assert digest() == 'x'*40 + ' ' + url + ' (R)\n'
    record_run(root, 'R', 'x'*150 + ' ' + url + 'y')
    assert digest() == 'Run: ' + 'x'*137 + '... see R (R)\n'
    record_run(root, 'R', 'https://example.org/' + 'a'*350 + ' https://example.org/ok')
    assert 'https://example.org/ok' in digest()
    assert digest() == ''


def test_shared_stall_tie(root, fake, clean_pr, digest, monkeypatch):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    write_plan(root, [{'id': i, 'title': i, 'repo': 'acme/app'} for i in ('I-1', 'I-2')])
    fake.prs['42']['body'] += '\n' + footer('I-2')
    ws.record(root, 'seat.stopped', {'item': 'I-1', 'role': 'builder'})
    ws.record(root, 'seat.started', {'item': 'I-2', 'role': 'builder'})
    stamp += datetime.timedelta(hours=6)
    assert 'builder stopped' in digest()
    assert digest() == ''


def test_stall_time_precedes_kind_and_plan_order(root, fake, clean_pr, digest, monkeypatch):
    stamp = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: stamp)
    rows = [{'id': i, 'title': i, 'repo': 'acme/app'} for i in ('I-2', 'I-1')]
    write_plan(root, rows)
    fake.prs['42']['body'] += '\n' + footer('I-2')
    for row in rows:
        ws.record(root, 'seat.stopped', {'item': row['id'], 'role': 'builder'})
    stamp += datetime.timedelta(hours=6)
    assert digest().startswith('I-2: stalled')
    write_plan(root, rows[::-1])
    assert digest('--since', ws.today()).startswith('I-2: stalled')
    ws.record(root, 'seat.started', {'item': 'I-1', 'role': 'builder'})
    stamp += datetime.timedelta(hours=6)
    assert digest().startswith('I-1: stalled')
    assert digest() == ''


def test_imported_wait_order(root, fake, digest):
    write_plan(root, [{'id': i, 'title': i, 'status': 'parked', 'reason': 'owner: choose',
                       'changed': f'2026-12-0{n}T12:00Z'} for n, i in [(2, 'A'), (1, 'B')]])
    assert digest().splitlines() == ['B: waiting on owner: choose B', 'A: waiting on owner: choose A']


@pytest.mark.parametrize('separator', ['\n', '\t', '\r\n'])
def test_multiline_run_links(root, fake, digest, separator):
    url = 'https://example.org/audit'
    pair = [url.ljust(144, 'a'), url.ljust(145, 'b')]
    long = url.ljust(230, 'x')
    failure = 'FAILED:integration-test-timeout-on-worker-17 retry requested via CI'
    for parts in (['report ' + url, 'FAILED 3 checks'], pair, [long, failure], [url.ljust(291, 'z'), 'FAILED']):
        record_run(root, 'R', separator.join(parts))
    short, both, timeout, oversized = digest().splitlines()
    assert url in short.split(' ') and 'FAILED 3 checks' in short
    assert all(link in both.split(' ') for link in pair)
    assert long in timeout.split(' ') and failure.split(' ')[0] in timeout.split(' ')
    assert 'FAILED see R' in oversized
    assert digest() == ''
