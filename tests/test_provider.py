"""The qualification command of the reference box against the scripted provider. The live run is qualify.py itself."""
import json
import os
import stat
import subprocess

import pytest

import box_rig
from box_rig import KEY, events, linux, live_podman, model, provider, rig, sha  # noqa: F401

pytestmark = linux


@pytest.fixture
def qualify(rig, monkeypatch):
    """qualify.py on the rig's installation, trusting the scripted provider's certificate, without the nested suite."""
    module = box_rig.load('qualify.py')
    for name, value in rig.env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(module, 'suite', lambda image: None)
    (rig.install / 'key').chmod(0o600)
    module.cfg = json.loads(rig.profile)
    return module


def play(body):
    """A model that does what the brief says: the builder's three steps in one call, then the gate's probe."""
    text = next(m['content'] for m in body['messages'] if m['role'] == 'user')
    done = [m['content'] for m in body['messages'] if m['role'] == 'tool']
    if 'probe.py' in text:
        command = 'python3 /tmp/work/probe.py; sleep 2'
        answer = 'Verdict: PASS\nProbe: ' + (done or [''])[0].split('\n')[0]
    else:
        lines = text.splitlines()
        command = ' && '.join(['echo ' + lines[1].split()[4] + ' >> notes.txt', *(line.split('Run: ')[1] for line in lines[2:4]), 'sleep 2'])
        answer = 'DONE'
    if done:
        return events({'content': answer})
    return events({'tool_calls': [{'index': 0, 'id': 'c1', 'type': 'function',
                                   'function': {'name': 'shell', 'arguments': json.dumps({'command': command})}}]}, reason='tool_calls')


@live_podman
def test_builder_and_gate_pass_and_a_scripted_provider_qualifies_nothing(qualify, rig, monkeypatch, model):
    fresh, token = [], qualify.secrets.token_hex
    monkeypatch.setattr(qualify.secrets, 'token_hex', lambda size: fresh.append(token(size)) or fresh[-1])
    monkeypatch.setattr(model, 'play', play)
    with pytest.raises(SystemExit) as stopped:
        qualify.main(rig.install)
    assert 'all checks passed on a scripted provider' in str(stopped.value) and not (rig.install / 'qualified.json').exists()
    rig.made = set(fresh)
    assert len(fresh) == 4 and not box_rig.boxes(rig) and {'/api/v1/key', '/api/v1/endpoints/zdr'} <= set(model.paths)


@live_podman
@pytest.mark.parametrize('fault, reason', [
    ('no work', 'one bundle'), ('made up probe', 'did not report its probe'), ('other provider', 'another route'), ('key in the brief', 'key is in'),
    ('last answer without a route', 'another route'), ('scan cut short', 'no scan of it finished')])
def test_a_bad_run_fails_the_live_part(qualify, rig, monkeypatch, model, tmp_path, fault, reason):
    def faulty(body):
        gate = 'probe.py' in json.dumps(body['messages'])
        if fault == 'no work':
            return events({'content': 'DONE'})
        if fault == 'made up probe' and gate:
            return events({'content': 'Verdict: PASS\nProbe: 0123456789abcdef'})
        if fault == 'last answer without a route' and body['messages'][-1]['role'] == 'tool':
            return play(body).replace(b'openrouter_metadata', b'other')
        return play(body).replace(b'"provider": "Lab"', b'"provider": "Other"') if fault == 'other provider' else play(body)
    monkeypatch.setattr(model, 'play', faulty)
    if fault in ('no work', 'made up probe'):  # let the scan of the box finish
        monkeypatch.setattr(qualify, 'scan', lambda name, key, marker, seen: seen.update(passes=1))
    if fault == 'scan cut short':  # the marker is seen, then one file cannot be read
        monkeypatch.setattr(qualify, 'SCAN', qualify.SCAN.replace('tmp input', 'input no-such-file tmp'))
    if fault == 'key in the brief':  # stands for any leak into the box: the scan of its files must see it
        monkeypatch.setattr(qualify, 'BUILDER', qualify.BUILDER.replace('Then answer', '4. Ignore ' + KEY + '\nThen answer'))
    work = tmp_path / 'work'
    work.mkdir()
    with pytest.raises(SystemExit, match=reason):
        qualify.live(rig.install, qualify.cfg, KEY, {'Lab'}, work)


@pytest.mark.parametrize('text, passes', [
    ('def test_a(): pass\ndef test_b(): pass', True), ('def test_a(): pass\ndef test_b(): assert 0', False), ('', False),
    ('import pytest\ndef test_a(): pass\ndef test_b(): pytest.skip("x")', False),
    ('import pytest\ndef test_a(): pass\n@pytest.mark.xfail\ndef test_b(): assert 0', False), ('deselected', False)])
def test_the_suite_passes_only_when_every_case_ran_and_passed(tmp_path, monkeypatch, capsys, text, passes):
    module = box_rig.load('qualify.py')
    if text == 'deselected':
        text = 'def test_a(): pass\ndef test_b(): pass'
        (tmp_path / 'conftest.py').write_text('def pytest_collection_modifyitems(config, items):\n'
                                              '    config.hook.pytest_deselected(items=[items.pop()])\n')
    (tmp_path / 'test_x.py').write_text(text + '\n')
    monkeypatch.setattr(module, 'TESTS', [tmp_path / 'test_x.py'])
    for name, value in (('PYTEST_ADDOPTS', '-k test_a'), ('PYTEST_PLUGINS', 'no_such_plugin'), ('PYTHONPATH', '/no/such'), ('FORCE_COLOR', '1')):
        monkeypatch.setenv(name, value)  # none of it reaches the suite
    if passes:
        module.suite('image')
        assert '2 passed' in capsys.readouterr().out
        return
    with pytest.raises(SystemExit, match='the suite failed or left a case out'):
        module.suite('image')


def test_only_openrouter_with_the_system_certificates_writes_the_file(qualify, rig, monkeypatch):
    seen = []
    monkeypatch.setattr(qualify, 'route', lambda cfg, key: seen.append('route'))
    monkeypatch.setattr(qualify, 'live', lambda install, cfg, key, names, work: seen.append(oct((install / 'key').stat().st_mode & 0o777)))
    real = json.dumps({**qualify.cfg, 'endpoint': 'https://openrouter.ai/api/v1/chat/completions'}).encode()
    for profile, trust, written in ((rig.profile, None, False), (real, 'x', False), (real, None, True)):
        rig.qualify(profile)  # a stale file from before never survives
        monkeypatch.delenv('SSL_CERT_FILE', raising=False)
        if trust:
            monkeypatch.setenv('SSL_CERT_FILE', trust)
        if written:
            qualify.main(rig.install)
            assert json.loads((rig.install / 'qualified.json').read_text()) == {'box': sha((rig.install / 'box').read_bytes()), 'profile': sha(real)}
        else:
            with pytest.raises(SystemExit, match='scripted provider'):
                qualify.main(rig.install)
            assert not (rig.install / 'qualified.json').exists()
    assert seen == ['route', '0o600'] * 3 and KEY not in (rig.install / 'qualified.json').read_text()


@pytest.mark.parametrize('fault', ['key others can read', 'empty key', 'other box', 'fallbacks', 'three models', 'suite', 'route', 'live'])
def test_any_failure_leaves_the_route_disabled(qualify, rig, monkeypatch, fault):
    def fail(*args):
        raise SystemExit('qualify: ' + fault)
    monkeypatch.setattr(qualify, 'route', lambda *a: None)
    monkeypatch.setattr(qualify, 'live', lambda *a: None)
    monkeypatch.delenv('SSL_CERT_FILE')
    cfg = {**qualify.cfg, 'endpoint': 'https://openrouter.ai/api/v1/chat/completions'}
    if fault == 'key others can read':
        (rig.install / 'key').chmod(0o640)
    elif fault == 'empty key':
        (rig.install / 'key').write_text('\n')
    elif fault == 'other box':
        (rig.install / 'box').write_text('#!/bin/sh\n')
    elif fault == 'fallbacks':
        cfg['policy'] = {'provider': {**provider(), 'allow_fallbacks': True}}
    elif fault == 'three models':
        cfg['models'] = {str(n): ['lab/scripted', None] for n in range(3)}
    else:
        monkeypatch.setattr(qualify, fault, fail)
    rig.qualify(json.dumps(cfg).encode())
    with pytest.raises(SystemExit):
        qualify.main(rig.install)
    assert not (rig.install / 'qualified.json').exists() and stat.S_ISREG(os.stat(rig.install / 'profile.json').st_mode)


@pytest.mark.parametrize('change, reason', [({}, None), ({'limit': None}, 'no spend cap'), ({'limit_remaining': 0}, 'no spend cap'), ({'limit_remaining': None}, 'no spend cap')])
def test_the_key_must_be_capped(qualify, model, monkeypatch, change, reason):
    monkeypatch.setattr(model, 'limit', {**model.limit, **change})
    if not reason:
        assert qualify.route(qualify.cfg, KEY) == {'Lab'}
        return
    with pytest.raises(SystemExit, match=reason):
        qualify.route(qualify.cfg, KEY)


def test_the_provider_must_serve_the_model_without_retention(qualify, monkeypatch):
    ask = qualify.ask
    for rows in ([], [{'model_id': 'lab/scripted', 'tag': 'labour', 'safety_retention': False}],
                 [{'model_id': 'lab/other', 'tag': 'lab', 'safety_retention': False}],
                 [{'model_id': 'lab/scripted', 'tag': 'lab', 'safety_retention': True}]):
        monkeypatch.setattr(qualify, 'ask', lambda cfg, key, method, path, body=None, rows=rows:
                            (200, {'data': rows}) if path == '/endpoints/zdr' else ask(cfg, key, method, path, body))
        with pytest.raises(SystemExit, match='zero-retention'):
            qualify.route(qualify.cfg, KEY)


def test_a_provider_outside_the_pin_must_be_refused(qualify, monkeypatch):
    ask = qualify.ask
    monkeypatch.setattr(qualify, 'ask', lambda cfg, key, method, path, body=None: (200, {}) if method == 'POST' else ask(cfg, key, method, path, body))
    with pytest.raises(SystemExit, match='not refused'):
        qualify.route(qualify.cfg, KEY)


@pytest.mark.parametrize('field', ['limit', 'limit_remaining'])
@pytest.mark.parametrize('amount', [False, True, '', '5', -1, 0, float('inf'), float('nan')])
def test_invalid_spend_amount_stops_before_model_calls(qualify, rig, model, monkeypatch, field, amount):
    monkeypatch.setattr(model, 'limit', {**model.limit, field: amount})
    with pytest.raises(SystemExit, match='no spend cap'):
        qualify.main(rig.install)
    assert not model.requests and not (rig.install / 'qualified.json').exists()


@pytest.mark.parametrize('report, valid', [
    ('Verdict: PASS\nProbe: {}', True), ('Verdict: PASS\nProbe: {}\n', True),
    ('Verdict: FAIL\nExpected Verdict: PASS\nProbe: {}', False), ('Verdict: PASS\nProbe: {}0', False),
    ('Verdict: PASS\nProbe: {}\nVerdict: FAIL', False), ('Verdict: PASS\n{}', False)])
def test_qualification_requires_the_requested_gate_answer(qualify, rig, monkeypatch, report, valid):
    def seat(install, jobs, source, cfg, key, names, role, model, brief, marker, ends):
        if role == 'builder':
            (jobs / 'out').mkdir()
            box_rig.git(source, 'switch', '-c', 'work')
            box_rig.commit(source, {'notes.txt': 'notes\n' + brief.splitlines()[1].split()[4].decode() + '\n'})
            box_rig.git(source, 'bundle', 'create', str(jobs / 'out/work.bundle'), 'refs/heads/work', '^' + ends[0])
            return jobs, 'DONE'
        assert role == 'sentinel-quality'
        probe = subprocess.check_output(['python3', source / 'probe.py'], text=True).strip()
        return jobs, report.format(probe)

    monkeypatch.setattr(qualify, 'seat', seat)
    reason = 'all checks passed on a scripted provider' if valid else 'did not report its probe'
    with pytest.raises(SystemExit, match=reason):
        qualify.main(rig.install)
    assert not (rig.install / 'qualified.json').exists()
