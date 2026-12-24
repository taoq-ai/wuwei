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
        ws.record(root, 'item.run', {'id': 'R', 'reason': 'during'})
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
            ws.record(root, 'item.run', {'id': i, 'reason': 'result' + i})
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
        ws.record(root, 'item.run', {'id': f'R-{n}', 'reason': 'hidden\n' + 'x' * 600})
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
        ws.record(root, 'item.run', {'id': 'R', 'reason': 'old'})
    assert digest() == ''
    assert 'old' in digest('--since', (now - datetime.timedelta(days=3)).isoformat())
    with monkeypatch.context() as patch:
        patch.setattr(ws, 'now', lambda: now - datetime.timedelta(hours=3))
        patch.setattr(ws, 'clone', lambda root: 'other')
        ws.record(root, 'item.run', {'id': 'R', 'reason': 'late'})
    assert 'late' in digest()
    assert digest() == ''


def test_two_readers(root, fake, capsys, monkeypatch):
    import concurrent.futures
    import threading

    both = threading.Barrier(2)

    def hold_first(*args):
        try:
            both.wait(timeout=0.5)
        except threading.BrokenBarrierError:
            pass  # the second reader waits on the digest lock
        return []

    monkeypatch.setattr(gh, 'merged_prs', hold_first)
    ws.record(root, 'item.run', {'id': 'R', 'reason': 'once'})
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
    first = 'Merged: feat: change 1 https://github.com/acme/app/pull/1\nMerged: feat: change 2 https://github.com/acme/app/pull/2\n'
    assert digest() == (first + 'Merged: feat: change 3 https://github.com/acme/app/pull/3\n'
                        'Export 1: verified (W-1)\nExport 2: verified (W-2)\nShip today? https://example.org/q\n'
                        'Export 0: stale: no PR from builder session worker-0 (added 24 Dec 12:12) W-0\n')
    assert digest() == ''
    with ws.calling(('claude', 'east')):
        assert digest() == first + 'Export 1: verified (W-1)\n'
        assert digest() == ''


def test_overflow_retries_only_results(root, fake, digest, monkeypatch):
    for n in range(1, 15):
        merged(fake, n)
    for n in range(11):
        for state in ('pending', 'finished'):
            ws.record(root, 'item.run', {'id': f'R-{n}', 'reason': f'{state} {n}'})
    ws.record(root, 'ask.posted', {'id': 'q', 'question': 'Ship?', 'url': 'https://example.org/q'})
    later = ws.now() + datetime.timedelta(hours=1)
    monkeypatch.setattr(ws, 'now', lambda: later)
    first = digest()
    assert first.count('Merged:') == 11 and first.endswith('Ship? https://example.org/q\n14 left out\n')
    second = digest()
    assert second.startswith('Merged: feat: change 12 ') and second.count('Merged:') == 3
    assert second.count('finished') == 9 and second.endswith('2 left out\n')
    assert digest() == 'Run: finished 9 (R-9)\nRun: finished 10 (R-10)\n'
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
    assert digest() == 'owed: stalled: run still owed (code merged 24 Dec 12:12) owed\n'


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
    assert digest() == 'Merged: ' + 'clear ' * 18 + 'clear... https://github.com/acme/app/pull/1\n'
    merged(fake, 2)
    fake.prs['2']['title'] = 'x' * 160
    assert digest() == 'Merged: ' + 'x' * 120 + '... https://github.com/acme/app/pull/2\n'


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
    assert 'stale: run unfinished (run recorded' in digest()


def test_four_owner_slots_and_result_retry(root, fake, digest):
    write_plan(root, [{'id': f'Q-{n}', 'title': 'Choose', 'status': 'parked', 'reason': 'owner: confirm'} for n in range(5)])
    for n in range(13):
        ws.record(root, 'item.run', {'id': f'R-{n}', 'reason': 'done'})
    first = digest()
    assert first.count('Run:') == 8 and first.count('waiting on owner') == 4 and first.endswith('6 left out\n')
    assert digest() == ''.join(f'Run: done (R-{n})\n' for n in range(8, 13))
    assert digest() == ''


def test_job_start_is_work_without_result(root, fake, digest, monkeypatch):
    write_plan(root, [{'id': 'X', 'title': 'Export', 'repo': 'acme/app', 'promise': 'Export', 'acceptance': ['Counts agree']}])
    (root / 'job.json').write_text('{"status":"completed"}', encoding='utf-8')
    assert main(['plan', 'run', 'X', '--job', 'job.json', '--reason', 'starting']) == 0
    assert ws.rows(root, 'item.open')[-1]['data']['job'] is True
    assert digest() == ''
    later = ws.now() + datetime.timedelta(hours=6)
    monkeypatch.setattr(ws, 'now', lambda: later)
    assert 'stale: run unfinished (job registered' in digest()
    ws.record(root, 'item.open', {'id': 'X', 'work': True, 'reason': 'old format'})
    assert digest() == 'Export: old format (X)\n'


def test_newest_includes_done_and_keeps_merge_evidence(root, fake, digest):
    standard(root)
    merged(fake, 1)
    main(['plan', 'run', 'I-1', '--reason', 'partial'])
    main(['plan', 'done', 'I-1', '--reason', 'all counts agree'])
    assert digest() == 'Merged: feat: change 1 https://github.com/acme/app/pull/1\nchange: all counts agree (I-1)\n'
    assert digest() == ''


def test_stale_work_does_not_consume_owner_slots(root, fake, digest, monkeypatch):
    stamp = ws.now()
    write_plan(root, [{'id': 'S', 'title': 'task', 'repo': 'acme/app', 'host': 'session', 'session': 'worker', 'added': stamp.isoformat()}])
    monkeypatch.setattr(ws, 'now', lambda: stamp + datetime.timedelta(hours=6))
    for n in range(12):
        merged(fake, n+1)
    assert digest().count('Merged:') == 12
    assert digest() == ''
