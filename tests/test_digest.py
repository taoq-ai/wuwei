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
    stamp = ws.record(root, 'item.added', {'id': 'I-1'})['ts']
    assert digest() == ''
    later = ws.now() + datetime.timedelta(hours=5)
    monkeypatch.setattr(ws, 'now', lambda: later)
    out = digest()
    assert 'stale' in out and 'item.added' in out and stamp[:16] in out
    assert digest() == ''
    plan.mark(root, 'I-1', 'parked', 'owner: choose\n\033hidden')
    out = digest()
    assert 'choose' in out and 'hidden' not in out and '\033' not in out and len(out.splitlines()) == 1
    assert digest() == ''
    for _ in range(14):
        ws.record(root, 'item.run', {'id': 'I-1', 'reason': 'hidden\n' + 'x' * 600})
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
