"""Planner publication after a proved join."""

import hashlib
import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import HEAD, OLD, verdict_text
from wuwei import evidence, verdict, ws

requires_descriptors = pytest.mark.skipif(os.mkdir not in os.supports_dir_fd, reason='boxed seats require directory descriptors')


def admitted(gate='quality', suffix='', **changes):
    return {'agent': 'job', 'role': 'sentinel-' + gate, 'item': 'I-1', 'repo': 'acme/app', 'pr': 42,
            'head': HEAD, 'acceptance': ['first', 'second'],
            'path': f'.wuwei/verdicts/I-1/{gate}-{HEAD[:7]}{suffix}.md', **changes}


def candidate(**fields):
    return verdict_text(**fields) + '## Probes\n> first\n> second\nchecked *** café\r\n'


def publish(root, record, text):
    from wuwei import seat
    return seat.publish(root, record, text)


@pytest.mark.parametrize('gate', verdict.GATES)
@requires_descriptors
def test_planner_writes_verdict(root, gate):
    record, text = admitted(gate), candidate(gate=gate)
    assert publish(root, record, text) is None
    row, = ws.rows(root, 'attest')
    body = (root / record['path']).read_bytes()
    assert body == text.encode()
    assert row['data'].items() >= {'source': 'opencode', 'role': record['role'], 'gate': gate, 'agent': 'job', 'item': 'I-1',
                                  'pr': 'acme/app#42', 'head': HEAD, 'path': record['path'], 'verdict': 'PASS',
                                  'confidence': 'high', 'sha256': hashlib.sha256(body).hexdigest()}.items()
    assert not evidence.gate_gaps(root, 'acme/app', 'I-1', [gate], HEAD, ref='acme/app#42', audit={})


def refused(root, record, text):
    why = publish(root, record, text)
    assert why and len(why.splitlines()) == 1 and 'private' not in why
    assert not ws.rows(root, 'attest')
    return why


@pytest.mark.parametrize('record,text,reason', [
    (admitted(role='builder'), candidate(), 'primary gate'),
    (admitted(agent=''), candidate(), 'primary gate'),
    (admitted(head=HEAD[:7] + OLD[7:]), candidate(), 'differs from admission'),
    (admitted(item='bad id', path=admitted()['path'].replace('I-1', 'bad id')), candidate(item='bad id'), 'invalid item'),
    (admitted(role='quality'), candidate(), 'primary gate'),
    (admitted(role='sentinel-arch'), candidate(), 'must say Gate: arch'),
    (admitted(), candidate(gate='goal'), 'must say Gate: quality'),
    (admitted(), candidate(item='I-2'), 'item differs'),
    (admitted(), candidate(pr='other/app#42'), 'differs from admission'),
    (admitted(), candidate(pr='acme/app#43'), 'differs from admission'),
    (admitted(), candidate(pr='acme/app'), 'differs from admission'),
    (admitted(), candidate(head=OLD), 'differs from admission'),
    (admitted(), candidate().replace('> first', 'first'), 'missing acceptance quote'),
    (admitted(), candidate().replace('> second', '> Second'), 'missing acceptance quote'),
    *((admitted('security'), candidate(gate='security', trust=f'unchanged{c}x'), 'control character') for c in '\0\b\f\x1b\x7f\x9b\r'),
    (admitted(), candidate().replace('## Probes', '## Notes'), 'missing acceptance quote'),
    (admitted(acceptance=[]), candidate(), 'missing acceptance'),
    (admitted('arch'), candidate(gate='arch', breaking=None), 'shape: - Breaking:'),
    (admitted('security'), candidate(gate='security', trust=None), 'shape'),
    (admitted(), candidate(findings='private'), 'unmasked'),
    (admitted(), candidate() + 'Gate: quality\n', 'duplicate Gate:'),
    (admitted(), candidate() + 'Verdict file: elsewhere\n', 'file directive'),
    (admitted(path='other.md'), candidate(), 'unexpected verdict path'),
    (admitted(suffix='-999'), candidate(), 'unexpected verdict path'),
    pytest.param(admitted(suffix='-2'), candidate(), 'path differs', marks=requires_descriptors),
    (admitted(item='..', path=admitted()['path'].replace('I-1', '..')), candidate(item='..'), 'invalid item'),
    (admitted(item='.', path=admitted()['path'].replace('I-1', '.')), candidate(item='.'), 'invalid item'),
    (admitted(), candidate() + 'private', 'unmasked'),
])
def test_unbound_verdict_leaves_no_file(root, record, text, reason):
    (root / ws.DIR / 'canary').write_text('private')
    assert reason in refused(root, record, text)
    assert not list(root.rglob('*.md'))


@pytest.mark.parametrize('part', range(4))
@requires_descriptors
def test_no_link_in_verdict_path(root, part):
    path = root.joinpath(*admitted()['path'].split('/')[:part + 1])
    path.parent.mkdir(parents=True, exist_ok=True)
    target = root / 'target'
    if path.exists():
        path.rename(target)
    elif part < 3:
        target.mkdir()
    path.symlink_to(target, target_is_directory=part < 3)
    refused(root, admitted(), candidate())
    assert path.is_symlink() and not list(target.rglob('*.md'))
    if part == 3:
        assert not target.exists()


@requires_descriptors
def test_occupied_path_and_bound_suffix(root):
    path = root / admitted()['path']
    path.parent.mkdir(parents=True)
    path.write_bytes(b'held')
    refused(root, admitted(), candidate())
    assert path.read_bytes() == b'held'
    assert publish(root, admitted(suffix='-2', pr=None), candidate(pr='acme/app', verdict='ESCALATE')) is None
    assert ws.rows(root, 'attest')[0]['data']['verdict'] == 'ESCALATE'


@requires_descriptors
def test_one_publisher_wins(root):
    ws.clone(root)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda i: publish(root, admitted(agent=str(i)), candidate() + str(i)), range(2)))
    row, = ws.rows(root, 'attest')
    winner = row['data']['agent']
    assert results[int(winner)] is None and results[1 - int(winner)]
    assert (root / admitted()['path']).read_bytes() == (candidate() + winner).encode()


@pytest.mark.parametrize('failure', ['error', 'short', 'changed', 'longer'])
@requires_descriptors
def test_publication_requires_exact_readback(root, monkeypatch, failure):
    write = os.write

    def broken(fd, data):
        if failure == 'error':
            raise OSError('private\nfailure')
        if failure == 'longer':
            return write(fd, data + b'x') - 1
        return write(fd, data[:-1] if failure == 'short' else data.upper())

    monkeypatch.setattr(os, 'write', broken)
    refused(root, admitted(), candidate())


@requires_descriptors
def test_crash_before_ledger_append_never_adopts_orphan(root, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(ws, 'record', lambda *args: pytest.exit('crash'))
        with pytest.raises(pytest.exit.Exception):
            publish(root, admitted(), candidate())
    assert (root / admitted()['path']).read_bytes() == candidate().encode()
    refused(root, admitted(), candidate())


@requires_descriptors
def test_replacement_during_write_even_with_same_bytes(root, monkeypatch):
    path = root / admitted()['path']
    write = os.write

    def replace(fd, data):
        result = write(fd, data)
        path.unlink()
        path.write_bytes(data)
        return result

    monkeypatch.setattr(os, 'write', replace)
    refused(root, admitted(), candidate())


@requires_descriptors
def test_no_adoption_of_a_missing_attested_path(root):
    assert publish(root, admitted(), candidate()) is None
    path = root / admitted()['path']
    path.unlink()
    assert publish(root, admitted(agent='other'), candidate())
    assert not path.exists() and len(ws.rows(root, 'attest')) == 1


def test_no_fallback_to_replacing_by_name(root, monkeypatch):
    monkeypatch.setattr(os, 'supports_dir_fd', set())
    refused(root, admitted(), candidate())


@pytest.mark.parametrize('line', ['  Verdict file: x', 'Gate: goal', 'PR: acme/app#42', 'Head: ' + HEAD])
def test_ambiguous_headers(root, line):
    refused(root, admitted(), candidate() + line)


@requires_descriptors
def test_linked_workspace_root(root):
    alias = root / 'alias'
    alias.symlink_to(root, target_is_directory=True)
    refused(alias, admitted(), candidate())


@requires_descriptors
def test_short_count_even_when_all_bytes_visible(root, monkeypatch):
    write = os.write
    monkeypatch.setattr(os, 'write', lambda fd, data: write(fd, data) - 1)
    refused(root, admitted(), candidate())


@requires_descriptors
def test_exhausted_suffixes(root):
    path = root / admitted()['path']
    path.parent.mkdir(parents=True)
    path.touch()
    for i in range(2, 998):
        (root / admitted(suffix=f'-{i}')['path']).touch()
    assert publish(root, admitted(suffix='-998'), candidate()) is None
    assert publish(root, admitted(suffix='-999'), candidate()) == 'unexpected verdict path'
    assert len(ws.rows(root, 'attest')) == 1


@requires_descriptors
@pytest.mark.parametrize('leaf', [True, False])
def test_link_swap_before_readback(root, monkeypatch, leaf):
    path = root / admitted()['path']
    write = os.write

    def swap(fd, data):
        result = write(fd, data)
        part = path if leaf else path.parent
        target = part.with_name('moved')
        part.rename(target)
        part.symlink_to(target, target_is_directory=not leaf)
        return result

    monkeypatch.setattr(os, 'write', swap)
    refused(root, admitted(), candidate())
