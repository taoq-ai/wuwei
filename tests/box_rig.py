"""The rig of tests/test_box.py, tests/test_relay.py and tests/test_provider.py: the box module, a scripted TLS model
that speaks the OpenRouter routes the reference uses, and two source repositories. No real key, no provider."""
import hashlib
import importlib.machinery
import importlib.util
import json
import os
import re
import secrets
import shutil
import ssl
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/box'
IMAGE = os.environ.get('BOX_IMAGE', '')
KEY = 'SYNTHETIC-KEY-' + secrets.token_hex(8)
MODEL = 'box/lab/scripted#high'
linux = pytest.mark.skipif(sys.platform != 'linux' or not shutil.which('openssl'),
                           reason='the reference box is for Linux; its tests need openssl')
live_podman = pytest.mark.skipif(
    not (sys.platform == 'linux' and shutil.which('podman') and IMAGE),
    reason='needs rootless Podman and BOX_IMAGE, the digest reference of a local image built from examples/box/Containerfile')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(name):
    """box or qualify.py of the example as a module."""
    loader = importlib.machinery.SourceFileLoader('example_' + name.partition('.')[0], str(EXAMPLE / name))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # no __pycache__ beside a pinned file
    try:
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


def provider(only='lab'):
    return {'only': [only], 'allow_fallbacks': False, 'zdr': True, 'data_collection': 'deny'}


class Model:
    """A scripted provider. RUN:<name> in a user message plays scripts[name]: tool calls first, then the text pieces."""

    def __init__(self, folder):
        self.scripts, self.requests, self.status, self.raw, self.paths = {}, [], 200, None, []
        self.limit = {'limit': 5, 'limit_remaining': 4.5}
        self.cert = folder / 'cert.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=localhost',
                        '-addext', 'subjectAltName=DNS:localhost', '-keyout', folder / 'tls.key', '-out', self.cert],
                       check=True, capture_output=True)
        model = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, status, body, kind='application/json', **headers):
                self.send_response(status)
                self.send_header('Content-Type', kind)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                model.paths.append(self.path)
                if self.headers.get('Authorization') not in (None, 'Bearer ' + KEY):
                    return self.reply(401, b'{}')
                if self.path == '/api/v1/key':
                    return self.reply(200, json.dumps({'data': model.limit}).encode())
                return self.reply(200, json.dumps({'data': [
                    {'model_id': 'lab/scripted', 'tag': 'lab/fp8', 'provider_name': 'Lab', 'safety_retention': False}]}).encode())

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                model.requests.append({'path': self.path, 'headers': dict(self.headers), 'body': body})
                if self.headers.get('Authorization') != 'Bearer ' + KEY:
                    return self.reply(401, b'{}')
                if body['provider']['only'] != ['lab']:
                    return self.reply(404, b'{"error": {"code": 404, "message": "No allowed providers are available"}}')
                if model.status != 200:
                    return self.reply(model.status, b'{}', Location='https://localhost/elsewhere')
                self.reply(200, model.raw if model.raw is not None else model.play(body), 'text/event-stream')

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(self.cert, folder / 'tls.key')
        self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
        self.endpoint = 'https://localhost:%d/api/v1/chat/completions' % self.server.server_port
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def play(self, body):
        last, name = -1, None
        for at, message in enumerate(body['messages']):
            found = re.findall(r'RUN:(\w+)', json.dumps(message.get('content'))) if message['role'] == 'user' else []
            if found:
                last, name = at, found[-1]
        steps, text = self.scripts.get(name, ([], ['done']))
        done = sum(len(m.get('tool_calls') or []) for m in body['messages'][last + 1:] if m['role'] == 'assistant')
        text = text(body) if callable(text) else text
        if done < len(steps):
            deltas = [{'tool_calls': [{'index': 0, 'id': 'call_%d' % time.time_ns(), 'type': 'function',
                                       'function': {'name': steps[done][0], 'arguments': json.dumps(steps[done][1])}}]}]
        else:
            deltas = [{'content': piece} for piece in text]
        return events(*deltas, reason='tool_calls' if done < len(steps) else 'stop')


def events(*deltas, reason='stop'):
    """An OpenRouter stream: a keep-alive comment, the deltas, the finish, and the last chunk as its documentation gives
    it (streaming, "The final usage chunk"): one choice with an empty delta that repeats the finish, the usage and the route."""
    route = {'requested': 'lab/scripted', 'attempt': 1,
             'endpoints': {'total': 1, 'available': [{'provider': 'Lab', 'model': 'lab/scripted', 'selected': True}]}}
    last = {'index': 0, 'delta': {'content': '', 'role': 'assistant'}, 'finish_reason': reason, 'native_finish_reason': reason}
    rows = [{'choices': [{'index': 0, 'delta': {'role': 'assistant', **delta}, 'finish_reason': None}]} for delta in deltas]
    rows += [{'choices': [last]},
             {'choices': [last], 'usage': {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}, 'openrouter_metadata': route}]
    base = {'id': 'gen-1', 'object': 'chat.completion.chunk', 'created': 1, 'model': 'lab/scripted'}
    return b': OPENROUTER PROCESSING\n\n' + b''.join(
        b'data: ' + json.dumps({**base, **row}).encode() + b'\n\n' for row in rows) + b'data: [DONE]\n\n'


def git(where, *words):
    env = {'PATH': '/usr/bin:/bin', 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_NOSYSTEM': '1',
           'GIT_AUTHOR_DATE': '2026-01-01T00:00:00Z', 'GIT_COMMITTER_DATE': '2026-01-01T00:00:00Z'}
    return subprocess.run(['git', '-C', where, '-c', 'user.name=s', '-c', 'user.email=s@box.invalid', *words],
                          env=env, check=True, capture_output=True, text=True).stdout.strip()


def commit(where, files):
    for name, text in files.items():
        path = where / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
    git(where, 'add', '-A')
    git(where, 'commit', '-qm', 'change')
    return git(where, 'rev-parse', 'HEAD')


class Rig:
    """One installation, one empty jobs root and one source repository."""

    def __init__(self, base, model):
        self.base, self.model, self.install, self.jobs, self.source = base, model, base / 'i', base / 'j', base / 'source'
        self.made = set()
        for folder in (self.install, self.jobs, self.source):
            folder.mkdir()
        git(self.source, 'init', '-q', '-b', 'main')
        self.first = commit(self.source, {'base.txt': 'base\n'})
        self.head = commit(self.source, {'AGENTS.md': 'ROOT-MARKER\n', 'sub/AGENTS.md': 'NESTED-MARKER\n', 'sub/code.py': 'print(1)\n'})
        self.env = {**os.environ, 'SSL_CERT_FILE': str(model.cert)}
        shutil.copy(EXAMPLE / 'box', self.install / 'box')
        (self.install / 'key').write_text(KEY + '\n')
        self.profile = json.dumps({'image': IMAGE or 'localhost/none@sha256:' + '0' * 64, 'endpoint': model.endpoint,
                                   'models': {MODEL: ['lab/scripted', 'high']}, 'policy': {'provider': provider()}}).encode()
        self.qualify()

    def qualify(self, profile=None):
        self.profile = profile or self.profile
        (self.install / 'profile.json').write_bytes(self.profile)
        (self.install / 'qualified.json').write_text(json.dumps(
            {'box': sha((self.install / 'box').read_bytes()), 'profile': sha(self.profile)}))

    def config(self, role, **change):
        folder = self.base / ('config-' + secrets.token_hex(4))
        (folder / 'opencode').mkdir(parents=True)
        (folder / 'opencode/opencode.json').write_text(json.dumps({**load('qualify.py').render(role, 'lab/scripted', 'high'), **change}))
        return folder

    def start(self, *words, **options):
        pipe = subprocess.PIPE
        return subprocess.Popen([self.install / 'box', *map(str, words)], cwd=options.pop('cwd', self.jobs), env=self.env,
                                **{'stdin': pipe, 'stdout': pipe, 'stderr': pipe, **options})

    def call(self, *words, stdin=b'', **options):
        process = self.start(*words, **options)
        out, err = process.communicate(stdin, timeout=300)
        assert KEY.encode() not in out + err
        return process.returncode, out, err.decode()

    def words(self, role='builder', brief=b'RUN:none', source=None, base=None, head=None, config=None, data=None, job=None):
        job = job or secrets.token_hex(16)
        self.made.add(job)
        return [job, 'prepare', job, role, source or self.source, base or self.first, head or self.head, sha(brief),
                config or self.config(role)] + ([data] if data else [])

    def prepare(self, *args, **kw):
        job, *words = self.words(*args, **kw)
        code, _, err = self.call(*words)
        assert code == 0, err
        return job

    def run_words(self, job, role='builder', head=None):
        return job, sha(self.profile), role, head or self.head, MODEL

    def seat(self, role='builder', brief=b'RUN:none', **kw):
        job = self.prepare(role, brief, **kw)
        return (job, *self.call(*self.run_words(job, role, kw.get('head')), stdin=brief))


def left(rig):
    """What the jobs folder holds beside the file that carries the claims."""
    return [path for path in rig.jobs.iterdir() if path.name != '.lock']


def tools(out):
    """(tool, status, output) of every tool call in the launcher's stdout."""
    parts = [json.loads(line)['part'] for line in out.decode().splitlines()[1:] if '"tool_use"' in line]
    return [(p['tool'], p['state']['status'], p['state'].get('output') or p['state'].get('error', '')) for p in parts]


def boxes(rig):
    """The seat containers of the rig's jobs, half-made ones included. Other seats may run on the host."""
    out = subprocess.run(['podman', 'ps', '-a', '--external', '--format', '{{.Names}}'], env=rig.env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return [name for name in out.stdout.split() if name.removeprefix('seat-') in rig.made]


@pytest.fixture(scope='session')
def model(tmp_path_factory):
    return Model(tmp_path_factory.mktemp('tls'))


@pytest.fixture
def rig(model, tmp_path):
    model.scripts, model.requests, model.status, model.raw = {}, [], 200, None
    return Rig(tmp_path, model)
