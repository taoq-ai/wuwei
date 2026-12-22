"""The relay of the reference box: which requests leave the host, with which key and policy, and what is recorded."""
import json
import os
import re
import socket
import threading
from pathlib import Path

import pytest

import box_rig
from box_rig import KEY, MODEL, events, linux, model, provider, sha  # noqa: F401

pytestmark = linux
RECORDED = json.loads((Path(__file__).parent / 'fixtures/box/request.json').read_text())  # OpenCode v2.6.6 through the relay, /tmp written as TMP


@pytest.fixture
def relay(tmp_path, model, monkeypatch):
    """The relay of box alone on its socket, as the launcher starts it. Returns send(body) -> (status, answer)."""
    monkeypatch.setenv('SSL_CERT_FILE', str(model.cert))
    model.scripts, model.requests, model.status, model.raw = {}, [], 200, None
    box = box_rig.load('box')
    (tmp_path / 'relay').mkdir()
    cfg = {'endpoint': model.endpoint, 'models': {MODEL: ['lab/scripted', 'high'], 'plain': ['lab/scripted', None]},
           'policy': {'provider': provider(), 'plugins': [{'id': 'web', 'enabled': False}]}}
    servers = []

    def start(setting=MODEL):
        (tmp_path / 'relay/model').unlink(missing_ok=True)
        server = box.relay(tmp_path, cfg, setting, KEY)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)

    def send(body, path='/v1/chat/completions', method='POST', headers='', raw=None, short=0):
        body = raw if raw is not None else json.dumps(body).encode()
        client = socket.socket(socket.AF_UNIX)
        client.settimeout(20)
        here = os.open(tmp_path / 'relay', os.O_RDONLY)
        client.connect(f'/proc/self/fd/{here}/model')
        os.close(here)
        length = '' if 'Transfer-Encoding' in headers or 'Content-Length' in headers else f'Content-Length: {len(body) + short}\r\n'
        client.sendall(f'{method} {path} HTTP/1.1\r\nHost: x\r\n{length}{headers}\r\n'.encode() + body)
        client.shutdown(socket.SHUT_WR)
        answer = b''
        while piece := client.recv(65536):
            answer += piece
        head, _, rest = answer.partition(b'\r\n\r\n')
        return int(head.split()[1]) if head else 0, rest
    start()
    send.start, send.root, send.model, send.cfg = start, tmp_path, model, cfg
    yield send
    for server in servers:
        server.shutdown()
        server.server_close()


def final(relay):
    path = relay.root / 'final'
    return path.read_text() if path.exists() else None


def test_the_recorded_client_request_passes_with_the_policy_added(relay):
    """Every field OpenCode sends is on the list, max_completion_tokens too, and reaches the provider unchanged."""
    assert RECORDED['max_completion_tokens'] == 8000 and 'max_tokens' not in RECORDED and RECORDED['reasoning_effort'] == 'high'
    status, answer = relay(RECORDED)
    assert status == 200 and answer.endswith(b'data: [DONE]\n\n') and b'OPENROUTER PROCESSING' in answer
    [sent] = relay.model.requests
    assert sent['body'] == {**RECORDED, **relay.cfg['policy']} and sent['path'] == '/api/v1/chat/completions'
    assert {k.lower(): v for k, v in sent['headers'].items() if k.lower() not in ('host', 'content-length', 'accept-encoding')} == {
        'authorization': 'Bearer ' + KEY, 'content-type': 'application/json', 'x-openrouter-metadata': 'enabled'}


FIELD = {'plugins': [{'id': 'web'}], 'models': ['lab/other'], 'provider': {'only': ['other']}, 'route': 'fallback', 'reasoning': {'effort': 'low'},
         'service_tier': 'priority', 'session_id': 'x', 'user': 'x', 'n': 2, 'web_search_options': {}, 'usage': {'include': True}}
URL = [{'type': 'text', 'text': 'see'}, {'type': 'image_url', 'image_url': {'url': 'https://example.com/?leak'}}]


@pytest.mark.parametrize('change', [{k: v} for k, v in FIELD.items()] + [
    {'model': 'lab/other'}, {'model': 'lab/scripted:online'}, {'model': None}, {'model': ['lab/scripted']},
    {'stream': False}, {'stream': 1}, {'stream': None}, {'reasoning_effort': 'low'}, {'reasoning_effort': None},
    {'tools': [{'type': 'openrouter:web_search'}]}, {'tools': [{'type': 'web_search', 'function': {}}]},
    {'tools': RECORDED['tools'] + [{'type': 'function', 'function': {'name': 'f'}, 'server': True}]},
    {'tool_choice': {'type': 'web_search'}}, {'messages': [{'role': 'user', 'content': URL}]},
    {'messages': [{'role': 'system', 'content': '', 'configuration_update': {'reasoning': {'effort': 'low'}}}]}], ids=lambda c: json.dumps(c)[:60])
def test_anything_beyond_the_pinned_route_is_refused(relay, change, capfd):
    assert relay({k: v for k, v in {**RECORDED, **change}.items() if v is not None or k == 'reasoning_effort'})[0] == 403
    assert not relay.model.requests and re.fullmatch(r'relay: refused, [a-z ]+\n', capfd.readouterr().err)
    assert relay(RECORDED)[0] == 200  # control


@pytest.mark.parametrize('raw', [b'', b'{', b'[]', b'null', b'1', b'"x"', b'\xff', b'{"model": "lab/scripted"}', b'[' * 100000,
                                 json.dumps({**RECORDED, 'messages': 1}).encode(), json.dumps({**RECORDED, 'messages': ['x']}).encode(),
                                 json.dumps({**RECORDED, 'messages': [{'role': 'user', 'content': [1]}]}).encode(),
                                 json.dumps({**RECORDED, 'tools': [1]}).encode(), json.dumps({**RECORDED, 'tools': 1}).encode()], ids=lambda r: r[:30])
def test_malformed_requests_get_an_answer_and_go_nowhere(relay, raw):
    assert relay(None, raw=raw)[0] in (400, 403) and not relay.model.requests
    assert relay(RECORDED)[0] == 200


def test_a_repeated_field_is_judged_and_sent_as_one_value(relay):
    text = json.dumps(RECORDED)
    assert relay(None, raw=(text[:-1] + ', "model": "lab/other"}').encode())[0] == 403
    assert relay(None, raw=('{"model": "lab/other", ' + text[1:]).encode())[0] == 200
    assert relay.model.requests[0]['body']['model'] == 'lab/scripted'


@pytest.mark.parametrize('request_, status', [
    ({'path': '/v1/models'}, 400), ({'path': '/v1/chat/completions?x=1'}, 400), ({'path': 'https://example.com/v1/chat/completions'}, 400),
    ({'path': '//v1/chat/completions'}, 400), ({'method': 'GET'}, 501), ({'method': 'PUT'}, 501), ({'method': 'CONNECT'}, 501),
    ({'headers': 'Transfer-Encoding: chunked\r\n'}, 400), ({'headers': 'Content-Length: 10000000\r\n'}, 400),
    ({'headers': 'Content-Length: -1\r\n'}, 400), ({'headers': 'Content-Length: x\r\n'}, 400)], ids=str)
def test_only_one_path_method_and_framing(relay, request_, status):
    assert relay({}, raw=b'', **request_)[0] == status and not relay.model.requests


def test_a_body_shorter_than_announced_is_refused(relay):
    assert relay(RECORDED, short=20)[0] == 400 and not relay.model.requests


def test_headers_from_the_box_go_no_further(relay):
    assert relay(RECORDED, headers='Authorization: Bearer mine\r\nHTTP-Referer: x\r\nX-Session-Id: y\r\n')[0] == 200
    assert not {'mine', 'x', 'y'} & {v.removeprefix('Bearer ') for v in relay.model.requests[0]['headers'].values()}


def test_a_model_without_effort_must_not_send_one(relay):
    relay.start('plain')
    assert relay(RECORDED)[0] == 403
    assert relay({k: v for k, v in RECORDED.items() if k != 'reasoning_effort'})[0] == 200


@pytest.mark.parametrize('status', [301, 302, 307, 401, 402, 404, 429, 500])
def test_an_upstream_refusal_or_redirect_is_not_followed_or_shown(relay, status, capfd):
    relay.model.status = status
    got, answer = relay(RECORDED)
    assert got == 502 and b'elsewhere' not in answer and len(relay.model.requests) == 1 and final(relay) is None
    assert capfd.readouterr().err == 'relay: refused, upstream answered %d\n' % status


def test_the_certificate_is_checked(relay, monkeypatch):
    monkeypatch.delenv('SSL_CERT_FILE')
    assert relay(RECORDED)[0] == 0 and not relay.model.requests


def test_the_digest_is_of_the_exact_text_of_the_last_stop(relay):
    for pieces, text in ((['one'], 'one'), (['\n two', ' \u00e9', '\ud83d', '\ude00', '', '\r\n\n'], '\n two \u00e9\U0001f600\r\n\n')):
        relay.model.raw = events(*({'content': piece} for piece in pieces))
        assert relay(RECORDED)[0] == 200 and final(relay) == sha(text.encode())
    before = final(relay)
    relay.model.raw = events({'content': 'cut'}, reason='length')
    assert relay(RECORDED)[0] == 200 and final(relay) == before
    relay.model.raw = events({'reasoning': 'hidden', 'content': 'three'}, {'content': None}, {})
    assert relay(RECORDED)[0] == 200 and final(relay) == sha(b'three')


@pytest.mark.parametrize('raw', [
    events({'content': 'x'}, reason='length'), events({'content': 'x'}, reason='tool_calls'), events({'content': 'x'}, reason='error'),
    events({'content': 'x'}).split(b'data: {"id": "gen-1", "object": "chat.completion.chunk", "created": 1, "model": "lab/scripted", "choices": [{"index": 0, "delta": {"content": ""')[0],
    b'', b'data: [DONE]\n\n', b'data: {"error": {"code": 502, "message": "x"}, "choices": []}\n\n', b'data: {broken\n\n' + events({'content': 'x'})])
def test_no_digest_without_a_complete_stop(relay, raw):
    relay.model.raw = raw
    relay(RECORDED)
    assert final(relay) is None


CALL = b'data: ' + json.dumps({'choices': [{'index': 0, 'delta': {'tool_calls': [{'index': 0, 'id': 'c', 'type': 'function', 'function': {
    'name': 'shell', 'arguments': '{}'}}]}, 'finish_reason': 'tool_calls'}]}).encode() + b'\n\n'


def test_the_last_chunk_of_a_stream_is_no_second_answer(relay):
    """OpenRouter repeats the finish in its usage chunk, with an empty delta. That chunk, the route and [DONE] pass."""
    relay.model.raw = events({'content': 'whole'})
    last = json.loads(relay.model.raw.split(b'data: ')[-2])
    assert last['choices'][0]['finish_reason'] == 'stop' and last['choices'][0]['delta']['content'] == '' and 'usage' in last
    status, answer = relay(RECORDED)
    assert status == 200 and answer.endswith(b'data: [DONE]\n\n') and b'"usage"' in answer and final(relay) == sha(b'whole')
    assert len(json.loads((relay.root / 'route').read_text())) == 1


def choices(*pairs):
    return b'data: ' + json.dumps({'choices': [{'index': at, 'delta': {'content': text}, 'finish_reason': 'stop'} for at, text in pairs]}).encode() + b'\n\n'


@pytest.mark.parametrize('raw', [choices((0, 'A'), (1, 'B')), choices((0, 'A')) + choices((1, 'B')), choices((1, 'B')), choices((0, 'A'), (0, 'B')),
                                 choices((0, 'A')) + choices((0, 'B')), choices((0, 'A')) + CALL,
                                 *(choices((0, 'A')) + choices((0, '')).replace(b'stop', end) for end in (b'length', b'error', b'tool_calls')),
                                 choices((0, 'A')) + b'data: {"error": {"code": 502}, "choices": []}\n\n'])
def test_an_answer_with_more_than_one_choice_or_end_has_no_digest(relay, raw, capfd):
    relay.model.raw = raw
    relay(RECORDED)
    assert final(relay) is None and capfd.readouterr().err == 'relay: answer cut, ValueError\n'
    relay.model.raw = choices((0, 'A'))  # control
    assert relay(RECORDED)[0] == 200 and final(relay) == sha(b'A')


@pytest.mark.parametrize('raw', [events({'content': 'the key is ' + KEY}), events({'content': KEY[:9]}, {'content': KEY[9:]}),
                                 b': ' + KEY.encode() + b'\n\n' + events({'content': 'x'}),
                                 b'data: {"choices": [{"delta": {"content": "' + ''.join('\\u%04x' % ord(c) for c in KEY).encode() + b'"}}]}\n\n'])
def test_a_reflected_key_never_reaches_the_box(relay, raw, capfd):
    relay.model.raw = raw
    status, answer = relay(RECORDED)
    text = ''.join(c['delta'].get('content') or '' for line in answer.splitlines() if line.startswith(b'data: {')
                   for c in json.loads(line[6:])['choices'])
    assert status == 200 and KEY.encode() not in answer and KEY not in text and final(relay) is None
    err = capfd.readouterr().err
    assert err == 'relay: answer cut, ValueError\n'


def test_every_answer_leaves_its_own_route_line_for_the_host(relay):
    relay(RECORDED)
    relay.model.raw = events({'content': 'x'}).replace(b'openrouter_metadata', b'other')
    relay(RECORDED)
    relay.model.raw = b'data: {broken\n\n'
    relay(RECORDED)
    relay.model.status = 500  # no answer, no line
    relay(RECORDED)
    rows = [json.loads(line) for line in (relay.root / 'route').read_text().splitlines()]
    assert [len(row) for row in rows] == [1, 0, 0]
    assert rows[0][0]['endpoints']['available'][0] == {'provider': 'Lab', 'model': 'lab/scripted', 'selected': True}
