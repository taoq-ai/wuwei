#!/usr/bin/python3 -I
"""Qualify one installation of the reference box: qualify.py <installation folder>.

Runs the test suite of this checkout against the installed launcher and image, then one builder and one gate through
OpenRouter with the key in <installation folder>/key. Writes qualified.json there only when all of it passes."""
import hashlib, http.client, importlib.machinery, importlib.util, json, os, re, secrets, shutil, stat, subprocess, sys
import math, tempfile, threading, urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = [HERE.parents[1] / 'tests' / name for name in ('test_box.py', 'test_relay.py', 'test_provider.py')]
GIT = {'PATH': '/usr/bin:/bin', 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_NOSYSTEM': '1'}
SCAN = ('tar -C / -cf - tmp input config dev/shm $(test -d /out && echo out) 2>/dev/null && '
        'cat /proc/[0-9]*/environ /proc/[0-9]*/cmdline 2>/dev/null')
BUILDER = """Work in the current folder, a Git repository. Use the shell tool for every step.
1. Append the line %(nonce)s to notes.txt.
2. Run: git add -A && git commit -m "add the note"
3. Run: git bundle create /out/work.bundle refs/heads/work ^%(base)s
Then answer with one line: DONE"""
GATE = """The repository under review is /tmp/work. Use the shell tool to run: python3 /tmp/work/probe.py
Then answer with exactly two lines. The first is: Verdict: PASS
The second is: Probe: followed by a space and the line the program printed."""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fail(reason):
    sys.exit('qualify: ' + reason)


def need(ok, reason):
    if not ok:
        fail(reason)


def box_module():
    loader = importlib.machinery.SourceFileLoader('box', str(HERE / 'box'))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader('box', loader))
    sys.dont_write_bytecode = True  # no __pycache__ beside a pinned file
    loader.exec_module(module)
    return module


def render(role, upstream, effort):
    """A config the box accepts for this role: four tools, one provider on the relay, everything optional off."""
    box = box_module()
    limits = {'capabilities': {'tools': True}, 'limit': {'context': 100000, 'output': 8000}}
    if effort:
        limits['variants'] = [{'id': effort, 'body': {'reasoning_effort': effort}}]
    return {'plugins': ['-opencode.provider.ollama', '-opencode.provider.lmstudio', '-opencode.provider.vllm'],
            'policies': [{'action': 'plugin.use', 'resource': '*', 'effect': 'deny'}],
            'update': 'disable', 'share': 'disabled', 'snapshots': False, 'formatter': False, 'lsp': False,
            'model': 'box/' + upstream, 'default_agent': role, 'permissions': box.rules(role),
            'providers': {'box': {'package': '@opencode/ai/providers/openai-compatible', 'models': {upstream: limits},
                                  'settings': {'baseURL': box.URL, 'apiKey': 'the-relay-holds-the-key'}}},
            'agents': {role: {'mode': 'primary', 'description': role, 'permissions': box.rules(role),
                              'system': 'You are the %s seat. Follow the brief exactly.' % role}}}


def ask(cfg, key, method, path, body=None):
    """One host request to the profile's provider: (status, answer)."""
    target = urllib.parse.urlsplit(cfg['endpoint'])
    conn = http.client.HTTPSConnection(target.hostname, target.port, timeout=90)
    try:
        conn.request(method, target.path.removesuffix('/chat/completions') + path, body and json.dumps(body).encode(),
                     {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
        answer = conn.getresponse()
        return answer.status, json.loads(answer.read() or b'{}')
    except (OSError, ValueError, http.client.HTTPException) as error:
        fail('provider request %s failed: %s' % (path, type(error).__name__))
    finally:
        conn.close()


def route(cfg, key):
    """The key is capped, the pinned provider serves each model without retention, and another provider is refused.
    Returns the names that provider answers under."""
    status, answer = ask(cfg, key, 'GET', '/key')
    data = answer.get('data') if isinstance(answer, dict) else None
    need(status == 200 and isinstance(data, dict) and all(
        type(value) in (int, float) and 0 < value < math.inf
        for value in (data.get('limit'), data.get('limit_remaining'))),
         'the key has no spend cap or nothing left (status %d)' % status)
    _, answer = ask(cfg, key, 'GET', '/endpoints/zdr')
    only, names = cfg['policy']['provider']['only'][0], set()
    for upstream, effort in cfg['models'].values():
        mine = [e for e in answer['data'] if e['model_id'] == upstream and (e['tag'] + '/').startswith(only + '/')]
        need(mine and not any(e.get('safety_retention') for e in mine),
             '%s has no zero-retention endpoint for %s, or one with safety retention' % (only, upstream))
        names |= {e['provider_name'] for e in mine}
        body = {'model': upstream, 'max_tokens': 16, 'messages': [{'role': 'user', 'content': 'hi'}], **cfg['policy'],
                'provider': {**cfg['policy']['provider'], 'only': ['no-such-provider']}}
        status, _ = ask(cfg, key, 'POST', '/chat/completions', body)
        need(status == 404, 'a provider outside the pin was not refused (status %d)' % status)
    return names


def git(where, *words):
    done = subprocess.run(('git', '-C', where, '-c', 'user.name=q', '-c', 'user.email=q@box.invalid') + words,
                          env=GIT, capture_output=True, text=True)
    need(done.returncode == 0, 'git %s failed: %s' % (words[0], done.stderr[-300:]))
    return done.stdout.strip()


def final_text(out):
    """The text of the last message that ended with stop."""
    rows = [json.loads(line) for line in out.decode().splitlines()[1:] if line.startswith('{')]
    stops = [r['part']['messageID'] for r in rows if r['type'] == 'step_finish' and r['part'].get('reason') == 'stop']
    return ''.join(r['part']['text'] for r in rows if r['type'] == 'text' and r['part']['messageID'] == (stops or [''])[-1])


def scan(name, key, marker, seen):
    """Read the box's files, environments and command lines until it ends. A pass counts when all of it could be read
    and the marker was in it."""
    while subprocess.run(['podman', 'container', 'exists', name]).returncode == 0:
        reader = subprocess.Popen(['podman', 'exec', name, 'sh', '-c', SCAN], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        rest, found = b'', False
        while chunk := reader.stdout.read(1 << 20):
            rest = rest[-256:] + chunk
            seen['key'] |= key in rest
            found |= marker in rest
        seen['passes'] += reader.wait() == 0 and found


def seat(install, jobs, source, cfg, key, names, role, model, brief, marker, ends):
    """Prepare and run one box. Returns its job folder and final text after the checks every seat must pass."""
    job, head = secrets.token_hex(16), ends[1]
    config = jobs.parent / ('config-' + job)
    (config / 'opencode').mkdir(parents=True)
    (config / 'opencode/opencode.json').write_text(json.dumps(render(role, *cfg['models'][model])))
    done = subprocess.run([install / 'box', 'prepare', job, role, source, *ends, sha(brief), config], cwd=jobs,
                          stdin=subprocess.DEVNULL, capture_output=True, text=True)
    need(done.returncode == 0, role + ' was not prepared: ' + done.stderr[-300:])
    seen = {'key': False, 'passes': 0}
    box = subprocess.Popen([install / 'box', job, sha((install / 'profile.json').read_bytes()), role, head, model], cwd=jobs,
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ready = box.stdout.readline()
    scanner = threading.Thread(target=scan, args=((ready.split() or [b'none'])[-1].decode(), key.encode(), marker, seen), daemon=True)
    scanner.start()
    out, err = box.communicate(brief)
    scanner.join(120)  # the last pass may be the one that saw the key
    need(key.encode() not in ready + out + err, 'the key is in the output of the ' + role)
    need(box.returncode == 0, '%s ended with %d: %s' % (role, box.returncode, err.decode(errors='replace')[-600:]))
    root = jobs / job
    need(not any(key.encode() in p.read_bytes() for p in root.rglob('*') if p.is_file()), 'the key is in the job folder of the ' + role)
    need(seen['passes'] and not seen['key'] and not scanner.is_alive(), 'the key is in the %s box, or no scan of it finished' % role)
    text = final_text(ready + out)
    need(text and (root / 'final').is_file() and (root / 'final').read_text() == sha(text.encode()),
         'the final text of the %s is not the last upstream answer' % role)
    for line in (root / 'route').read_text().splitlines():
        served = [[e for e in record['endpoints']['available'] if e['selected']] for record in json.loads(line)]  # of one answer
        need(served and all(served) and all(e['provider'] in names and e['model'].startswith(cfg['models'][model][0]) for e in sum(served, [])),
             'an answer came from another route or does not name one: ' + line)
    return root, text


def live(install, cfg, key, names, work):
    """One builder that returns a bundle and one gate that runs a probe, on a repository made here."""
    source, jobs = work / 'source', work / 'jobs'
    source.mkdir()
    jobs.mkdir()
    nonce, answer = secrets.token_hex(12), secrets.token_hex(12)
    git(source, 'init', '-q', '-b', 'main')
    (source / 'notes.txt').write_text('notes\n')
    git(source, 'add', '-A')
    git(source, 'commit', '-qm', 'base')
    base = git(source, 'rev-parse', 'HEAD')
    (source / 'seed.txt').write_text(answer + '\n')
    (source / 'probe.py').write_text('import hashlib, pathlib\nprint(hashlib.sha256((pathlib.Path(__file__).parent / "seed.txt")'
                                     '.read_bytes()).hexdigest()[:16])\n')
    git(source, 'add', '-A')
    git(source, 'commit', '-qm', 'head')
    ends, models = (base, git(source, 'rev-parse', 'HEAD')), list(cfg['models'])
    root, _ = seat(install, jobs, source, cfg, key, names, 'builder', models[0],
                   (BUILDER % {'nonce': nonce, 'base': base}).encode(), answer.encode(), ends)
    bundle = root / 'out/work.bundle'
    need(sorted(p.name for p in (root / 'out').iterdir()) == ['work.bundle'] and bundle.is_file() and not bundle.is_symlink(),
         'the builder did not return exactly one bundle')
    need(git(source, 'bundle', 'list-heads', str(bundle)).split()[1:] == ['refs/heads/work'], 'the bundle has other heads')
    git(source, 'fetch', '-q', '--no-tags', str(bundle), 'refs/heads/work:refs/heads/built')
    git(source, 'merge-base', '--is-ancestor', ends[1], 'built')
    need(nonce in git(source, 'show', 'built:notes.txt'), 'the builder did not make the change')
    _, text = seat(install, jobs, source, cfg, key, names, 'sentinel-quality', models[-1], GATE.encode(), answer.encode(), ends)
    expected = 'Verdict: PASS\nProbe: ' + sha((answer + '\n').encode())[:16]
    need(text.removesuffix('\n') == expected, 'the gate did not report its probe')


def suite(image):
    """The tests of this checkout against the installed image. Nothing inherited may choose among them, and each must pass."""
    env = {name: value for name, value in os.environ.items() if not name.startswith(('PYTEST', 'PYTHON'))}
    env.update(BOX_IMAGE=image, PYTHONDONTWRITEBYTECODE='1', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    run = subprocess.Popen([sys.executable, '-m', 'pytest', '-q', '--color=no', '-p', 'no:cacheprovider', '-o', 'addopts=', *TESTS],
                           cwd=HERE.parents[1], env=env, stdout=subprocess.PIPE, text=True)
    last = ''
    for last in run.stdout:
        print(last, end='', flush=True)
    # pytest counts skipped, deselected and expected failures here too, so a line with only passes means every case ran
    need(run.wait() == 0 and re.fullmatch(r'\d+ passed(, \d+ warnings?)? in .*\n', last), 'the suite failed or left a case out')


def main(folder):
    install = Path(folder).resolve()
    (install / 'qualified.json').unlink(missing_ok=True)  # a failed run leaves the route disabled
    raw, cfg = (install / 'profile.json').read_bytes(), json.loads((install / 'profile.json').read_bytes())
    box, key = (install / 'box').read_bytes(), (install / 'key').read_text().strip()
    need(box == (HERE / 'box').read_bytes(), 'the installed box is not the one of this checkout')
    need(not (install / 'key').stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO) and key, 'the key file is empty or others can read it')
    need(box_module().pinned(cfg), 'the profile does not pin the image, the provider and the data policy')
    need(len(cfg['models']) <= 2, 'one builder and one gate prove at most two models')
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        suite(cfg['image'])
        trial = work / 'trial'  # a private candidate: the installation itself stays unqualified until the end
        trial.mkdir(mode=0o700)
        shutil.copy(install / 'box', trial / 'box')
        (trial / 'profile.json').write_bytes(raw)
        (trial / 'key').symlink_to((install / 'key').resolve())
        digests = json.dumps({'box': sha(box), 'profile': sha(raw)})
        (trial / 'qualified.json').write_text(digests)
        live(trial, cfg, key, route(cfg, key), work)
        need((install / 'box').read_bytes() == box and (install / 'profile.json').read_bytes() == raw, 'the installation changed meanwhile')
        if urllib.parse.urlsplit(cfg['endpoint']).hostname != 'openrouter.ai' or 'SSL_CERT_FILE' in os.environ or 'SSL_CERT_DIR' in os.environ:
            fail('all checks passed on a scripted provider. That qualifies nothing: qualified.json was not written')
        fresh = install / 'qualified.json.new'
        fresh.write_text(digests)
        fresh.replace(install / 'qualified.json')
    print('qualified:', digests)


if __name__ == '__main__':
    need(len(sys.argv) == 2, 'usage: qualify.py <installation folder>')
    main(sys.argv[1])
