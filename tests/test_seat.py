import hashlib
import json
from pathlib import Path

import pytest

from wuwei.seat import result

FIXTURES = Path(__file__).parent / 'fixtures' / 'opencode'


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def replay(*frames):
    return b''.join(json.dumps(frame).encode() + b'\n' for frame in frames)


def probe():
    return list(map(json.loads, (FIXTURES / 'probe.jsonl').read_text().splitlines()))


def turn(number):
    frames = probe()
    frames[1]['part']['state']['metadata']['metadata'] = json.loads((FIXTURES / 'running.json').read_text())
    frames[-2]['part']['text'] = 'Waiting'
    for frame in frames:
        part = frame['part']
        for key in ('id', 'messageID', 'partID'):
            if key in part:
                part[key] += str(number)
    return frames + [{'type': 'background_wait', 'sessionID': 's'}]


def refused(data, host=digest('Done'), code=0):
    with pytest.raises(ValueError, match='^invalid seat result$'):
        result(data, host, code)


@pytest.mark.parametrize('frames', [probe()[-3:], probe(), turn(1) + probe(), turn(1) + turn(2) + probe()])
def test_only_the_last_finished_answer_counts(frames):
    assert result(replay(*frames), digest('Done'), 0) == 'Done'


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


@pytest.mark.parametrize('host', [None, '', digest('Done') + '\n', digest('Waiting'), digest('Done').upper()])
def test_require_exact_host_digest(host):
    refused(replay(*turn(1), *probe()), host)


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
    turn(1), turn(1) + turn(2), turn(1)[:-1], turn(1) + probe()[:-1],
    [turn(1)[-1]] + probe(), probe()[:3] + [{'type': 'error', 'sessionID': 's'}] + probe()[3:],
])
def test_incomplete_or_out_of_order(frames):
    refused(replay(*frames), digest('Waiting' if frames and frames[-1]['type'] == 'background_wait' else 'Done'))


@pytest.mark.parametrize('index,path,value', [
    (0, 'error', 'provider'), (4, 'part.error', 'provider'), (4, 'part.id', ' '),
    (4, 'part.id', 1), (1, 'part.state.output', {}), (1, 'part.state.metadata.metadata.exit', -9),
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
@pytest.mark.parametrize('value', [None, 42, ' '])
def test_identifiers_must_be_strings(key, value):
    frames = probe()[-3:]
    for frame in frames:
        if key == 'sessionID':
            frame[key] = value
        frame['part'][key] = value
    refused(replay(*frames))


def test_wait_requires_same_session_and_new_stop():
    frames = turn(1)
    frames[-1]['sessionID'] = 'other'
    refused(replay(*frames, *probe()))
    refused(replay(*turn(1), *turn(2)[:-1]), digest('Waiting'))


def test_only_bytes_from_host():
    refused(bytearray(replay(*probe())))


def test_no_work_after_stop_without_wait():
    refused(replay(*probe()[-3:], *turn(1), *turn(2)[:-1][-3:]), digest('Waiting'))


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


def test_wait_only_after_a_stop_with_a_background_shell():
    frames = turn(1)
    refused(replay(*frames[:3], frames[-1], *probe()))
    refused(replay(*frames[3:], *probe()))
    frames[-1]['part'] = {}
    refused(replay(*frames, *probe()))


def test_running_shell_cannot_also_have_an_exit():
    frames = turn(1)
    frames[1]['part']['state']['metadata']['metadata']['exit'] = 0
    refused(replay(*frames, *probe()))


def test_tool_part_cannot_reuse_an_answer_id():
    frames = probe()
    frames[1]['part']['partID'] = frames[4]['part']['id']
    refused(replay(*frames))


def test_unpaired_surrogate_in_discarded_text():
    frames = turn(1)
    frames[4]['part']['text'] = chr(0xd800)
    refused(replay(*frames, *probe()))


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


@pytest.mark.parametrize('tool', ['bash', 'edit', 'mcp', 'skill', 'web', 'question', 'session', 'worktree', 'subagent'])
def test_unavailable_tools_cannot_complete(tool):
    frames = probe()
    frames[1]['part']['tool'] = tool
    refused(replay(*frames))
