import hashlib
import json
from pathlib import Path

import pytest
from wuwei import setup, ws
from wuwei.seat import profile, result

FIXTURES = Path(__file__).parent / 'fixtures' / 'opencode'


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def replay(*frames):
    return b''.join(json.dumps(frame).encode() + b'\n' for frame in frames)


def probe(name='probe'):
    return list(map(json.loads, (FIXTURES / f'{name}.jsonl').read_text().splitlines()))


DONE = digest('Done')
SINGLE = (FIXTURES / 'single.final').read_text()


def refused(data, host=DONE, code=0):
    with pytest.raises(ValueError, match='^invalid seat result$') as error:
        result(data, host, code)
    assert error.value.__suppress_context__


@pytest.mark.parametrize('name', ['plain', 'single', 'two', 'chain', 'early'])
def test_only_the_last_finished_answer_counts(name):
    data = (FIXTURES / f'{name}.jsonl').read_bytes()
    host = (FIXTURES / f'{name}.final').read_text()
    assert result(data, host, 0) == f'Verdict: PASS {name}'


def test_cut_at_earlier_stop_fails_the_host_digest():
    data = replay(*probe('chain')[:-3])
    assert result(data, digest('waiting again'), 0) == 'waiting again'
    refused(data, (FIXTURES / 'chain.final').read_text())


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
    refused(replay(*probe('chain')[:-1]), (FIXTURES / 'chain.final').read_text())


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


@pytest.mark.parametrize('tool', json.loads((FIXTURES / 'inventory.json').read_text()))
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
        assert (ws.PLUGIN / 'charters' / f'{role}.md').read_text().strip() in system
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
    grants = json.loads(path.read_text())
    if change == 'null':
        grants[role][0] = None
    elif change == 'object':
        grants[role] = dict.fromkeys(grants[role])
    elif change.startswith('+'):
        grants[role].append(change[1:])
    else:
        grants[role].remove(change)
    path.write_text(json.dumps(grants))
    with pytest.raises(ValueError):
        profile(plugin, role)


def test_installed_charter(tmp_path):
    plugin = setup.vendor(tmp_path) / 'wuwei'
    with (plugin / 'charters/builder.md').open('a') as charter:
        charter.write('\nExtra check.\n')
    assert 'Extra check.' in profile(plugin, 'builder')['agents']['builder']['system']


def test_native_charter_bytes():
    from wuwei import agents
    for role, tools in json.loads((ws.PLUGIN / 'agents/allowlist.json').read_text()).items():
        native = (ws.PLUGIN / 'agents' / f'{role}.md').read_bytes()
        assert agents.render(ws.PLUGIN, role, tools).encode() == native
        body = native.split(b'-->\n\n', 1)[1]
        assert agents.render_codex(ws.PLUGIN, role).encode().endswith(b"developer_instructions = '''\n" + body + b"'''\n")
        assert agents.charter(ws.PLUGIN, role).encode() == body
