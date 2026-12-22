# Reference host command for Linux

This is a reference implementation of the [box command](contracts/harness-adapter.md#host-command)
for a single-user Linux host. It needs no orchestration service. A copy of it ran
one builder and one gate against a scripted model on 2026-12-22, with the negative
controls in [research](research.md#reference-command-run-2026-12-22). No live
provider and no production image has run. It has not passed the
[release checks](tasks.md#release-checks). Do not enable a profile on the strength
of this example.

## Install

Use rootless Podman with subordinate IDs, cgroup v2 delegation and a local image
pinned by digest. Build the image from trusted inputs with OpenCode, Git, rg,
socat, a shell and the project's offline build and test dependencies. Include no
secrets, volumes, startup hooks, project code or service integrations.

Put four files in one host-owned folder outside every job folder and every
repository. `WUWEI_BOX` names this absolute installation folder. Run `"$WUWEI_BOX/box"`
with the trusted interpreter. Nothing in this folder is
ever mounted.

| File | Content |
|---|---|
| `box` | The Python file below, run with a trusted absolute interpreter |
| `profile.json` | `image` (digest reference), `endpoint` (fixed HTTPS chat completions URL), `models` (exact CLI setting to `[upstream model ID, effort or null]`) and `policy` (provider routing and data controls added to every request) |
| `key` | A short-lived, spend-capped credential restricted to this route |
| `qualified.json` | `{"box": <SHA256 of box>, "profile": <SHA256 of profile.json>}`, written by the host's qualification suite after it passes |

The command refuses to start a box unless both digests in `qualified.json` match
the installed bytes. WUWEI compares the same file with the profile digest it
passes. Changing the launcher, image, endpoint, model map or policy therefore
needs a new qualification. Use an account policy at the provider that rejects
unapproved routing and retention.

Run both verbs with the private jobs folder as the working directory and a
clean environment holding only what rootless Podman needs. The jobs folder path
must be short: the relay is a Unix socket at `<jobs>/<job>/relay/model` and the
command refuses a job path over 80 characters. Give the jobs folder a quota.

## The two verbs

`box prepare <job> <role> <repository> <base> <head> <brief-sha256> <config> [<data>]`
builds `<jobs>/<job>` and fails if it exists. `job` is 32 fresh hex characters.
`repository` is the admitted repository as a path or URL. The clone is fetched
by commit into a new repository on branch `work` with no remote, no hooks, no
alternates and empty Git configuration. `config` is the folder the planner
rendered for this role, holding `opencode/opencode.json`. Optional `data` holds
review material. Both are copied. A link or special file in either is refused.

The config is refused unless it denies every tool and then allows exactly
`read`, `glob`, `grep` and `shell`, globally and for the agent named after the
role, makes that agent the default, points every provider at
`http://127.0.0.1:8123/v1` and declares no MCP server. For a gate the list also
allows the clone at `/tmp/work` as an external folder. The config should also
turn off plugins including local provider discovery, snapshots, sharing, LSP,
formatting and updates. The command does not check those. The qualification
suite does, with the exact wire inventory under auto mode.

`box <job> <profile> <role> <head> <model>` runs the prepared job once. It
checks the qualification and the prepared job, creates the container and then
prints `READY <job> <profile> <box-id>` on stdout. It reads the brief from
stdin to the end, refuses it unless its SHA256 is the one given to `prepare`,
and starts the box with it. From then on stdout carries only the harness's
JSON lines.

READY comes from the launcher, never from inside the box. It means: the
installed bytes are the qualified ones, the job is the prepared one and Podman
accepted the pinned image with the requested arguments. It does not mean that
the mounts were inspected. Two things cover that. Podman runs with
`CONTAINERS_CONF=/dev/null`, so volumes and settings from host or user
configuration do not apply. And the first thing the box does, before the
harness reads the brief, is to compare its own mount table with the expected
one. Any other mount point ends the run with status 97. `podman inspect` is
not used for this: on Podman 4.9.3 it did not list a volume that
`containers.conf` had added.

A builder starts in the clone, so the repository's own instruction files apply.
A gate starts in an empty folder beside the clone. In that layout the harness
treats `AGENTS.md` files in the pull request as file content.

While the box runs, the relay records the SHA256 of the text of the last answer
the upstream ended with `stop` in `<jobs>/<job>/final`. The box cannot reach
that file. The planner compares it with the hash of the final text it captured
and counts nothing on a mismatch or a missing file.

```python
#!/usr/bin/python3 -I
import hashlib, http.client, http.server, json, os, re, shutil, signal, socketserver
import subprocess, sys, threading, urllib.parse
from pathlib import Path

ROLES = ('builder', 'sentinel-arch', 'sentinel-quality', 'sentinel-security', 'sentinel-goal')
URL = 'http://127.0.0.1:8123/v1'
FIELDS = {'model', 'messages', 'tools', 'tool_choice', 'stream', 'stream_options', 'temperature',
          'max_tokens', 'max_completion_tokens', 'top_p', 'reasoning_effort'}
install = Path(__file__).resolve().parent

def sha(data):
    return hashlib.sha256(data).hexdigest()

def hexa(length, value):
    return re.fullmatch('[0-9a-f]{%d}' % length, value)

def stop(reason):
    sys.exit('box: ' + reason)

def rules(role):  # the only tool list a config may carry
    allow = [('read', '*'), ('glob', '*'), ('grep', '*'), ('shell', '*')]
    if role != 'builder':
        allow += [('external_directory', '/tmp/work'), ('external_directory', '/tmp/work/*')]
    return [{'action': '*', 'resource': '*', 'effect': 'deny'}] + [
        {'action': action, 'resource': resource, 'effect': 'allow'} for action, resource in allow]

def prepare(job, role, repository, base, head, brief, config, data=None):
    root = Path.cwd() / job
    if not (hexa(32, job) and role in ROLES and hexa(40, base) and hexa(40, head)
            and hexa(64, brief)) or repository.startswith('-') or len(str(root)) > 80:
        stop('bad argument or jobs folder path too long')
    cfg = json.loads(Path(config, 'opencode/opencode.json').read_bytes())
    if (cfg.get('permissions') != rules(role) or cfg.get('default_agent') != role
            or cfg.get('agents', {}).get(role, {}).get('permissions') != rules(role) or 'mcp' in cfg
            or any(p.get('settings', {}).get('baseURL') != URL for p in cfg['providers'].values())):
        stop('config is not the profile for ' + role)
    root.mkdir(mode=0o700)  # an existing job folder is never reused
    for name in ['relay', 'input'] + ['out'] * (role == 'builder'):
        (root / name).mkdir()
    for source, name in ((config, 'config'), (data, 'input/data')):
        shutil.copytree(source, root / name, symlinks=True) if source else (root / name).mkdir()
        if any(p.is_symlink() or not (p.is_dir() or p.is_file()) for p in (root / name).rglob('*')):
            stop('link or special file in ' + name)
    env = {'PATH': '/usr/bin:/bin', 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_NOSYSTEM': '1',
           'GIT_ALLOW_PROTOCOL': 'file:https:ssh', 'GIT_TERMINAL_PROMPT': '0'}
    def git(*words):
        return subprocess.run(('git', '-C', root / 'input/repo') + words, env=env, check=True,
                              stdout=subprocess.PIPE, text=True).stdout.strip()
    subprocess.run(['git', 'init', '-q', '-b', 'work', root / 'input/repo'], env=env, check=True)
    git('fetch', '-q', '--no-tags', '--upload-pack',
        'git -c uploadpack.allowAnySHA1InWant=true upload-pack', repository, head)
    git('checkout', '-q', '-B', 'work', head)
    git('merge-base', '--is-ancestor', base, head)
    git('config', 'user.name', 'builder')
    git('config', 'user.email', 'builder@box.invalid')
    if git('rev-parse', 'HEAD') != head or git('remote'):
        stop('clone is not the requested commit')
    (root / 'meta.json').write_text(json.dumps({'role': role, 'base': base, 'head': head, 'brief': brief}))

def run(job, profile, role, head, model):
    raw, root = (install / 'profile.json').read_bytes(), Path.cwd() / job
    cfg = json.loads(raw)
    meta = json.loads((root / 'meta.json').read_bytes()) if hexa(32, job) else {}
    qualified = json.loads((install / 'qualified.json').read_bytes())
    target = urllib.parse.urlsplit(cfg['endpoint'])
    if (qualified != {'box': sha(Path(__file__).read_bytes()), 'profile': sha(raw)}
            or sha(raw) != profile or model not in cfg['models'] or meta.get('role') != role
            or meta.get('head') != head or target.scheme != 'https' or not target.hostname
            or target.query or target.username):
        stop('not the qualified profile or not the prepared job')
    upstream, effort = cfg['models'][model]
    key = (install / 'key').read_text().strip()
    os.umask(0o077)

    class Relay(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def setup(self):
            self.request.settimeout(90)
            super().setup()
        def do_POST(self):
            size = int(self.headers.get('Content-Length', '0'))
            if (self.path != '/v1/chat/completions' or self.headers.get('Transfer-Encoding')
                    or not 0 < size <= 8_000_000):
                return self.send_error(400)
            data = json.loads(self.rfile.read(size))
            if (set(data) - FIELDS or data['model'] != upstream or data.get('stream') is not True
                    or data.get('reasoning_effort') != effort
                    or any(tool.get('type') != 'function' for tool in data.get('tools', []))):
                return self.send_error(403)
            data.update(cfg['policy'])
            conn = http.client.HTTPSConnection(target.hostname, target.port, timeout=90)
            try:
                conn.request('POST', target.path, json.dumps(data).encode(),
                             {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
                response = conn.getresponse()
                if response.status != 200:
                    return self.send_error(502)
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.end_headers()
                text, ended, rest = '', False, b''
                while chunk := response.read1(65536):
                    self.wfile.write(chunk)
                    *lines, rest = (rest + chunk).split(b'\n')
                    for line in lines:
                        if line.startswith(b'data: {'):
                            for choice in json.loads(line[6:]).get('choices', []):
                                text += choice.get('delta', {}).get('content') or ''
                                ended |= choice.get('finish_reason') == 'stop'
                if ended:  # host-only: the box has no path to this file
                    (root / 'final').write_text(sha(text.encode()))
            finally:
                conn.close()

    class Server(socketserver.UnixStreamServer):
        def handle_error(self, *args):
            pass

    entry = """
set -eu
while read -r _ _ _ _ at _; do case $at in
/|/tmp|/input|/config|/relay|/out|/etc/hostname|/etc/passwd|/etc/group|/run/.containerenv) ;;
/proc|/proc/*|/sys|/sys/*|/dev|/dev/*) ;;
*) echo "box: unexpected mount $at" >&2; exit 97 ;;
esac; done </proc/self/mountinfo
mkdir /tmp/home /tmp/seat
cp -R /input/repo /tmp/work
if test "$1" = builder; then cd /tmp/work; else cd /tmp/seat; fi
socat TCP4-LISTEN:8123,bind=127.0.0.1,reuseaddr,fork UNIX-CONNECT:/relay/model </dev/null >/dev/null 2>&1 &
exec opencode run --standalone --auto --format json --title review --agent "$1" --model "$2"
"""
    name = 'seat-' + job
    folders = ['input', 'config', 'relay'] + ['out'] * (role == 'builder')
    args = ['podman', 'create', '--rm', '-i', '--name', name, '--pull=never', '--network=none',
            '--no-hosts', '--http-proxy=false', '--userns=keep-id', '--read-only',
            '--read-only-tmpfs=false', '--cap-drop=ALL', '--security-opt=no-new-privileges',
            '--pids-limit=256', '--memory=6g', '--cpus=2', '--timeout=1800',
            '--tmpfs=/tmp:rw,exec,nosuid,nodev,size=2g,mode=1777',
            '--tmpfs=/dev/shm:rw,noexec,nosuid,nodev,size=64m']
    for folder in folders:
        path = root / folder
        if not path.is_dir() or path.is_symlink() or path.parent.resolve() != root:
            stop('job folder is not as prepared')
        args += ['-v', f'{path}:/{folder}:' + ('rw' if folder == 'out' else 'ro')]
    for setting in ('HOME=/tmp/home', 'XDG_CONFIG_HOME=/config',
                    'OPENCODE_DISABLE_PROJECT_CONFIG=1', 'OPENCODE_DISABLE_CLAUDE_CODE=1',
                    'OPENCODE_DISABLE_FILEWATCHER=1', 'OPENCODE_DISABLE_MODELS_FETCH=1',
                    'OPENCODE_RIPGREP_PATH=/usr/bin/rg'):
        args += ['-e', setting]
    args += ['--entrypoint=/bin/sh', cfg['image'], '-c', entry, 'seat', role, model]
    podman = dict(os.environ, CONTAINERS_CONF='/dev/null')  # no implicit mounts or settings
    for number in (signal.SIGTERM, signal.SIGHUP):  # a stopped launcher still removes its box
        signal.signal(number, lambda *_: sys.exit(1))
    with Server(str(root / 'relay/model'), Relay) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            subprocess.run(args, env=podman, stdout=subprocess.DEVNULL, check=True)
            print('READY', job, profile, name, flush=True)
            brief = sys.stdin.buffer.read(1_000_001)
            if sha(brief) != meta['brief']:
                stop('brief is not the prepared one')
            code = subprocess.run(['podman', 'start', '-a', '-i', name], input=brief,
                                  env=podman, timeout=1830).returncode
        finally:
            subprocess.run(['podman', 'rm', '--ignore', '--force', '--time=0', name],
                           env=podman, stdout=subprocess.DEVNULL)
    if subprocess.run(['podman', 'container', 'exists', name], env=podman).returncode != 1:
        stop('box survived teardown')
    sys.exit(code)

if __name__ == '__main__':
    prepare(*sys.argv[2:]) if sys.argv[1:2] == ['prepare'] else run(*sys.argv[1:])
```

## What the host still owns

The unique container name is the box ID. On SIGTERM or SIGHUP the launcher
removes the box before it exits. A launcher killed outright leaves the box to
Podman's own 1,800 second limit, so the host should run the command under a
supervisor that removes `seat-<job>` when the command is gone. WUWEI only
signals the command. It never calls a container engine.

After the command exits the planner collects `final` and, for a builder, the
single `out/work.bundle`, then the host removes the job folder. A builder
commits locally and runs `git bundle create /out/work.bundle refs/heads/work ^<base>`
with the bound full base substituted. A gate uses archive copies in scratch and
returns text only. Keep the [import and receiving checks](contracts/harness-adapter.md#publication)
on the planner side.

The `/tmp` scratch is memory. Its 2 GB limit counts toward the 6 GB container
limit, which leaves 4 GB for the harness and the tests. Size both for the
project. `/dev/shm` is a separate 64 MB tmpfs so that test suites using shared
memory work with a read-only root. On SELinux hosts label the private mounts
for that job before use. Never disable host protections to make the example run.

The relay accepts one path, streaming chat requests of at most 8 MB with a known
set of fields, the pinned model and effort, and function tools only. It
forwards no incoming headers, follows no redirects and adds the fixed policy
last. Use an upstream that never reflects authorization and never fetches
remote content or enables server-side tools from message data. Verify that
with synthetic credentials and request fixtures. Qualify the field list per
provider package and model: a client that sends an unlisted field gets 403 on
every request. Code in the box can spend the allowance, make the job fail and
send supplied data to the model. Model access is disclosure.

Code in the box runs as the same user as the harness. It can replace the
in-box forwarder or write to the harness's output. The `final` digest exists so
that neither yields a counted verdict. See the [credit standard](plan.md#credit-standard)
for what that leaves open.
