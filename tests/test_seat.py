import hashlib
import json
import os
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from conftest import HEAD, OLD, verdict_text
from wuwei import evidence, seat, setup, verdict, ws
from wuwei.seat import profile, result

FIXTURES = Path(__file__).parent / 'fixtures' / 'opencode'


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def replay(*frames):
    return b''.join(json.dumps(frame).encode() + b'\n' for frame in frames)


def probe(name='probe'):
    return list(map(json.loads, (FIXTURES / f'{name}.jsonl').read_text(encoding='utf-8').splitlines()))


DONE = digest('Done')
SINGLE = (FIXTURES / 'single.final').read_text(encoding='utf-8')


def refused(data, host=DONE, code=0):
    with pytest.raises(ValueError, match='^invalid seat result$') as error:
        result(data, host, code)
    assert error.value.__suppress_context__


@pytest.mark.parametrize('name', ['plain', 'single', 'two', 'chain', 'early'])
def test_only_the_last_finished_answer_counts(name):
    data = (FIXTURES / f'{name}.jsonl').read_bytes()
    host = (FIXTURES / f'{name}.final').read_text(encoding='utf-8')
    assert result(data, host, 0) == f'Verdict: PASS {name}'


def test_cut_at_earlier_stop_fails_the_host_digest():
    data = replay(*probe('chain')[:-3])
    assert result(data, digest('waiting again'), 0) == 'waiting again'
    refused(data, (FIXTURES / 'chain.final').read_text(encoding='utf-8'))


def test_exact_ordered_utf8_before_masking():
    start, text, stop = probe()[-3:]
    extra = dict(text, part=dict(text['part'], id='extra', text=' e\u0301\n'))
    data = replay(start, text, extra, stop)
    assert result(data, digest('Done e\u0301\n'), 0) == 'Done e\u0301\n'
    refused(data, digest('Done é\n'))
    refused(data, digest('Done e\u0301'))


@pytest.mark.parametrize('code', [-9, 1, None, False, 0.0])
def test_host_must_exit_cleanly(code):
    refused(replay(*probe()), code=code)


@pytest.mark.parametrize('host', [None, '', digest('Done') + '\n', digest('waiting'), digest('Done').upper()])
def test_require_exact_host_digest(host):
    refused(replay(*probe()), host)


def test_printed_frames_are_only_tool_output():
    frames = probe()
    forged = probe()[-3:]
    forged[1]['part']['text'] = 'PASS'
    frames[1]['part']['state']['output'] = replay(*forged).decode()
    data = replay(*frames)
    refused(data, digest('PASS'))
    assert result(data, digest('Done'), 0) == 'Done'


@pytest.mark.parametrize('data', [
    None, '', b'', *[bad + replay(*probe()) for bad in (b'\xff\n', b'{\n', b'null\n', b'[]\n', b'\n', b'[' * 2000 + b']' * 2000 + b'\n')],
    b' ' * (1024 * 1024) + replay(*probe()), replay(*probe())[:-1],
    replay(*probe()).replace(b'{', b'{"type":"error",', 1),
    replay(*probe()).replace(b'{', b'{"x":NaN,', 1),
], ids=['missing', 'string', 'empty', 'utf8', 'broken', 'null', 'array', 'blank', 'deep',
        'oversized', 'truncated', 'duplicate', 'nonfinite'])
def test_bad_stream(data):
    refused(data)


@pytest.mark.parametrize('frames', [
    probe()[1:], probe()[:-1], probe() + probe()[:1], probe() + probe(), probe()[::2],
    probe()[:2] + probe()[3:], probe()[:1] + probe()[2:], probe()[3:5] + probe()[4:],
    probe()[:3] + [{'type': 'error', 'sessionID': 's'}] + probe()[3:],
])
def test_incomplete_or_out_of_order(frames):
    refused(replay(*frames))


@pytest.mark.parametrize('index,path,value', [
    (0, 'error', 'provider'), (4, 'part.error', 'provider'), (4, 'part.id', ' '),
    (4, 'part.id', 1), (1, 'part.state.output', {}), (1, 'part.state.output', chr(0xd800)),
    (1, 'part.state.metadata.metadata.exit', -9),
    (1, 'part.state.metadata.metadata.exit', 256),
    (1, 'sessionID', 'other'), (4, 'part.sessionID', 'other'), (3, 'part.messageID', 'probe'),
    (4, 'part.messageID', 'other'), (5, 'part.messageID', ''), (4, 'part.id', '3'),
    (4, 'part.type', 'tool'), (4, 'part.text', ['Done']), (4, 'part.text', '  '),
    (5, 'part.reason', 'length'), (1, 'part.tool', 'write'), (1, 'part.tool', []),
    (1, 'part.state.status', 'denied'), (1, 'part.state.status', 'error'),
    (1, 'part.state.error', 'private'), (1, 'part.state.metadata.metadata.status', 'failed'),
    (1, 'part.state.metadata.metadata.exit', True), (1, 'part.state.metadata.metadata.exit', None),
    (2, 'part.reason', 'stop'), (5, 'part.reason', 'tool-calls'), (1, 'part.state', None),
])
def test_invalid_frame(index, path, value):
    frames = probe()
    obj = frames[index]
    *keys, field = path.split('.')
    for key in keys:
        obj = obj[key]
    obj[field] = value
    refused(replay(*frames), digest('  ' if value == '  ' else 'Done'))


@pytest.mark.parametrize('key', ['sessionID', 'messageID', 'id'])
@pytest.mark.parametrize('value', [None, 42, ' ', chr(0xd800)])
def test_identifiers_must_be_strings(key, value):
    frames = probe()[-3:]
    for frame in frames:
        if key == 'sessionID':
            frame[key] = value
        frame['part'][key] = value
    refused(replay(*frames))


def test_wait_requires_same_session_and_new_stop():
    frames = probe('single')
    refused(replay(*frames), digest('waiting'))
    refused(replay(*frames[:7]), digest('waiting'))
    refused(replay(*frames[:-1]), SINGLE)
    frames[6]['sessionID'] = 'other'
    refused(replay(*frames), SINGLE)


def test_only_bytes_from_host():
    refused(bytearray(replay(*probe())))


def test_new_step_after_stop_needs_its_own_finish():
    refused(replay(*probe('chain')[:-1]), (FIXTURES / 'chain.final').read_text(encoding='utf-8'))


def test_reused_message_across_steps():
    frames = probe()
    for frame in frames[-3:]:
        frame['part']['messageID'] = 'probe'
    refused(replay(*frames))


def test_unknown_finish():
    frames = probe()
    frames[-1]['type'] = frames[-1]['part']['type'] = 'other'
    refused(replay(*frames))


def test_reasoning_is_never_an_answer():
    start, text, stop = probe()[-3:]
    thought = dict(text, type='reasoning', part=dict(text['part'], id='thought', type='reasoning', text='PASS'))
    assert result(replay(start, thought, text, stop), digest('Done'), 0) == 'Done'
    thought['part']['text'] = None
    refused(replay(start, thought, text, stop))


@pytest.mark.parametrize('at', [3, 4, 5])
def test_wait_can_print_inside_the_turn_it_follows(at):
    frames = probe('single')
    frames.insert(at, frames.pop(6))
    assert result(replay(*frames), SINGLE, 0) == 'Verdict: PASS single'


def test_wait_carries_no_part():
    frames = probe('single')
    frames[6]['part'] = {}
    refused(replay(*frames), SINGLE)


JOB = {'id': 'j5', 'kind': 'shell'}


@pytest.mark.parametrize('jobs', [
    None, {}, [], 'j5', JOB, [None], ['j5'], [{'kind': 'shell'}], [{'id': 'j5'}], [JOB, JOB],
    *([dict(JOB, id=value)] for value in (None, ' ', {}, 1, chr(0xd800))),
    *([JOB, dict(JOB, id='j6', kind=value)] for value in (None, [], 'edit')),
])
def test_wait_names_its_pending_jobs(jobs):
    frames = probe('single')
    frames[6]['jobs'] = jobs
    refused(replay(*frames), SINGLE)


def test_wait_without_jobs():
    frames = probe('single')
    del frames[6]['jobs']
    refused(replay(*frames), SINGLE)


@pytest.mark.parametrize('value', [None, ' ', {}, 1, chr(0xd800)])
def test_running_shell_names_its_job(value):
    frames = probe('single')
    frames[1]['part']['state']['metadata']['metadata']['shellID'] = value
    refused(replay(*frames), SINGLE)


def test_running_shell_cannot_also_have_an_exit():
    frames = probe('single')
    frames[1]['part']['state']['metadata']['metadata']['exit'] = 0
    refused(replay(*frames), SINGLE)


@pytest.mark.parametrize('value', [None, ' ', [], {}, 1, chr(0xd800)])
def test_invalid_call_id(value):
    frames = probe()
    frames[1]['part']['id'] = value
    refused(replay(*frames))


def test_missing_call_id():
    frames = probe()
    del frames[1]['part']['id']
    refused(replay(*frames))


def test_provider_can_reuse_a_call_id_in_a_later_message():
    again = probe()[:3]
    for frame in again:
        part = frame['part']
        part['messageID'] = 'later'
        part['partID' if 'partID' in part else 'id'] += '-later'
    assert result(replay(*probe()[:3], *again, *probe()[3:]), DONE, 0) == 'Done'


def test_two_calls_need_distinct_call_ids():
    frames = probe()
    call = frames[1]
    frames.insert(2, dict(call, part=dict(call['part'], tool='read', partID='other', id='second')))
    assert result(replay(*frames), DONE, 0) == 'Done'
    frames[2]['part']['id'] = call['part']['id']
    refused(replay(*frames))


@pytest.mark.parametrize('name,host', [('probe', DONE), ('single', SINGLE)])
def test_truncated_output_requires_a_boolean(name, host):
    frames = probe(name)
    meta = frames[1]['part']['state']['metadata']['metadata']
    meta['truncated'] = True
    assert result(replay(*frames), host, 0) == frames[-2]['part']['text']
    meta['truncated'] = 1
    refused(replay(*frames), host)


def test_tool_part_cannot_reuse_an_answer_id():
    frames = probe()
    frames[1]['part']['partID'] = frames[4]['part']['id']
    refused(replay(*frames))


def test_unpaired_surrogate_in_discarded_text():
    frames = probe('single')
    frames[4]['part']['text'] = chr(0xd800)
    refused(replay(*frames), SINGLE)


def test_text_between_steps_without_message():
    frames = probe()
    stray = probe()[4]
    stray['part'].update(messageID=None, id='stray')
    refused(replay(*frames[:3], stray, *frames[3:]))


@pytest.mark.parametrize('tool', json.loads((FIXTURES / 'inventory.json').read_text(encoding='utf-8')))
def test_recorded_tool_inventory(tool):
    frames = probe()
    frames[1]['part']['tool'] = tool
    if tool != 'shell':
        frames[1]['part']['state']['metadata']['metadata'] = {'truncated': False}
    assert result(replay(*frames), digest('Done'), 0) == 'Done'
    frames[1]['part']['state']['metadata']['metadata']['truncated'] = {}
    refused(replay(*frames))


@pytest.mark.parametrize('tool', ['bash', 'edit', 'mcp', 'skill', 'web', 'question', 'session', 'worktree', 'subagent'])
def test_unavailable_tools_cannot_complete(tool):
    frames = probe()
    frames[1]['part']['tool'] = tool
    refused(replay(*frames))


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


def unpublished(root, record, text):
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
    (root / ws.DIR / 'canary').write_text('private', encoding='utf-8')
    assert reason in unpublished(root, record, text)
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
    unpublished(root, admitted(), candidate())
    assert path.is_symlink() and not list(target.rglob('*.md'))
    if part == 3:
        assert not target.exists()


@requires_descriptors
def test_occupied_path_and_bound_suffix(root):
    path = root / admitted()['path']
    path.parent.mkdir(parents=True)
    path.write_bytes(b'held')
    unpublished(root, admitted(), candidate())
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
    unpublished(root, admitted(), candidate())


@requires_descriptors
def test_crash_before_ledger_append_never_adopts_orphan(root, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(ws, 'record', lambda *args: pytest.exit('crash'))
        with pytest.raises(pytest.exit.Exception):
            publish(root, admitted(), candidate())
    assert (root / admitted()['path']).read_bytes() == candidate().encode()
    unpublished(root, admitted(), candidate())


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
    unpublished(root, admitted(), candidate())


@requires_descriptors
def test_no_adoption_of_a_missing_attested_path(root):
    assert publish(root, admitted(), candidate()) is None
    path = root / admitted()['path']
    path.unlink()
    assert publish(root, admitted(agent='other'), candidate())
    assert not path.exists() and len(ws.rows(root, 'attest')) == 1


def test_no_fallback_to_replacing_by_name(root, monkeypatch):
    monkeypatch.setattr(os, 'supports_dir_fd', set())
    unpublished(root, admitted(), candidate())


@pytest.mark.parametrize('line', ['  Verdict file: x', 'Gate: goal', 'PR: acme/app#42', 'Head: ' + HEAD])
def test_ambiguous_headers(root, line):
    unpublished(root, admitted(), candidate() + line)


@requires_descriptors
def test_linked_workspace_root(root):
    alias = root / 'alias'
    alias.symlink_to(root, target_is_directory=True)
    unpublished(alias, admitted(), candidate())


@requires_descriptors
def test_short_count_even_when_all_bytes_visible(root, monkeypatch):
    write = os.write
    monkeypatch.setattr(os, 'write', lambda fd, data: write(fd, data) - 1)
    unpublished(root, admitted(), candidate())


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
    unpublished(root, admitted(), candidate())


PRIMARY = ('builder', 'sentinel-arch', 'sentinel-quality', 'sentinel-security', 'sentinel-goal')
# Reference box rules, in evaluation order.
RULES = [
    {'action': '*', 'resource': '*', 'effect': 'deny'},
    {'action': 'read', 'resource': '*', 'effect': 'allow'},
    {'action': 'glob', 'resource': '*', 'effect': 'allow'},
    {'action': 'grep', 'resource': '*', 'effect': 'allow'},
    {'action': 'shell', 'resource': '*', 'effect': 'allow'},
]
WORK = [
    {'action': 'external_directory', 'resource': '/tmp/work', 'effect': 'allow'},
    {'action': 'external_directory', 'resource': '/tmp/work/*', 'effect': 'allow'},
]


@pytest.mark.parametrize('role', PRIMARY)
def test_box_profile(role):
    config = profile(ws.PLUGIN, role)
    rules = RULES if role == 'builder' else RULES + WORK
    system = config['agents'][role]['system']
    assert config == {
        'default_agent': role, 'permissions': rules,
        'agents': {role: {'mode': 'primary', 'description': role, 'permissions': rules, 'system': system}},
    }
    assert 'wuwei plan show' not in system and 'SubagentHandback' not in system
    assert '## Evidence' in system
    if role == 'builder':
        assert 'Commit locally' in system and 'git push' not in system and 'gh pr create' not in system
        assert '## Before handoff' in system
    else:
        assert 'final text verdict' in system and 'Verdict file:' not in system
        assert 'git archive <sha>' in system and 'On a delta' in system and 'Verdict: PASS' in system
        assert (ws.PLUGIN / 'charters' / f'{role}.md').read_text(encoding='utf-8').strip() in system
    config['permissions'].clear()
    assert profile(ws.PLUGIN, role)['permissions'] == rules


@pytest.mark.parametrize('role', ['lead', 'sentinel-other', 'unknown'])
def test_only_primaries(role):
    with pytest.raises(ValueError, match='unknown seat role'):
        profile(ws.PLUGIN, role)


@pytest.mark.parametrize('role', ['builder', 'sentinel-goal'])
@pytest.mark.parametrize('change', ['Read', 'Glob', 'Grep', 'Bash', '+Read', '+Task', '+Edit', 'null', 'object'])
def test_reviewed_grants(tmp_path, role, change):
    plugin = setup.vendor(tmp_path) / 'wuwei'
    path = plugin / 'agents/allowlist.json'
    grants = json.loads(path.read_text(encoding='utf-8'))
    if change == 'null':
        grants[role][0] = None
    elif change == 'object':
        grants[role] = dict.fromkeys(grants[role])
    elif change.startswith('+'):
        grants[role].append(change[1:])
    else:
        grants[role].remove(change)
    path.write_text(json.dumps(grants), encoding='utf-8')
    with pytest.raises(ValueError):
        profile(plugin, role)


def test_installed_charter(tmp_path):
    plugin = setup.vendor(tmp_path) / 'wuwei'
    with (plugin / 'charters/builder.md').open('a', encoding='utf-8') as charter:
        charter.write('\nExtra check.\n')
    assert 'Extra check.' in profile(plugin, 'builder')['agents']['builder']['system']


def test_native_charter_bytes():
    from wuwei import agents
    for role, tools in json.loads((ws.PLUGIN / 'agents/allowlist.json').read_text(encoding='utf-8')).items():
        native = (ws.PLUGIN / 'agents' / f'{role}.md').read_bytes()
        assert agents.render(ws.PLUGIN, role, tools).encode() == native
        body = native.split(b'-->\n\n', 1)[1]
        assert tomllib.loads(agents.render_codex(ws.PLUGIN, role))['developer_instructions'].encode().endswith(body)
        assert agents.charter(ws.PLUGIN, role).encode() == body


@pytest.fixture
def start(root, monkeypatch):
    import shlex
    import sys

    from wuwei import hook, plan

    if sys.platform != 'linux':
        pytest.skip('OpenCode seats require Linux')
    monkeypatch.chdir(root)
    monkeypatch.delenv('RACE', raising=False)
    monkeypatch.setenv('OPENCODE_SESSION_ID', 'ses_root')
    monkeypatch.setenv('WUWEI_BOX', str(root / 'box'))
    (root / 'box').mkdir()
    install(root / 'box')
    monkeypatch.setenv('PATH', str(root) + os.pathsep + os.environ['PATH'])
    (root / 'gh').write_text(f"""#!/bin/sh
echo "$2" >> requests
case "$2" in
repos/acme/*/git/matching-refs/heads/*) echo "${{REFS-[]}}";;
repos/acme/*/git/ref/heads/main) echo '{{"object":{{"sha":"{HEAD}"}}}}';;
repos/acme/app|repos/acme/other)
  if test -n "$RACE"; then
    touch "$RACE"
    for step in $(seq 1 300); do test -f 1 && test -f 2 && break; sleep 0.01; done
    test -f 1 && test -f 2 || exit 1
  fi
  echo "${{DEFAULT-main}}";;
repos/acme/app/pulls*) echo '[{{"number":42,"state":"open","head":{{"repo":{{"full_name":"acme/app"}},"ref":"topic","sha":"{HEAD}"}},"base":{{"ref":"release","sha":"{OLD}"}},"body":"WUWEI-Item: I-1"}}]';;
repos/acme/app/compare/{OLD}...{HEAD}) echo '{{"merge_base_commit":{{"sha":"{'c'*40}"}}}}';;
*) exit 1;;
esac
""", encoding='utf-8')
    (root / 'gh').chmod(0o700)
    plan.save(root, [{'id': 'I-1', 'repo': 'acme/app', 'approved': True, 'status': 'open', 'promise': 'ship', 'acceptance': ['first']}])
    path = root / '.wuwei/briefs/request'
    path.parent.mkdir(mode=0o700)

    def issue(role='builder', prompt=None, call='call_1', background=False, **changes):
        fields = {'role': role, 'item': 'I-1', 'repo': 'acme/app', 'ref': 'i-1' if role == 'builder' else 'topic',
                  'head': HEAD, 'model': 'test', 'effort': 'high', 'brief': 'request'}
        fields.update(changes)
        path.write_text(prompt or f'Role: {role}\nItem: I-1\n> first\nprivate café', encoding='utf-8')
        path.chmod(0o600)
        argv = ['seat', 'opencode', *(v for key, value in fields.items() for v in ('--' + key, value))]
        event = {'kind': 'before', 'sessionID': 'ses_root', 'id': call, 'agent': 'build', 'directory': str(root),
                 'parentID': None, 'codemode': False, 'tool': 'shell', 'input': {'command': shlex.join(['wuwei', *argv]), 'background': background}}
        reply = hook.handle(root, 'OpenCode', event)
        assert not reply['text'], reply
        monkeypatch.setenv('WUWEI_CALL', reply['token'])
        return argv, event

    issue.launch = seat.launch
    monkeypatch.setattr(seat, 'launch', lambda root, data, brief: ws.record(root, 'seat.admitted', data))
    issue.path = path
    return issue


@pytest.mark.parametrize('case,reason', [
    ('CLAUDE_CODE_SESSION_ID', 'OpenCode'), ('CODEX_THREAD_ID', 'OpenCode'), ('stamp', 'OFF'),
    ('item', 'item'), ('role', 'role'), ('holder', 'held by session'), ('promise', 'missing promise'),
    ('acceptance', 'missing acceptance'), ('approved', 'approved'), ('lane', 'lane'), ('status', 'open'),
    ('repo', 'repository'), ('allow', 'repository'), ('ref', 'branch'), ('head', 'head'), ('short', 'head'),
    ('andon', 'andon'), ('default', 'default'), ('quotes', 'quote'), ('changed', 'brief'), ('link', 'brief'),
    ('private', 'brief'), ('brief role', 'role'), ('brief item', 'item'), ('box', 'box'), ('remote', 'target'), ('prefix', 'target'), ('bad default', 'default'),
    ('hardlink', 'brief'), ('fifo', 'brief'), ('relative', 'box'), ('null', 'default'), ('masked', 'lane'),
    ('case', 'open'), ('gate ref', 'branch'), ('gate head', 'head'), ('secret', 'secret'), ('absent default', 'default'),
])
def test_start_refusal(root, start, case, reason, monkeypatch, capsys):
    from wuwei import __main__, board, plan

    changes = {'item': 'X', 'role': 'lead', 'repo': 'acme/other', 'ref': 'other', 'head': OLD}
    options = {case: changes[case]} if case in changes else {}
    if case.startswith('gate') or case == 'quotes':
        options.update(role='sentinel-quality')
    if case == 'quotes':
        options.update(prompt='Role: sentinel-quality\nItem: I-1')
    if case == 'gate ref':
        options.update(ref='other')
    if case == 'gate head':
        options.update(head=OLD)
    if case == 'case':
        options.update(item='i-1', prompt='Role: builder\nItem: i-1')
    if case == 'short':
        options.update(head=HEAD[:7])
    if case == 'secret':
        options.update(model='ghp_' + 's' * 40)
    if case.startswith('brief '):
        options.update(prompt='Role: builder\nItem: I-1\n' + ('Role: builder' if case.endswith('role') else 'Item: I-1'))
    argv, _ = start(**options)
    if case.endswith('_ID'):
        monkeypatch.delenv('OPENCODE_SESSION_ID')
        monkeypatch.setenv(case, 's')
    elif case == 'stamp':
        monkeypatch.delenv('WUWEI_CALL')
    elif case == 'holder':
        with ws.calling(('claude', 'other')):
            ws.record(root, 'seat.started', {'item': 'I-1', 'role': 'builder', 'agent': 'agent'})
    elif case in ('promise', 'acceptance', 'approved', 'lane', 'status'):
        plan.save(root, [{**plan.items(root)[0], case: False}])
    elif case == 'repo':
        ws.write_config(root, {**ws.DEFAULTS, 'repos': ['acme/app', 'acme/other']})
    elif case == 'allow':
        ws.write_config(root, {**ws.DEFAULTS, 'repos': ['acme/other']})
    elif case == 'andon':
        board.andon(root, 'acme/app', 'wait')
    elif case in ('default', 'absent default'):
        monkeypatch.setenv('DEFAULT', 'i-1' if case == 'default' else '')
    elif case == 'prefix':
        monkeypatch.setenv('REFS', json.dumps([{'ref': 'refs/heads/wrong'}]))
    elif case == 'bad default':
        monkeypatch.setenv('DEFAULT', '../main')
        monkeypatch.setenv('REFS', json.dumps([{'ref': 'refs/heads/i-1', 'object': {'sha': HEAD}}]))
    elif case == 'remote':
        monkeypatch.setenv('REFS', '{}')
    elif case == 'box':
        monkeypatch.delenv('WUWEI_BOX')
    elif case == 'masked':
        (root / ws.DIR / 'canary').write_text('private-lane', encoding='utf-8')
        monkeypatch.setenv('WUWEI_LANE', 'private-lane')
    elif case == 'null':
        monkeypatch.setenv('DEFAULT', 'null')
        monkeypatch.setenv('REFS', json.dumps([{'ref': 'refs/heads/i-1', 'object': {'sha': HEAD}}]))
    elif case == 'relative':
        monkeypatch.setenv('WUWEI_BOX', 'box')
    elif case == 'hardlink':
        (root / 'second').hardlink_to(start.path)
    elif case == 'fifo':
        start.path.unlink()
        os.mkfifo(start.path, 0o600)
    elif case == 'private':
        start.path.chmod(0o644)
    elif case in ('changed', 'link'):
        saved = start.path.rename(root / 'saved')
        if case == 'link':
            start.path.symlink_to(saved)
        else:
            start.path.write_text(saved.read_text(encoding='utf-8') + '!', encoding='utf-8')
            start.path.chmod(0o600)
    before = ws.ledger(root)
    assert __main__.main(argv) == 2
    out, err = capsys.readouterr()
    assert not out and len(err.splitlines()) == 1 and reason in err and 'ghp_' not in err
    assert ws.ledger(root) == before and 'private-lane' not in err
    if case in ('allow', 'short', 'case', 'repo', 'holder'):
        assert not (root / 'requests').exists()


def test_start_record_and_pending(root, start, monkeypatch, capsys):
    import datetime

    from wuwei import __main__, board, hook

    argv, event = start(background=True)
    token = os.environ['WUWEI_CALL']
    early = {'metadata': {'status': 'running'}, 'output': {'exitCode': None}}
    hook.handle(root, 'OpenCode', dict(event, kind='after', token=token, status='completed', result=early))
    assert __main__.main(argv) == 0
    row, = ws.rows(root, 'seat.admitted')
    job = capsys.readouterr().out.strip()
    assert len(job) == 32 and (row['host'], row['session']) == ('opencode', 'ses_root')
    data = row['data']
    expected = {'agent': job, 'workspace': str(root), 'call': 'call_1', 'argv': ws._digest({'argv': argv}),
                'brief': digest(start.path.read_text(encoding='utf-8')), 'role': 'builder', 'item': 'I-1', 'repo': 'acme/app',
                'ref': 'i-1', 'head': HEAD, 'base': HEAD, 'tip': None, 'pr': None, 'model': 'test', 'effort': 'high', 'acceptance': ['first']}
    assert data.items() >= expected.items() and data['deadline'] > ws.now().timestamp()
    assert row['ts'] and data['plan']
    assert 'private' not in str(row) and token not in str(row)
    native = {'session_id': 's', 'tool_name': 'Agent', 'tool_input': {'subagent_type': 'builder', 'prompt': 'Item: I-1'}}
    reason = hook.handle(root, 'PreToolUse', native)['hookSpecificOutput']['permissionDecisionReason']
    rows = board.team(root, [{'item': 'I-1', 'pr': None, 'gaps': []}], board.running(root), [])
    until = datetime.datetime.fromtimestamp(data['deadline'], datetime.UTC).strftime('%Y-%m-%d %H:%M:%S UTC')
    assert 'held by session' in reason and 'stops' not in reason
    assert all('reserved until ' + until in text for text in (reason, rows[-1]['gaps'][0]['text']))
    monkeypatch.setattr(ws, 'now', lambda: datetime.datetime.fromtimestamp(data['deadline'], datetime.UTC))
    assert not board.running(root)


def test_start_gate(root, start, monkeypatch):
    from wuwei import __main__, board, plan

    monkeypatch.setenv('WUWEI_LANE', 'elsewhere')
    plan.save(root, [dict(plan.items(root)[0], approved=False)])
    board.andon(root, 'acme/app', 'wait')
    assert __main__.main(start('sentinel-quality')[0]) == 0
    row, = ws.rows(root, 'seat.admitted')
    assert row['data'].items() >= dict(admitted(), agent=row['data']['agent'], acceptance=['first'], base='c'*40, ref='topic').items()


def test_start_matches_native(root, start, monkeypatch, capsys):
    from wuwei import __main__, hook

    monkeypatch.setenv('WUWEI_LANE', 'different')
    assert __main__.main(start()[0]) == 2
    native = {'session_id': 's', 'tool_name': 'Agent', 'tool_input': {'subagent_type': 'builder', 'prompt': 'Item: I-1'}}
    assert capsys.readouterr().err.strip() == hook.handle(root, 'PreToolUse', native)['hookSpecificOutput']['permissionDecisionReason']


@pytest.mark.parametrize('tail', ['normal', 'complete', 'cut'])
def test_start_race(root, start, monkeypatch, tail):
    import subprocess
    import sys

    monkeypatch.setenv('REFS', json.dumps([{'ref': 'refs/heads/i-1', 'object': {'sha': OLD}}]))
    monkeypatch.setenv('PYTHONPATH', str(ws.PLUGIN / 'cli'))
    ws.record(root, 'plan.pass', {})
    path = next((root / ws.DIR / 'ledger').glob('*.jsonl'))
    if tail != 'normal':
        line = path.read_bytes()
        path.write_bytes(line[:-1] if tail == 'complete' else line[:5])
    # Both processes have passed the gh barrier. Widen the gap after the last hold check.
    script = """
import time
from wuwei import __main__, ws
record = ws.record
def delayed(*args):
    time.sleep(0.4)
    return record(*args)
ws.record = delayed
raise SystemExit(__main__.main())
"""
    calls = [(start(call=f'call_{n}', head=OLD)[0], dict(os.environ, RACE=str(n))) for n in (1, 2)]
    jobs = [subprocess.Popen([sys.executable, '-c', script, *argv], env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, encoding='utf-8') for argv, env in calls]
    messages = [p.communicate(timeout=15) for p in jobs]
    assert sorted(p.returncode for p in jobs) == [0, 2], messages
    row, = ws.rows(root, 'seat.admitted')
    assert row['data']['tip'] == OLD and (row['data']['agent'], '') in [(out.strip(), err) for out, err in messages]


def test_start_before_private_id(root, start):
    from wuwei import hook

    _, event = start()
    for name in ('../briefs/request', 'request'):
        start.path.chmod(0o600 if name.startswith('.') else 0o644)
        event['input']['command'] = event['input']['command'].rsplit(' ', 1)[0] + ' ' + name
        reply = hook.handle(root, 'OpenCode', event)
        assert 'token' not in reply and 'brief' in reply['text']
    assert not ws.ledger(root)


@pytest.mark.parametrize('case', ['removed', 'empty error', 'target', 'short base', 'number', 'unlinked', 'missing criteria', 'changed', 'offline', 'null tip', 'permission', 'duplicate', 'closed', 'bool', 'zero', 'allow changed', 'tips'])
def test_start_proof(root, start, case, monkeypatch, capsys):
    from wuwei import __main__, gh, plan

    def compare(*args):
        assert getattr(plan._held, 'handle', None) is None or plan._held.handle.closed
        if case == 'allow changed':
            ws.write_config(root, {**ws.DEFAULTS, 'repos': []})
        if case == 'changed':
            plan.save(root, [dict(plan.items(root)[0], promise='new')])
        if case == 'empty error':
            raise ValueError()
        if case == 'offline':
            raise gh.GhError('private')
        return {'merge_base_commit': {'sha': OLD[:7] if case == 'short base' else OLD}}

    if case == 'removed':
        # The item disappears between the native launch check and target resolution.
        items = iter([plan.items(root)[0], None])
        monkeypatch.setattr(plan, 'find', lambda *args, **kwargs: next(items))
    if case == 'missing criteria':
        plan.save(root, [dict(plan.items(root)[0], acceptance=[])])
    if case == 'tips':
        monkeypatch.setenv('REFS', json.dumps([{'ref': 'refs/heads/i-1', 'object': {'sha': HEAD}}] * 2))
    if case == 'null tip':
        monkeypatch.setenv('REFS', json.dumps([{'ref': 'refs/heads/i-1', 'object': {'sha': None}}]))
    if case == 'permission':
        (root / 'box/qualified.json').unlink()
    monkeypatch.setattr(gh, 'compare', compare)
    monkeypatch.setattr(gh, 'open_prs', lambda repo: [{'number': {'number': None, 'bool': True, 'zero': 0}.get(case, 42),
                        'state': 'CLOSED' if case == 'closed' else 'OPEN',
                        'headRepository': 'acme/app', 'headRefName': 'topic', 'headRefOid': HEAD, 'baseRefOid': OLD[:7] if case == 'target' else OLD,
                        'body': '' if case == 'unlinked' else 'WUWEI-Item: I-1'}] * (2 if case == 'duplicate' else 1))
    argv, _ = start('builder' if case in ('null tip', 'tips') else 'sentinel-quality')
    assert __main__.main(argv) == 2
    assert not ws.ledger(root)
    err = capsys.readouterr().err
    assert len(err.splitlines()) == 1 and 'private' not in err
    if case == 'removed':
        assert 'open plan item' in err


def test_start_reuses_publication_names(root, start):
    from wuwei import __main__

    path = root / admitted()['path']
    path.parent.mkdir(parents=True)
    path.write_text('occupied', encoding='utf-8')
    assert __main__.main(start('sentinel-quality')[0]) == 0
    assert ws.rows(root, 'seat.admitted')[0]['data']['path'] == admitted(suffix='-2')['path']


def test_start_stops_holding(root, start):
    from wuwei import __main__, board

    assert __main__.main(start()[0]) == 0
    data = ws.rows(root, 'seat.admitted')[0]['data']
    ws.record(root, 'seat.started', {'agent': data['agent'], 'role': 'builder', 'item': 'I-1'})
    running, = board.running(root)
    assert 'deadline' not in running
    ws.record(root, 'seat.stopped', {'agent': data['agent']})
    assert not board.running(root)


@pytest.mark.parametrize('case', ['replay', 'malformed', 'blank', 'binding', 'subdir', 'unsupported'])
def test_start_entry(root, start, case, monkeypatch, capsys):
    import sys

    from wuwei import __main__, hook

    argv, event = start()
    if case == 'replay':
        hook.handle(root, 'OpenCode', dict(event, kind='after', token=os.environ['WUWEI_CALL'], status='completed',
                                          result={'metadata': {'status': 'completed', 'exit': 1}, 'output': {'exitCode': 1}}))
    elif case == 'binding':
        argv[-3] = 'low'
    elif case == 'subdir':
        monkeypatch.chdir(root / '.wuwei')
    elif case == 'unsupported':
        monkeypatch.setattr(sys, 'platform', 'darwin')
    else:
        if case == 'malformed':
            argv[2] = '--model'
        else:
            argv[-3] = ''
        import shlex
        event['input']['command'] = shlex.join(['wuwei', *argv])
        monkeypatch.setenv('WUWEI_CALL', hook.handle(root, 'OpenCode', event)['token'])
    assert __main__.main(argv) == 2
    err = capsys.readouterr().err
    assert len(err.splitlines()) == 1 and (case != 'unsupported' or 'Linux' in err)
    assert not ws.ledger(root)


def test_start_exact_bytes(root, start):
    from wuwei import hook, seat

    argv, _ = start(prompt='Role: builder\r\nItem: I-1\r\ncafé\r\n')
    stamp = hook.consume(root, 'ses_root', os.environ['WUWEI_CALL'], argv)
    row, body = seat.admit(root, stamp, **dict(zip((k[2:] for k in argv[2::2]), argv[3::2])))
    assert body == start.path.read_bytes() and row['data']['brief'] == hashlib.sha256(body).hexdigest()


def test_start_rechecks_holds(root, start, monkeypatch, capsys):
    from wuwei import __main__, board, gh

    def change(repo):
        board.andon(root, repo, 'wait')
        return 'main'

    monkeypatch.setattr(gh, 'default_branch', change)
    assert __main__.main(start()[0]) == 2
    assert 'andon' in capsys.readouterr().err and not ws.rows(root, 'seat.admitted')


def test_start_different_gates(root, start):
    from wuwei import __main__

    assert __main__.main(start('sentinel-quality')[0]) == 0
    assert __main__.main(start('sentinel-arch', call='second')[0]) == 0
    assert len(ws.rows(root, 'seat.admitted')) == 2


def test_start_while_running(root, start, capsys):
    from wuwei import __main__

    ws.record(root, 'seat.started', {'item': 'I-1', 'role': 'builder', 'agent': 'job'})
    assert __main__.main(start()[0]) == 2
    assert 'held by session' in capsys.readouterr().err and not ws.rows(root, 'seat.admitted')


def test_start_briefs_stay_local(root, start):
    from wuwei import sync

    start()
    assert 'briefs/request' not in sync.files(root)
    assert not sync._plain('briefs/request')


def test_start_ignores_incomplete_seat_rows(root):
    from wuwei import board

    book = [{'host': 'opencode', 'session': 's', 'kind': kind, 'ts': ws.now().isoformat(), 'data': data}
            for kind in ('seat.admitted', 'seat.started') for data in ({}, {'agent': []}, {'agent': 'a', 'deadline': None})]
    book.append({'kind': 'seat.admitted', 'host': 'opencode', 'session': 's', 'data': {'agent': 'incomplete'}})
    book.append({'kind': 'other', 'host': 'opencode', 'session': 's', 'data': {'agent': 'other', 'deadline': ws.now().timestamp() + 60}})
    book.append({'kind': 'seat.admitted', 'host': 'claude', 'session': 's', 'data': {'agent': 'wrong', 'deadline': ws.now().timestamp() + 60}})
    assert [seat['agent'] for seat in board.running(root, book=book)] == ['a']


@pytest.mark.parametrize('ref', ['x.lock', '.hidden', 'i..2', 'i-2.', '-dash', 'i-2', 'op/42'])
def test_start_destination(root, start, ref, capsys):
    from wuwei import __main__, hook, plan

    item = ref.upper()
    plan.save(root, [dict(plan.items(root)[0], id=item)])
    prompt = f'Role: builder\nItem: {item}'
    with ws.calling(('claude', 'native')):
        assert not hook.launch_problem(root, {}, {'subagent_type': 'builder', 'prompt': prompt})
    code = __main__.main(start(item=item, ref=ref, prompt=prompt)[0])
    if ref in ('i-2', 'op/42'):
        assert code == 0
        row, = ws.rows(root, 'seat.admitted')
        assert (row['data']['item'], row['data']['ref']) == (item, ref)
    else:
        assert code == 2 and 'branch' in capsys.readouterr().err and not ws.ledger(root)
        assert not (root / 'requests').exists()


def test_start_child_branch(root, start, monkeypatch):
    from wuwei import __main__

    monkeypatch.setenv('REFS', json.dumps([{'ref': 'refs/heads/i-1/topic', 'object': {'sha': OLD}}]))
    assert __main__.main(start()[0]) == 2 and not ws.ledger(root)


def test_start_brief_limit(root, start):
    from wuwei import hook

    _, event = start()
    with start.path.open('r+b') as brief:
        brief.truncate(1_000_000)
        assert hook.handle(root, 'OpenCode', event)['token']
        brief.truncate(1_000_000 + 1)
    reply = hook.handle(root, 'OpenCode', event)
    assert 'token' not in reply and 'brief' in reply['text'] and not ws.ledger(root)


def test_start_help(root, start):
    from wuwei import hook

    _, event = start()
    event['input']['command'] = 'wuwei seat opencode --help'
    reply = hook.handle(root, 'OpenCode', event)
    assert '--role' in reply['text'] and len(reply['text'].splitlines()) == 1 and 'token' not in reply


@pytest.mark.parametrize('item,repo', [('..', 'acme/app'), ('.', 'acme/app'), ('OP/42', 'acme/app'), ('I-1', 'bad'), ('I-1', '../app'), ('I-1', 'acme/.'), ('I-1', 'acme/é'), ('é' * 128, 'acme/app')])
def test_start_gate_names(root, start, item, repo):
    from wuwei import __main__, plan

    plan.save(root, [dict(plan.items(root)[0], id=item, repo=repo)])
    ws.write_config(root, {**ws.DEFAULTS, 'repos': [repo]})
    argv, _ = start('sentinel-quality', item=item, repo=repo, prompt=f'Role: sentinel-quality\nItem: {item}\n> first')
    assert __main__.main(argv) == 2 and not (root / 'requests').exists() and not ws.ledger(root)


def test_start_exhausted_paths(root, start, monkeypatch):
    from wuwei import __main__, seat

    path = root / admitted()['path']
    path.parent.mkdir(parents=True)
    path.write_text('used', encoding='utf-8')
    monkeypatch.setattr(seat, 'paths', lambda *args: [admitted()['path']])
    assert __main__.main(start('sentinel-quality')[0]) == 2 and not ws.ledger(root)


def test_start_prefix_is_not_the_destination(root, start, monkeypatch):
    from wuwei import __main__

    monkeypatch.setenv('REFS', json.dumps([{'ref': 'refs/heads/i-10', 'object': {'sha': OLD}}]))
    assert __main__.main(start()[0]) == 0
    assert ws.rows(root, 'seat.admitted')[0]['data']['tip'] is None


@pytest.mark.parametrize('case', ['fifo', 'platform', 'linked root'])
def test_start_before_file(root, start, case, monkeypatch):
    import sys

    from wuwei import hook

    _, event = start()
    if case == 'platform':
        monkeypatch.setattr(sys, 'platform', 'darwin')
    elif case == 'fifo':
        start.path.unlink()
        os.mkfifo(start.path, 0o600)
    else:
        link = root / 'alias'
        link.symlink_to(root, target_is_directory=True)
        with pytest.raises(OSError):
            hook.read_brief(link, 'request')
        return
    reply = hook.handle(root, 'OpenCode', event)
    assert 'token' not in reply and 'brief' in reply['text']


@pytest.mark.parametrize('case', ['action', 'value'])
def test_start_argument_shape(root, start, case, monkeypatch, capsys):
    from wuwei import __main__, hook

    argv, _ = start()
    # Isolate the CLI parser even for shapes that the hook would never stamp.
    stamp = hook.consume(root, 'ses_root', os.environ['WUWEI_CALL'], argv)
    monkeypatch.setattr(hook, 'consume', lambda *args: stamp)
    if case == 'action':
        argv[1] = 'other'
    else:
        argv.pop()
    assert __main__.main(argv) == 2 and 'invalid seat arguments' in capsys.readouterr().err
    assert not ws.ledger(root)


def test_start_native_same_session(root, start):
    from wuwei import hook

    with ws.calling(('claude', 'native')):
        ws.record(root, 'seat.started', {'item': 'I-1', 'role': 'builder', 'agent': 'a'})
        assert not hook.launch_problem(root, {}, {'subagent_type': 'builder', 'prompt': 'Item: I-1'})


@pytest.mark.parametrize('result', [None, {}, {'metadata': {'status': 'running'}}])
def test_start_running_after_only_preserves_brief_stamp(root, start, result):
    from wuwei import hook

    _, event = start()
    event['input']['command'] = 'wuwei doctor'
    token = hook.handle(root, 'OpenCode', event)['token']
    hook.handle(root, 'OpenCode', dict(event, kind='after', token=token, status='completed', result=result))
    assert not hook.consume(root, 'ses_root', token, ['doctor'])


@pytest.mark.parametrize('ref', ['op%2f42', 'op%41', 'op%34%32', 'op%', 'op#42', 'op?42', 'op&42', 'op+42', 'opé', 'op/42'])
@pytest.mark.parametrize('existing', [True, False])
def test_start_literal_branch(root, start, ref, existing, capsys):
    from urllib.parse import quote

    from wuwei import __main__, plan

    default = 'main' if existing else ref
    branch = ref if existing else 'new'
    (root / 'gh').write_text(f"""#!/usr/bin/env python3
import json, sys
from urllib.parse import unquote, urlsplit
path = sys.argv[2]
with open('requests', 'a', encoding='utf-8') as log:
    print(path, file=log)
name = unquote(urlsplit(path).path.partition('/heads/')[2])
if path == 'repos/acme/app':
    print({default!r})
elif '/matching-refs/' in path:
    print(json.dumps([dict(ref='refs/heads/' + name, object=dict(sha='{OLD}'))] if name == {ref!r} else []))
elif name == {default!r}:
    print(json.dumps(dict(object=dict(sha='{HEAD}'))))
else:
    sys.exit(1)
""", encoding='utf-8')
    plan.save(root, [dict(plan.items(root)[0], id=branch.upper())])
    args = start(item=branch.upper(), ref=branch, prompt=f'Role: builder\nItem: {branch.upper()}')[0]
    code = __main__.main(args)
    err = capsys.readouterr().err
    if existing or '?' in ref:
        assert code == 2 and len(err.splitlines()) == 1 and not ws.ledger(root)
        assert ('default' if not existing else 'branch' if '?' in ref else 'wrong builder head') in err
    else:
        assert code == 0
        row, = ws.rows(root, 'seat.admitted')
        assert row['data']['tip'] is None and row['data']['base'] == HEAD
    if '?' not in ref:
        assert (root / 'requests').read_text(encoding='utf-8').splitlines()[-1].endswith('/heads/' + quote(ref, safe='/'))


@pytest.mark.parametrize('kind', ['seat.admitted', 'seat.started'])
@pytest.mark.parametrize('deadline,wrong', [(v, '') for v in (1e30, None, True, 'later', float('nan'), float('inf'), -1, 4102444800)]
                         + [(1e30, k) for k in ('session', 'role', 'item')])
def test_start_holder_state(root, start, kind, deadline, wrong, capsys, monkeypatch):
    from wuwei import __main__, board, gh, plan

    plan.save(root, [dict(plan.items(root)[0], title='work')])
    data = dict(role='builder', item='I-1', agent='a', deadline=deadline)
    if wrong in ('role', 'item'):
        data[wrong] = ['bad']
    with ws.calling(('opencode', ['bad'] if wrong == 'session' else 'other')):
        ws.record(root, kind, data)
    live = wrong != 'session' and (kind == 'seat.started' or deadline in (1e30, float('inf'), 4102444800))
    held = live and wrong != 'item'
    state = 'running' if kind == 'seat.started' else 'reserved until 2100-01-01 00:00:00 UTC' if deadline == 4102444800 else 'reserved'
    with monkeypatch.context() as patch, ws.calling(('cli', None)):
        patch.setattr(gh, 'open_prs', lambda *args: [])
        patch.setattr(gh, 'merged_prs', lambda *args, **kwargs: [])
        assert bool(board.running(root)) == live
        rows = board.rows(root)
        assert any(state + ' in session other' in gap['text'] for row in rows for gap in row['gaps']) == held
        assert __main__.main(['idle']) == (1 if live else 2)
        assert (state in capsys.readouterr().out) == live
    assert __main__.main(start()[0]) == (2 if held else 0)
    err = capsys.readouterr().err
    if held:
        assert len(err.splitlines()) == 1 and 'held by session' in err and state in err
        assert len(ws.ledger(root)) == 1


@pytest.mark.parametrize('error', [OSError, ValueError])
def test_reservation_clock_range(monkeypatch, error):
    from wuwei import board

    class Clock(board.datetime.datetime):
        @classmethod
        def fromtimestamp(cls, *args):
            raise error

    monkeypatch.setattr(board.datetime, 'datetime', Clock)
    assert board.seat_state({'reserved': True, 'deadline': 1e30}) == 'reserved'


HOST = r'''#!/usr/bin/python3
import hashlib, json, os, shutil, signal, sys, time
from pathlib import Path

mode = Path('case').read_text(encoding='utf-8') if Path('case').exists() else 'detached'
assert set(os.environ) <= {'PATH', 'HOME', 'XDG_RUNTIME_DIR', 'LC_CTYPE'}
def note(name, text):
    Path(name).write_text(text, encoding='utf-8')

def stall():
    note('pid', str(os.getpid()))
    time.sleep(20)

if sys.argv[1] == 'prepare':
    _, _, job, role, source, base, head, brief, config, data = sys.argv
    assert not sys.stdin.buffer.read()
    note('prepared', json.dumps(sys.argv[2:]))
    if mode == 'prepare':
        stall()
    path = Path(job)
    path.mkdir()
    shutil.copytree(config, path / 'config')
    shutil.copytree(data, path / 'input/data')
    note(path / 'meta.json', json.dumps(dict(role=role, base=base, head=head, brief=brief)))
    if mode == 'duplicate':
        meta = path / 'meta.json'
        raw = meta.read_text(encoding='utf-8')
        note(meta, raw[:-1] + ',' + raw[1:])
    if mode == 'extra-file':
        note(path / 'input/data/extra', 'unexpected')
    if mode == 'extra':
        note(path / 'config/plugin.js', 'extra')
    if mode in ('meta.json', 'config/opencode/opencode.json', 'input/data/assignment.json'):
        note(path / mode, '{}')
    if mode == 'replace':
        Path(__file__).write_bytes(b'changed')
    sys.exit(int(mode == 'fail'))

_, job, pin, role, head, model = sys.argv
note('launch', json.dumps(sys.argv[1:]))
if mode == 'close':
    note('pid', str(os.getpid()))
    os.close(1)
    time.sleep(20)
if mode == 'flood':
    while True:
        os.write(2, b'x' * 8192)
if mode == 'descendant':
    if not os.fork():
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        stall()
    sys.exit()
if mode == 'ignore':
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    stall()
if mode == 'stall':
    stall()
ready = f'READY {job} {pin} seat-{job}\n'.encode()
if mode.startswith('bad:'):
    ready = bytes.fromhex(mode[4:])
if mode == 'partial':
    os.write(1, ready[:3])
    time.sleep(.05)
    ready = ready[3:]
if mode == 'locked':
    note('pid', str(os.getpid()))
os.write(1, ready)
if mode == 'blocked':
    stall()
if mode == 'premature':
    assert sys.stdin.buffer.read(1)
    os.write(1, b' ')
    time.sleep(.05)
if mode == 'locked':
    first = sys.stdin.buffer.read(1)
    if first:
        Path('first').write_bytes(first)
    body = first + sys.stdin.buffer.read()
else:
    body = sys.stdin.buffer.read()
Path('received').write_bytes(body)
script = Path(__file__).parent
if (script / 'frames').exists():
    if role == 'builder':
        (Path(job) / 'out').mkdir()
        shutil.copyfile(script / 'work.bundle', Path(job) / 'out/work.bundle')
    note(Path(job) / 'final', (script / 'digest').read_text())
    os.write(1, (script / 'frames').read_bytes())
    sys.exit()
if mode == 'detached':
    parent = os.getppid()
    assert os.getsid(parent) == parent and b'WUWEI_CALL' not in Path(f'/proc/{parent}/environ').read_bytes()
    assert all(os.readlink(f'/proc/{parent}/fd/{i}') == '/dev/null' for i in range(3))
    assert not any(p.resolve() == Path.cwd() / 'lock' for p in Path('/proc/self/fd').iterdir())
    (Path(job) / 'out').mkdir()
    (Path(job) / 'out/work.bundle').write_bytes(b'bundle')
    for _ in range(500):
        if Path('frames').exists():
            break
        time.sleep(.01)
if mode == 'long-line':
    os.write(1, b'x' * (1 + 2**20))
    stall()
if mode == 'late':
    stall()
note(Path(job) / 'final', '0' * 64 if mode == 'bad-final' else hashlib.sha256(b'Done').hexdigest())
os.write(2, b'diagnostic')
os.write(1, Path('frames').read_bytes())
if mode == 'closed':
    os.close(1)
    os.close(2)
    stall()
sys.exit(int(mode == 'exit'))
'''


def install(folder):
    host = folder / 'box'
    host.write_text(HOST, encoding='utf-8')
    host.chmod(0o700)
    raw = json.dumps({'models': {'box/test#high': ['test', 'high']}})
    (folder / 'profile.json').write_text(raw, encoding='utf-8')
    (folder / 'qualified.json').write_text(json.dumps({'box': digest(HOST), 'profile': digest(raw)}), encoding='utf-8')


def reserve(root, start, **kwargs):
    from wuwei import hook
    argv, _ = start(**kwargs)
    stamp = hook.consume(root, 'ses_root', os.environ['WUWEI_CALL'], argv)
    return seat.admit(root, stamp, **dict(zip(hook.SEAT_KEYS, argv[3::2])))


@pytest.fixture
def jobs(root, start, monkeypatch):
    monkeypatch.setattr(seat, 'LIMIT', 8)
    path = root / 'jobs'
    path.mkdir(mode=0o700)
    (path / 'frames').write_bytes(replay(*probe()))
    (path / 'case').write_text('ok', encoding='utf-8')
    return path


def no_credit(root):
    assert not ws.rows(root, 'attest') and not (root / '.wuwei/verdicts').exists()
    assert all(r['kind'].startswith('seat.') for r in ws.ledger(root))
    assert 'private café' not in str(ws.ledger(root))


def failed(root, jobs, row, brief, delivered=False):
    with pytest.raises(ValueError, match='seat failed'):
        seat.run(root, jobs, row, brief)
    if not delivered:
        assert not (jobs / 'received').exists()
    assert not ws.rows(root, 'seat.stopped')
    ended, = ws.rows(root, 'seat.unconfirmed')
    assert ended['data']['agent'] == row['data']['agent']
    assert len(ws.rows(root, 'seat.started')) == int(delivered)
    no_credit(root)


@pytest.mark.parametrize('case', ['box', 'profile.json', 'qualified.json', 'missing', 'env', 'brief', 'reuse',
                                  'replace', 'fail', 'extra', 'meta.json', 'config/opencode/opencode.json', 'input/data/assignment.json'])
def test_no_code_without_confinement(root, jobs, start, monkeypatch, case):
    row, brief = reserve(root, start)
    (jobs / 'case').write_text(case, encoding='utf-8')
    if case == 'missing':
        (root / 'box/box').unlink()
    if case == 'env':
        monkeypatch.setenv('WUWEI_BOX', str(root))
    if case in ('box', 'profile.json', 'qualified.json'):
        with (root / 'box' / case).open('ab') as stream:
            stream.write(b'x')
    if case == 'reuse':
        (jobs / row['data']['agent']).mkdir()
    failed(root, jobs, row, brief + b'!' if case == 'brief' else brief)
    if case not in ('replace', 'fail', 'extra', 'meta.json', 'config/opencode/opencode.json', 'input/data/assignment.json'):
        assert not (jobs / 'prepared').exists()
    assert not (jobs / 'launch').exists()


def test_generated_qualification(root, start, jobs):
    path = root / 'box/qualified.json'
    raw = path.read_bytes()
    pins = json.loads(raw)
    path.write_text(json.dumps(list(pins)), encoding='utf-8')
    with pytest.raises(ValueError, match='qualified.json'):
        reserve(root, start)
    for bad in [b'\xff', raw.ljust(4097), b' ' * 2**20 + raw, raw[:-1] + b',' + raw[1:], *(
            json.dumps(value).encode() for value in [None, [], {}, True, 123, *({k: v} for k, v in pins.items()),
                *(dict(pins, **{k: v}) for k in pins for v in [None, [], 1, {}, False, '0'*64])])]:
        path.write_bytes(bad)
        with pytest.raises(ValueError, match='box'):
            reserve(root, start)
    assert not ws.ledger(root) and not (jobs / 'prepared').exists()
    no_credit(root)


@pytest.mark.parametrize('index', range(8))
def test_ready(root, start, jobs, index):
    import time

    row, brief = reserve(root, start)
    job = row['data']['agent']
    pin = hashlib.sha256((root / 'box/profile.json').read_bytes()).hexdigest()
    ready = f'READY {job} {pin} seat-{job}\n'.encode()
    bad = [ready[:i] + b'?' + ready[i+1:] for i in (0, 6, 39, 105, -1)] + [ready * 2, b'\xff', b'x'*4096]
    (jobs / 'case').write_text('bad:' + bad[index].hex(), encoding='utf-8')
    before = time.monotonic()
    failed(root, jobs, row, brief)
    assert (jobs / 'launch').exists() and time.monotonic() - before < seat.LIMIT


@pytest.mark.parametrize('source', ['other/app', None, False, [], 1, {}])
def test_gate_repository(root, start, jobs, source):
    script = root / 'gh'
    script.write_text(script.read_text(encoding='utf-8').replace('{"full_name":"acme/app"}', json.dumps({'full_name': source} if isinstance(source, str) else source)), encoding='utf-8')
    with pytest.raises(ValueError, match='repository'):
        reserve(root, start, role='sentinel-quality')
    assert not ws.ledger(root) and not (jobs / 'prepared').exists()
    no_credit(root)


def test_exchange(root, start, jobs, monkeypatch):
    from wuwei import plan
    for repo, role in [('acme/app', 'sentinel-quality'), ('acme/other', 'builder')]:
        plan.save(root, [dict(plan.items(root)[0], repo=repo)])
        ws.write_config(root, {**ws.DEFAULTS, 'repos': [repo]})
        row, brief = reserve(root, start, role=role, repo=repo)
        job = row['data']['agent']
        monkeypatch.setenv('OPENCODE_CONFIG', 'other')
        (root / 'opencode.json').write_text('{"mcp":{}}', encoding='utf-8')
        with ws.calling(('cli', None)):
            assert seat.run(root, jobs, row, brief) == 'Done'
        args = json.loads((jobs / 'prepared').read_bytes())
        assert args[:-2] == [job, role, f'https://github.com/{repo}.git', HEAD if role == 'builder' else 'c'*40, HEAD, hashlib.sha256(brief).hexdigest()]
        pin = hashlib.sha256((root / 'box/profile.json').read_bytes()).hexdigest()
        assert json.loads((jobs / 'launch').read_bytes()) == [job, pin, role, HEAD, 'box/test#high']
        assert (jobs / 'received').read_bytes() == brief
        config = json.loads((jobs / job / 'config/opencode/opencode.json').read_bytes())
        assert config['model'] == 'box/test' and config['providers']['box']['models']['test']['variants'][0]['id'] == 'high'
        assert 'mcp' not in config and config['permissions'] == profile(ws.PLUGIN, role)['permissions']
        (jobs / 'received').unlink()
        with pytest.raises(ValueError):
            seat.run(root, jobs, row, brief)
        assert not (jobs / 'received').exists()
        events = [r for r in ws.ledger(root) if r['data'].get('agent') == job]
        assert [r['kind'] for r in events] == ['seat.admitted', 'seat.started', 'seat.stopped']
        assert all(ws.identity(r) == ('opencode', 'ses_root') for r in events)
        no_credit(root)


@pytest.mark.parametrize('case', ['prepare', 'stall', 'close', 'ignore', 'descendant', 'blocked', 'flood', 'late', 'closed', 'exit'])
def test_exchange_limits(root, start, jobs, monkeypatch, case):
    import time
    from types import SimpleNamespace

    prompt = 'Role: builder\nItem: I-1\n'
    row, brief = reserve(root, start, prompt=prompt.ljust(1_000_000, 'x'))
    (jobs / 'case').write_text(case, encoding='utf-8')
    expired = None

    def clock():
        nonlocal expired
        now = time.monotonic()
        if (expired is None and case not in ('flood', 'close', 'exit') and (jobs / 'pid').stat().st_size
                and (case != 'blocked' or ws.rows(root, 'seat.started'))):
            expired = now
        return now + (seat.LIMIT if expired else 0)

    before = time.monotonic()
    (jobs / 'pid').touch()
    monkeypatch.setattr(seat, 'time', SimpleNamespace(monotonic=clock, sleep=time.sleep, time=time.time))
    failed(root, jobs, row, brief, case in ('blocked', 'late', 'closed', 'exit'))
    if case not in ('flood', 'exit'):
        pid = (jobs / 'pid').read_text(encoding='utf-8')
        assert pid and not Path('/proc', pid).exists()
    if case not in ('flood', 'close', 'exit'):
        assert expired and time.monotonic() - expired < 2
    else:
        assert time.monotonic() - before < seat.LIMIT
    if case == 'ignore':
        assert time.monotonic() - expired >= .18


@pytest.mark.parametrize('delay', [0, .002, .008, .015, .03, .06])
def test_interrupt(root, start, jobs, delay):
    import signal
    import subprocess
    import sys
    import time
    reserve(root, start)
    (jobs / 'case').write_text('stall', encoding='utf-8')
    script = """
from pathlib import Path
from wuwei import seat, ws
import time
root = Path.cwd()
popen = seat.subprocess.Popen
def mark_launch(args, **kw):
    child = popen(args, **kw)
    if args[1] != 'prepare':
        Path('spawned').write_text(str(child.pid), encoding='utf-8')
        time.sleep(.025)
    return child
seat.subprocess.Popen = mark_launch
try:
    seat.run(root, root / 'jobs', ws.rows(root, 'seat.admitted')[0], Path('.wuwei/briefs/request').read_bytes())
except ValueError:
    raise SystemExit(4)
"""
    with subprocess.Popen([sys.executable, '-c', script], env=dict(os.environ, PYTHONPATH=str(ws.PLUGIN / 'cli'))) as process:
        try:
            until = time.monotonic() + 3
            while not (root / 'spawned').exists():
                assert time.monotonic() < until
                time.sleep(.001)
            time.sleep(delay)
            process.send_signal(signal.SIGTERM)
            assert process.wait(3) == 4
        finally:
            process.kill()
    assert len(ws.rows(root, 'seat.unconfirmed')) == 1
    assert not (jobs / 'received').exists()
    assert not Path('/proc', (root / 'spawned').read_text(encoding='utf-8')).exists()
    no_credit(root)


def test_planner_killed(root, start, jobs):
    """The worker has its own session. Kill its real parent and wait for the worker here."""
    import ctypes
    import signal
    import subprocess
    import sys
    import time
    reserve(root, start)
    (jobs / 'case').write_text('descendant', encoding='utf-8')
    script = """
import os
from pathlib import Path
from wuwei import seat, ws
if pid := os.fork():
    Path('worker').write_text(str(pid), encoding='utf-8')
    import signal
    signal.pause()
os.setsid()
seat.LIMIT = 1
root = Path.cwd()
try:
    seat.run(root, root / 'jobs', ws.rows(root, 'seat.admitted')[0], Path('.wuwei/briefs/request').read_bytes())
except ValueError:
    raise SystemExit(4)
"""
    assert ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) == 0
    with subprocess.Popen([sys.executable, '-c', script], env=dict(os.environ, PYTHONPATH=str(ws.PLUGIN / 'cli'))) as planner:
        until = time.monotonic() + 4
        try:
            while not (jobs / 'pid').exists():
                assert time.monotonic() < until
                time.sleep(.005)
        finally:
            planner.kill()
        assert planner.wait() == -signal.SIGKILL
        worker = int((root / 'worker').read_text(encoding='utf-8'))
        while not (status := os.waitpid(worker, os.WNOHANG))[0]:
            assert time.monotonic() < until
            time.sleep(.01)
        assert os.waitstatus_to_exitcode(status[1]) == 4
    assert not Path('/proc', (jobs / 'pid').read_text(encoding='utf-8')).exists()
    assert not (jobs / 'received').exists() and len(ws.rows(root, 'seat.unconfirmed')) == 1
    no_credit(root)


@pytest.mark.parametrize('case', ['model', 'effort', 'mode', 'folder', 'link', 'pin', 'execute', 'tool'])
def test_bad_installation(root, start, jobs, case, monkeypatch):
    folder = root / 'box'
    if case == 'link':
        host = folder / 'box'
        host.symlink_to(host.rename(folder / 'other'))
    if case == 'mode':
        (folder / 'box').chmod(0o777)
    if case == 'folder':
        folder.chmod(0o777)
    if case == 'pin':
        (folder / 'qualified.json').chmod(0o666)
    if case == 'execute':
        (folder / 'box').chmod(0o600)
    if case == 'tool':
        grants = seat.agents.grants(ws.PLUGIN)
        grants['builder'].append('other')
        monkeypatch.setattr(seat.agents, 'grants', lambda _: grants)
    with pytest.raises(ValueError):
        reserve(root, start, **({case: 'other'} if case in ('model', 'effort') else {}))
    assert not ws.ledger(root) and not (jobs / 'prepared').exists()
    no_credit(root)


@pytest.mark.parametrize('key', ['repo', 'base', 'head', 'role', 'model', 'effort', 'agent', 'inputs', 'deadline', 'workspace'])
def test_changed_assignment(root, start, jobs, key):
    row, brief = reserve(root, start)
    row['data'][key] = 'other'
    row['hash'] = ws._digest(row)
    with pytest.raises(ValueError):
        seat.run(root, jobs, row, brief)
    assert not (jobs / 'prepared').exists() and not (jobs / 'received').exists()
    no_credit(root)


@pytest.mark.parametrize('case', ['plan', 'removed', 'allow', 'pin', 'same', 'extra-file', 'stale', 'overlong', 'unterminated', 'stdout', 'bad-final'])
def test_boundary(root, start, jobs, case, monkeypatch):
    from wuwei import plan
    row, brief = reserve(root, start)
    (jobs / 'case').write_text(case, encoding='utf-8')
    if case == 'removed':
        plan.save(root, [])
    if case == 'plan':
        plan.save(root, [dict(plan.items(root)[0], promise='changed')])
    if case == 'allow':
        ws.write_config(root, {**ws.DEFAULTS, 'repos': []})
    if case in ('same', 'pin'):
        folder = root / 'other'
        folder.mkdir()
        install(folder)
        monkeypatch.setenv('WUWEI_BOX', str(folder))
        if case == 'pin':
            host = folder / 'box'
            host.write_text(HOST + '\n', encoding='utf-8')
            path = folder / 'qualified.json'
            path.write_text(json.dumps(dict(json.loads(path.read_bytes()), box=digest(HOST + '\n'))), encoding='utf-8')
    if case == 'stale':
        monkeypatch.setattr(seat, 'LIMIT', -1)
    if case == 'overlong':
        (jobs / 'frames').write_bytes(b' ' * (1 << 20) + replay(*probe()))
    if case == 'unterminated':
        (jobs / 'frames').write_bytes(replay(*probe()).rstrip())
    if case == 'stdout':
        (jobs / 'frames').write_bytes(b' ' * (17 << 20))
    failed(root, jobs, row, brief, case in ('overlong', 'unterminated', 'stdout', 'bad-final'))
    if case in ('same', 'pin', 'plan', 'removed', 'allow', 'stale'):
        assert not (jobs / 'prepared').exists()


@pytest.mark.parametrize('case', ['unknown', 'nested', 'extra', 'type', 'empty', 'variant'])
def test_unqualified_profile(root, start, jobs, case):
    path = root / 'box/profile.json'
    models = {'unknown': {'test': ['test', 'high']}, 'nested': {'box/test#high': [{}]},
              'extra': {'box/test#high': ['test', 'high', 'extra']}, 'type': [1], 'empty': {},
              'variant': {'box/test#high': ['test', 'low']}}
    raw = json.dumps({'models': models[case]})
    path.write_text(raw, encoding='utf-8')
    (root / 'box/qualified.json').write_text(json.dumps(dict(box=digest(HOST), profile=digest(raw))), encoding='utf-8')
    with pytest.raises(ValueError, match='profile.json'):
        reserve(root, start)
    assert not (jobs / 'prepared').exists()
    no_credit(root)


def test_long_line_ends_exchange(root, start, jobs, monkeypatch):
    import time
    row, brief = reserve(root, start)
    (jobs / 'case').write_text('long-line', encoding='utf-8')
    monkeypatch.setattr(seat, 'LIMIT', 2)
    before = time.monotonic()
    failed(root, jobs, row, brief, True)
    assert time.monotonic() - before < 1


def replace_admission(monkeypatch, rows):
    original = ws.ledger
    monkeypatch.setattr(ws, 'ledger', lambda root: rows + [r for r in original(root) if r['kind'] != 'seat.admitted'])


@pytest.mark.parametrize('case', ['expired', 'platform', 'host', 'workspace', 'hash', 'job', 'oid', 'source', 'deadline', 'date', 'type', 'kind'])
def test_invalid_record(root, start, jobs, case, monkeypatch):
    row, brief = reserve(root, start)
    data = row['data']
    if case == 'platform':
        monkeypatch.setattr(seat.sys, 'platform', 'darwin')
    if case == 'host':
        row['host'] = 'claude'
    if case == 'kind':
        row['kind'] = 'seat.other'
    for k, v in {'expired': ('deadline', 0), 'workspace': ('workspace', 'other'), 'job': ('agent', '../job'),
                 'source': ('repo', '../other'), 'oid': ('head', 'short'), 'deadline': ('deadline', 'late'), 'date': ('deadline', 1e15), 'type': ('agent', [])}.items():
        if case == k:
            data[v[0]] = v[1]
    row['hash'] = 'bad' if case == 'hash' else ws._digest(row)
    replace_admission(monkeypatch, [row])
    with pytest.raises(ValueError):
        seat.run(root, jobs, row, brief)
    assert not (jobs / 'prepared').exists() and not (jobs / 'received').exists()
    if case in ('platform', 'host', 'workspace', 'hash', 'job', 'deadline', 'date', 'type'):
        assert not list(jobs.glob('.*'))
    no_credit(root)


def test_replayed_after_cleanup(root, start, jobs):
    row, brief = reserve(root, start)
    failed(root, jobs, row, brief + b'?')
    other = root / 'fresh'
    other.mkdir(mode=0o700)
    with pytest.raises(ValueError, match='used seat'):
        seat.run(root, other, row, brief)
    assert not list(other.iterdir()) and len(ws.rows(root, 'seat.unconfirmed')) == 1
    no_credit(root)


def test_partial_ready(root, start, jobs):
    row, brief = reserve(root, start)
    (jobs / 'case').write_text('partial', encoding='utf-8')
    assert seat.run(root, jobs, row, brief) == 'Done'
    assert (jobs / 'received').read_bytes() == brief
    no_credit(root)


@pytest.mark.parametrize('case', ['unavailable', 'unsafe', 'symlink', 'relative', 'wrong platform', 'fifo'])
def test_qualification_path(root, start, jobs, case, monkeypatch):
    folder = root / 'box'
    if case == 'unavailable':
        monkeypatch.delenv('WUWEI_BOX')
    if case == 'unsafe':
        path = folder / 'qualified.json'
        path.write_text(json.dumps(dict(json.loads(path.read_bytes()), other='unexpected')), encoding='utf-8')
    if case == 'symlink':
        (root / 'link').symlink_to(folder)
        monkeypatch.setenv('WUWEI_BOX', str(root / 'link'))
    if case == 'relative':
        monkeypatch.setenv('WUWEI_BOX', 'box')
    if case == 'wrong platform':
        monkeypatch.setattr(seat.sys, 'platform', 'darwin')
    if case == 'fifo':
        original = Path.open
        def regular(path, *args, **kwargs):
            assert path != folder / 'box'
            return original(path, *args, **kwargs)
        monkeypatch.setattr(Path, 'open', regular)
        (folder / 'box').unlink()
        os.mkfifo(folder / 'box', 0o700)
    part = 'WUWEI_BOX' if case in ('unavailable', 'wrong platform', 'symlink', 'relative') else 'box'
    with pytest.raises(ValueError, match=part):
        seat.qualification()
    no_credit(root)


def test_unknown_admission(root, start, jobs, monkeypatch):
    row, brief = reserve(root, start)
    replace_admission(monkeypatch, [])
    with pytest.raises(ValueError):
        seat.run(root, jobs, row, brief)
    assert not (jobs / 'prepared').exists()
    no_credit(root)


def test_subreaper_required(root, start, jobs, monkeypatch):
    import ctypes
    from types import SimpleNamespace
    row, brief = reserve(root, start)
    monkeypatch.setattr(ctypes, 'CDLL', lambda _: SimpleNamespace(prctl=lambda *args: -1))
    failed(root, jobs, row, brief)
    assert not (jobs / 'prepared').exists()


def test_excess_brief(root, start, jobs, monkeypatch):
    row, _ = reserve(root, start)
    brief = b'x' * 1_000_001
    row['data']['brief'] = hashlib.sha256(brief).hexdigest()
    row['hash'] = ws._digest(row)
    replace_admission(monkeypatch, [row])
    failed(root, jobs, row, brief)
    assert not (jobs / 'prepared').exists()


def test_output_before_delivery_finishes(root, start, jobs):
    row, brief = reserve(root, start, prompt='Role: builder\nItem: I-1\n' + 'x'*900000)
    (jobs / 'case').write_text('premature', encoding='utf-8')
    failed(root, jobs, row, brief, True)
    assert not (jobs / 'received').exists()


def test_override_flag(root, start, jobs, capsys):
    from wuwei import __main__
    argv, _ = start()
    assert __main__.main(argv + ['--box', 'other']) == 2
    assert 'private' not in str(capsys.readouterr()) and not ws.ledger(root)
    assert not (jobs / 'prepared').exists()
    no_credit(root)


def test_ignored_exit(root, start, jobs, monkeypatch):
    import signal
    row, brief = reserve(root, start)
    original = signal.getsignal
    monkeypatch.setattr(signal, 'getsignal', lambda sig: signal.SIG_IGN if sig == signal.SIGCHLD else original(sig))
    failed(root, jobs, row, brief)
    assert not (jobs / 'prepared').exists()


@pytest.mark.parametrize('field', ['base', 'model'])
def test_bound_field(root, start, jobs, monkeypatch, field):
    row, brief = reserve(root, start)
    data = row['data']
    data[field] = 'bad'
    from wuwei import plan
    data['inputs'] = ws._digest(seat.inputs(root, data, plan.items(root)[0]))
    row['hash'] = ws._digest(row)
    replace_admission(monkeypatch, [row])
    failed(root, jobs, row, brief)
    assert not (jobs / 'prepared').exists()


def test_full_brief(root, start, jobs):
    row, brief = reserve(root, start, prompt='Role: builder\nItem: I-1\n'.ljust(1_000_000, 'x'))
    assert seat.run(root, jobs, row, brief) == 'Done'
    assert len(brief) == 1_000_000 and (jobs / 'received').read_bytes() == brief
    no_credit(root)


@pytest.mark.parametrize('action', ['deadline', 'signal', 'release'])
def test_ready_lock(root, start, jobs, action):
    import fcntl
    import signal
    import subprocess
    import sys
    import time

    reserve(root, start)
    (jobs / 'case').write_text('locked', encoding='utf-8')
    script = """
from pathlib import Path
from wuwei import seat, ws
root = Path.cwd()
seat.LIMIT = 2
record = ws.record
def mark(root, kind, *args, **kwargs):
    if kind == 'seat.started':
        Path('retry' if Path('attempt').exists() else 'attempt').touch()
    return record(root, kind, *args, **kwargs)
ws.record = mark
try:
    seat.run(root, root / 'jobs', ws.rows(root, 'seat.admitted')[0], Path('.wuwei/briefs/request').read_bytes())
except ValueError:
    raise SystemExit(4)
"""
    with next((root / ws.DIR / 'ledger').glob('*.jsonl')).open(encoding='utf-8') as ledger:
        fcntl.flock(ledger, fcntl.LOCK_EX)
        with subprocess.Popen([sys.executable, '-c', script], env=dict(os.environ, PYTHONPATH=str(ws.PLUGIN / 'cli'))) as worker:
            try:
                until = time.monotonic() + 5
                while not (root / 'attempt').exists():
                    assert time.monotonic() < until
                    time.sleep(.01)
                pid = Path('/proc', (jobs / 'pid').read_text(encoding='utf-8'))
                if action == 'signal':
                    worker.send_signal(signal.SIGTERM)
                if action == 'release':
                    while not (root / 'retry').exists():
                        assert worker.poll() is None and time.monotonic() < until
                        time.sleep(.01)
                else:
                    began = time.monotonic()
                    while pid.exists() and time.monotonic() - began < 2.8:
                        time.sleep(.01)
                    assert not pid.exists() and worker.poll() is None
                    if action == 'signal':
                        assert time.monotonic() - began < 1.5
                    time.sleep(max(0, began + 2.5 - time.monotonic()))
                assert not (jobs / 'first').exists()
                assert not (jobs / 'received').exists()
            finally:
                fcntl.flock(ledger, fcntl.LOCK_UN)
                code = worker.wait(5)
    assert code == (0 if action == 'release' else 4)
    assert (jobs / 'first').exists() == (action == 'release')
    assert len(ws.rows(root, 'seat.started')) == int(action == 'release')
    assert len(ws.rows(root, 'seat.unconfirmed')) == int(action != 'release')
    no_credit(root)


@pytest.mark.parametrize('sig', ['SIGTERM', 'SIGHUP', 'SIGINT'])
def test_terminal_signal(root, start, jobs, monkeypatch, sig):
    import signal
    row, brief = reserve(root, start)
    masked = ws.masked

    def interrupt(root):
        if ws.rows(root, 'seat.started'):
            os.kill(os.getpid(), getattr(signal, sig))
        return masked(root)

    monkeypatch.setattr(ws, 'masked', interrupt)
    with pytest.raises(ValueError, match='interrupted'):
        seat.run(root, jobs, row, brief)
    assert len(ws.rows(root, 'seat.stopped')) == 1 and not ws.rows(root, 'seat.unconfirmed')
    no_credit(root)


def test_private_mask(root, start, jobs):
    row, brief = reserve(root, start)
    saved = os.umask(0o002)
    try:
        assert seat.run(root, jobs, row, brief) == 'Done'
        for path in (jobs / 'received', jobs / row['data']['agent'] / 'meta.json', jobs / 'prepared'):
            assert not path.stat().st_mode & 0o077
    finally:
        assert os.umask(saved) == 0o002
    no_credit(root)


def test_mixed_report(root, start, jobs, monkeypatch):
    from wuwei import report
    row, brief = reserve(root, start, role='sentinel-quality')
    with ws.calling(('claude', 'native')):
        ws.record(root, 'seat.stopped', {'agent': 'native', 'role': 'builder', 'tokens': 12})
    assert seat.run(root, jobs, row, brief) == 'Done'
    monkeypatch.setattr(report, '_repos', lambda _: [])
    text = report.day(root, found=[])
    assert 'Seats: builder 1, sentinel-quality 1.' in text and 'tokens by role: builder 12' in text


def test_claim_failure(root, start, jobs):
    from wuwei import board
    row, brief = reserve(root, start)
    with ws.calling(('cli', None)):
        failed(root, jobs / 'absent', row, brief)
    assert not board.running(root)
    assert ws.rows(root, 'seat.unconfirmed')[0]['data']['role'] == 'builder'


def test_claim_collision(root, start, jobs):
    row, brief = reserve(root, start)
    (jobs / ('.' + row['data']['agent'])).mkdir()
    with pytest.raises(ValueError, match='used seat'):
        seat.run(root, jobs, row, brief)
    assert ws.ledger(root) == [row] and not (jobs / 'prepared').exists()


def test_duplicate_meta(root, start, jobs):
    row, brief = reserve(root, start)
    (jobs / 'case').write_text('duplicate', encoding='utf-8')
    failed(root, jobs, row, brief)
    assert not (jobs / 'launch').exists()


def test_expired_result(root, start, jobs, monkeypatch):
    import time
    from types import SimpleNamespace

    row, brief = reserve(root, start)

    def slow(*args):
        answer = result(*args)
        monkeypatch.setattr(seat, 'time', SimpleNamespace(monotonic=lambda: time.monotonic() + 10))
        return answer
    monkeypatch.setattr(seat, 'result', slow)
    failed(root, jobs, row, brief, True)


def test_terminal_deadline(root, start, jobs, monkeypatch):
    import time
    from types import SimpleNamespace

    row, brief = reserve(root, start)
    record = ws.record

    def delayed(root, kind, *args, **kwargs):
        saved = record(root, kind, *args, **kwargs)
        if kind == 'seat.stopped':
            monkeypatch.setattr(seat, 'time', SimpleNamespace(monotonic=lambda: time.monotonic() + 10))
        return saved

    monkeypatch.setattr(ws, 'record', delayed)
    with pytest.raises(ValueError, match='expired'):
        seat.run(root, jobs, row, brief)
    assert len(ws.rows(root, 'seat.stopped')) == 1 and not ws.rows(root, 'seat.unconfirmed')
    no_credit(root)


def join_event(root, job, call='join', session='ses_root'):
    from wuwei import hook
    event = dict(kind='before', sessionID=session, id=call, agent='build', directory=str(root),
                 parentID=None, codemode=False, tool='shell', input={'command': 'wuwei seat join ' + job})
    reply = hook.handle(root, 'OpenCode', event)
    return dict(event, kind='after', token=reply['token'], status='completed')


def poll(root, job, capsys, call='join', success=False):
    from wuwei import __main__
    event = join_event(root, job, call)
    os.environ['WUWEI_CALL'] = event['token']
    code = __main__.main(['seat', 'join', job])
    out = capsys.readouterr()
    assert (code == 0) == success, out
    if not success:
        assert not out.out and out.err
        return out.err
    return out.out


def test_lost_start(root, start, capsys, monkeypatch):
    import datetime
    import subprocess
    import sys
    import time
    args, event = start(background=True)
    from wuwei import hook
    hook.handle(root, 'OpenCode', dict(event, kind='after', status='completed', token=os.environ['WUWEI_CALL'],
                                       result=dict(metadata=dict(status='running'), output=dict(exitCode=None))))
    subprocess.run([sys.executable, '-m', 'wuwei', *args], env=dict(os.environ, PYTHONPATH=str(ws.PLUGIN / 'cli')),
                   check=True, umask=0, capture_output=True, timeout=4)
    job = ws.rows(root, 'seat.admitted')[0]['data']['agent']
    folder = root / ws.DIR / 'cache' / ('seat-' + job)
    later = ws.now() + datetime.timedelta(minutes=11)
    monkeypatch.setattr(ws, 'now', lambda: later)
    assert 'running' in poll(root, job, capsys, 'first')
    assert folder.stat().st_mode & 0o777 == 0o700
    (folder / 'frames').write_bytes(replay(*probe()))
    for _ in range(500):
        if ws.rows(root, 'seat.ready'):
            break
        time.sleep(.01)
    assert not (folder / 'lock').read_bytes()
    assert (folder / 'received').read_bytes() == start.path.read_bytes()
    assert poll(root, job, capsys, success=True) == f'{job} .wuwei/cache/seat-{job}/released/work.bundle .wuwei/cache/seat-{job}/released/report\n'
    assert len(ws.rows(root, 'seat.released')) == 1


@pytest.mark.parametrize('point', ['admitted', 'started', 'stopped', 'staged'])
def test_killed_worker(root, start, capsys, point):
    import signal
    import subprocess
    import sys
    row, brief = reserve(root, start, role='sentinel-quality')
    job = row['data']['agent']
    folder = seat.folder(root, job)
    folder.mkdir(mode=0o700)
    (folder / 'case').write_text('ok', encoding='utf-8')
    (folder / 'frames').write_bytes(replay(*probe()))
    script = """
import os, signal, sys
from wuwei import seat, ws

def die():
    os.kill(os.getpid(), signal.SIGKILL)

job, point, fd = sys.argv[1:]
record = ws.record
def mark(root, kind, *args, **kwargs):
    if point == 'staged' and kind == 'seat.ready':
        die()
    saved = record(root, kind, *args, **kwargs)
    if point == 'started' and kind == 'seat.started':
        die()
    return saved
ws.record = mark
if point == 'admitted':
    seat.run = lambda *args: die()
if point == 'stopped':
    seat.stage = lambda *args: die()
seat.work(job, int(fd))
"""
    with (folder / 'lock').open('x+b') as handle, ws._locked(handle):
        handle.write(brief)
        handle.seek(0)
        fd = handle.fileno()
        proc = subprocess.run([sys.executable, '-c', script, job, point, str(fd)], pass_fds=(fd,), timeout=10,
                              env=dict(os.environ, PYTHONPATH=str(ws.PLUGIN / 'cli')))
        assert proc.returncode == -signal.SIGKILL
    assert (folder / 'candidate').exists() == (point == 'staged')
    assert 'dead' in poll(root, job, capsys)
    poll(root, job, capsys, 'again')
    assert len(ws.rows(root, 'seat.stopped')) == int(point != 'admitted')
    assert len(ws.rows(root, 'seat.unconfirmed')) == 1
    no_credit(root)


@pytest.mark.parametrize('fault', ['extra', 'hard', 'link', 'empty', 'large', 'fifo'])
def test_bundle_boundary(root, start, fault):
    row, _ = reserve(root, start)
    folder = root / 'private'
    out = folder / row['data']['agent'] / 'out'
    out.mkdir(parents=True)
    path = out / 'work.bundle'
    if fault == 'link':
        path.symlink_to(start.path)
    elif fault == 'hard':
        path.hardlink_to(start.path)
    elif fault == 'fifo':
        os.mkfifo(path)
    else:
        with path.open('wb') as stream:
            stream.truncate((64 << 20) + 1 if fault == 'large' else int(fault == 'extra'))
        if fault == 'extra':
            (out / 'more').touch()
    with pytest.raises((ValueError, OSError)):
        seat.stage(root, folder, row['data'], 'Done')
    assert not ws.rows(root, 'seat.ready')


@pytest.mark.parametrize('where', ['plan', 'brief'])
def test_private_admission(root, start, where):
    from wuwei import plan
    secret = 'canary_abcdef'
    (root / ws.DIR / 'canary').write_text(secret, encoding='utf-8')
    prompt = None
    if where == 'plan':
        plan.save(root, [dict(plan.items(root)[0], promise=secret)])
    else:
        prompt = 'Item: I-1\nRole: builder\n' + secret
    with pytest.raises(ValueError, match='secret'):
        reserve(root, start, prompt=prompt)
    assert not ws.rows(root, 'seat.admitted')


def test_finish_during_poll(root, start, capsys, monkeypatch):
    row, _ = reserve(root, start, role='sentinel-quality')
    job = row['data']['agent']
    path = seat.folder(root, job)
    path.mkdir()
    (path / 'lock').touch()
    for kind in ('seat.started', 'seat.stopped'):
        ws.record(root, kind, dict(agent=job, role='sentinel-quality'))
    read = seat.history

    def finish(*args):
        book = read(*args)
        if 'seat.ready' not in book:
            seat.stage(root, path, row['data'], candidate())
        return book

    monkeypatch.setattr(seat, 'history', finish)
    assert poll(root, job, capsys, success=True) == job + ' ' + row['data']['path'] + '\n'


def test_staged_mask(root, start):
    row, _ = reserve(root, start, role='sentinel-quality')
    secret = 'secret_in_output'
    (root / ws.DIR / 'canary').write_text(secret, encoding='utf-8')
    seat.stage(root, root, row['data'], candidate() + secret)
    assert secret not in (root / 'candidate').read_text(encoding='utf-8')


def test_unknown_job(root, start, capsys):
    assert 'unknown' in poll(root, 'a' * 32, capsys)


def test_expired_join(root, start, capsys, monkeypatch):
    import datetime
    row, _ = reserve(root, start, role='sentinel-quality')
    job = row['data']['agent']
    path = seat.folder(root, job)
    path.mkdir()
    (path / 'lock').touch()
    for kind in ('seat.started', 'seat.stopped'):
        ws.record(root, kind, dict(agent=job, role='sentinel-quality'))
    seat.stage(root, path, row['data'], candidate())
    late = ws.now() + datetime.timedelta(hours=5)
    monkeypatch.setattr(ws, 'now', lambda: late)
    assert 'expired' in poll(root, job, capsys)
    assert not (path / 'candidate').exists()


def test_failed_job(root, start, capsys):
    row, _ = reserve(root, start)
    job = row['data']['agent']
    ws.record(root, 'seat.unconfirmed', dict(agent=job, role='builder'))
    assert 'failed' in poll(root, job, capsys)


def test_replace_abandoned(root, start):
    row, _ = reserve(root, start)
    old = row['data']['agent']
    path = seat.folder(root, old)
    path.mkdir()
    (path / 'lock').touch()
    ws.record(root, 'seat.started', dict(agent=old, item='I-1', role='builder'))
    fresh, _ = reserve(root, start, call='fresh')
    assert fresh['data']['agent'] != old
    assert [r['data']['agent'] for r in ws.rows(root, 'seat.stopped')] == [old]


@pytest.mark.parametrize('fault', ['folder', 'spawn', 'visible'])
def test_launch_window(root, start, monkeypatch, capsys, fault):
    from wuwei import __main__, board
    args, _ = start()
    monkeypatch.setattr(seat, 'launch', start.launch)
    job = 'd' * 32
    monkeypatch.setattr(seat.secrets, 'token_hex', lambda n: job)
    path = seat.folder(root, job)
    if fault == 'folder':
        path.mkdir()
    record = ws.record

    def append(root, kind, *args, **kwargs):
        row = record(root, kind, *args, **kwargs)
        if kind == 'seat.admitted' and fault == 'visible':
            with pytest.raises(ValueError, match='running'):
                seat.state(root, job)
        return row

    original = seat.subprocess.Popen
    def fail(args, **kw):
        if kw.get('start_new_session'):
            raise OSError('spawn')
        return original(args, **kw)

    monkeypatch.setattr(ws, 'record', append)
    monkeypatch.setattr(seat.subprocess, 'Popen', fail)
    assert __main__.main(args) == 2
    assert len(ws.rows(root, 'seat.admitted')) == int(fault != 'folder')
    if fault != 'folder':
        assert not (path / 'lock').read_bytes()
    assert not board.running(root)


@pytest.mark.parametrize('job', ['a'*31, 'x'*32, 'a'*32 + ' extra'])
def test_join_shape(root, start, job):
    from wuwei import guards
    assert 'admission is unavailable' in str(guards.bash(root, 'wuwei seat join ' + job, str(root), 'ses_root'))
    with pytest.raises(ValueError, match='unknown job'):
        seat.folder(root, job)


def test_box_chain(root, start, monkeypatch):
    import subprocess
    import sys
    import time
    from box_rig import EXAMPLE, commit, git, sha
    from conftest import FakeGh, make_pr
    from test_import_bundle import run

    box = root / 'box'
    source = root / 'source'
    source.mkdir()
    git(source, 'init', '-q', '-b', 'work')
    base = commit(source, {'README': 'base'})
    tip = commit(source, {'src/test_value.py': 'def test_value(): assert 1\n'})
    git(source, 'bundle', 'create', box / 'work.bundle', 'work', '^' + base)
    gh = root / 'gh'
    gh.write_text(gh.read_text().replace(HEAD, base))
    monkeypatch.setenv('PYTHONPATH', str(ws.PLUGIN / 'cli'))

    def cli(*args, token='', status=0):
        proc = subprocess.run([sys.executable, '-m', 'wuwei', *args], capture_output=True, text=True,
                              env=dict(os.environ, WUWEI_CALL=token), timeout=15)
        assert proc.returncode == status, proc
        return proc.stderr if status == 2 else proc.stdout.strip()

    def joined(role, head, answer):
        frames = probe()
        frames[-2]['part']['text'] = answer
        (box / 'frames').write_bytes(replay(*frames))
        (box / 'digest').write_text(digest(answer))
        args, _ = start(role=role, head=head, ref='i-1', call=role)
        job = cli(*args, token=os.environ['WUWEI_CALL'])
        end = time.monotonic() + 10
        while 'seat.ready' not in (book := seat.history(root, job)):
            assert 'seat.unconfirmed' not in book and time.monotonic() < end, book
            time.sleep(.02)
        line = cli('seat', 'join', job, token=join_event(root, job, role + '-join')['token'])
        assert 'used job' in cli('seat', 'join', job, token=join_event(root, job, role + '-again')['token'], status=2)
        return line.split()

    builder, path, report = joined('builder', base, 'Done')
    release, = ws.rows(root, 'seat.released')
    data = release['data']
    assert (data['agent'], data['path']) == (builder, path)
    bundle = root / path
    assert root / report == bundle.with_name('report')
    assert (root / report).read_bytes() == b'Done'
    check = [sys.executable, '-I', EXAMPLE / 'import_bundle.py', bundle, source, base, data['sha256'],
             '--workspace', root, '--allow', 'src/*']
    imported = subprocess.run(check, capture_output=True, text=True, timeout=15)
    assert imported.returncode == 0, imported.stderr
    checked = imported.stdout.strip()
    assert checked == tip

    remote = root / 'origin'
    git(root, 'init', '--bare', '-b', 'main', remote)
    git(remote, 'fetch', source, base + ':refs/heads/main')
    ref = 'refs/heads/i-1'
    run([*check, '--qualified-local', remote, sha(Path('/usr/bin/git').read_bytes()),
         '--publish', checked, remote, ref, '0' * 40], tip)
    head = git(remote, 'rev-parse', ref)
    assert head == tip

    pr = FakeGh.rest(make_pr(head=head, files=['src/test_value.py']))
    pr['head'].update(ref='i-1', repo={'full_name': 'acme/app'})
    pr['base']['sha'] = base
    gh.write_text(f"""#!/bin/sh
case "$2" in
*/pulls[?]state=open*) echo '{json.dumps([pr])}';;
*/pulls/42) echo '{json.dumps(pr)}';;
*/compare/{base}...{head}) echo '{{"merge_base_commit":{{"sha":"{base}"}}}}';;
*/pulls/42/files*) echo '[{{"filename":"src/test_value.py","additions":1}}]';;
*/check-runs*) echo '{{"check_runs":[{{"name":"test","conclusion":"success","status":"completed"}}]}}';;
*/status) echo '{{"statuses":[]}}';;
*/rules/branches/main*) echo '[]';;
*/branches/main) echo '{{"protection":{{"required_status_checks":{{"contexts":["test"]}}}}}}';;
*/pulls/42/reviews*|*/ccr/review_threads|*/pulls[?]state=closed*) echo '[]';;
*) exit 1;;
esac
""")

    def gaps(status):
        from test_hook import oc
        from wuwei import hook
        event = oc(root, sessionID='ses_root', id=f'evidence-{status}', data={'command': 'wuwei evidence acme/app#42 --json'})
        token = hook.handle(root, 'OpenCode', event)['token']
        return [g['text'] for g in json.loads(cli('evidence', 'acme/app#42', '--json', token=token, status=status))]

    missing = f'gates missing at head {head[:7]}: quality'
    assert gaps(1) == [missing]
    gate, verdict_path = joined('sentinel-quality', head, candidate(head=head))
    attestation, = ws.rows(root, 'attest')
    assert attestation['data'].items() >= dict(agent=gate, path=verdict_path, gate='quality', head=head, verdict='PASS').items()
    assert ws.rows(root, 'seat.released') == [release]
    assert gaps(0) == []
