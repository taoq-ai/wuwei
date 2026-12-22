# Reference host command for Linux

This is a proposed implementation of the [box command](contracts/harness-adapter.md#host-command)
for a single-user Linux host. It needs no orchestration service. It has not passed
the [release checks](tasks.md#release-checks). C4 measured an earlier transport.
Do not enable a profile on the strength of this example. The command assumes
the host has staged and checked the job directories, configuration, quota, key
policy and effective Podman settings described below. Keep the executable and
its adjacent files outside all job directories.

## Prepare a profile

Use rootless Podman with subordinate IDs, cgroup v2 delegation and a local image
pinned by digest. Build it from trusted inputs with OpenCode, Git, rg, socat,
a shell and the project's offline build and test dependencies. Include no secrets,
volumes, startup hooks, project code or service integrations. Disable implicit
host mounts, injected secrets, proxy inheritance and writable image volumes.
Qualify the effective mounts, process namespace, limits and egress on this host.
Use a private quota-limited job filesystem with a short path for Unix sockets.

Install the following Python file as the executable selected by `WUWEI_BOX`.
Use a trusted absolute interpreter. Run with the private jobs directory as cwd
and a clean host environment containing only the rootless runtime essentials.
Keep a protected `profile.json` beside the executable. Its fields are `image`
(digest reference), `endpoint` (fixed HTTPS chat completions URL), `models`
(map from exact CLI setting to upstream model ID) and `policy` (required provider
routing and data controls). Bind its SHA256 and all executable, image and config
pins to the qualified installation. Use a host-only `key` file beside it with
a short-lived, spend-capped credential restricted to this route. Never mount it.
Use a dedicated account policy that rejects unapproved routing and retention.

For each admitted job the host prepares a fresh private directory named for the planner job
with `input/repo` (clean remote-free clone on branch work), `input/data` (review
material), `config` (trusted rendered profile checked against the selected role), empty `relay` and, for builders
only, empty `out`. No links in mount paths. Mount only these job inputs. In config
use an OpenAI-compatible provider at `http://127.0.0.1:8123/v1` with dummy auth.
Pin primary and default agent, deny all tools then allow only read, glob, grep
and bash globally and for that agent. Disable MCP, plugins including local
provider discovery, snapshots, sharing, LSP, formatting and updates. Test config
precedence and exact inventory under auto mode. The relay below accepts only
length-delimited chat requests and streams responses until close. Qualify that
wire shape per model. Unsupported APIs need separate profiles.

```python
#!/usr/bin/python3 -I
import hashlib, http.client, http.server, json, os, re, socketserver, subprocess, sys
import threading, urllib.parse
from pathlib import Path

job, profile, role, head, model = sys.argv[1:]
install = Path(__file__).resolve().parent
raw = (install / 'profile.json').read_bytes()
cfg = json.loads(raw)
if (not re.fullmatch('[0-9a-f]{32}', job) or not re.fullmatch('[0-9a-f]{40}', head)
        or hashlib.sha256(raw).hexdigest() != profile or model not in cfg['models']
        or role not in ('builder', 'sentinel-arch', 'sentinel-quality',
                        'sentinel-security', 'sentinel-goal')):
    sys.exit(1)
target = urllib.parse.urlsplit(cfg['endpoint'])
if target.scheme != 'https' or not target.hostname or target.query or target.username:
    sys.exit(1)
key = (install / 'key').read_text().strip()
root = Path.cwd() / job
os.umask(0o077)

class Relay(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def setup(self):
        self.request.settimeout(90)
        super().setup()
    def do_POST(self):
        n = int(self.headers.get('Content-Length', '0'))
        if (self.path != '/v1/chat/completions' or self.headers.get('Transfer-Encoding')
                or not 0 < n <= 8_000_000):
            return self.send_error(400)
        data = json.loads(self.rfile.read(n))
        fields = {'model', 'messages', 'tools', 'tool_choice', 'stream', 'stream_options',
                  'temperature', 'max_tokens', 'top_p', 'reasoning_effort'}
        if set(data) - fields or data['model'] != cfg['models'][model]:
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
            self.send_header('Content-Type', 'text/event-stream' if data.get('stream')
                             else 'application/json')
            self.end_headers()
            while chunk := response.read1(65536):
                self.wfile.write(chunk)
        finally:
            conn.close()

class Server(socketserver.UnixStreamServer):
    def handle_error(self, *args):
        pass

entry = """
set -eu
mkdir /tmp/home
cp -R /input/repo /tmp/work
cd /tmp/work
test "$(git rev-parse HEAD)" = "$4"
test -z "$(git remote)"
socat TCP4-LISTEN:8123,bind=127.0.0.1,reuseaddr,fork UNIX-CONNECT:/relay/model </dev/null >/dev/null 2>&1 &
printf 'READY %s %s %s\\n' "$1" "$2" "$3"
exec opencode run --standalone --auto --format json --title review --agent "$5" --model "$6"
"""
name = 'seat-' + job
args = ['podman', 'run', '--rm', '-i', '--name', name, '--pull=never',
        '--network=none', '--http-proxy=false', '--userns=keep-id',
        '--read-only', '--read-only-tmpfs=false', '--cap-drop=ALL',
        '--security-opt=no-new-privileges', '--pids-limit=256', '--memory=4g',
        '--cpus=2', '--timeout=1800', '--tmpfs=/tmp:rw,exec,nosuid,nodev,size=2g,mode=1777']
for folder in ['input', 'config', 'relay'] + (['out'] if role == 'builder' else []):
    path = root / folder
    if not path.is_dir() or path.is_symlink() or path.parent.resolve() != root:
        sys.exit(1)
    args.extend(['-v', f'{path}:/{folder}:' + ('rw' if folder == 'out' else 'ro')])
for setting in ('HOME=/tmp/home', 'XDG_CONFIG_HOME=/config',
                'OPENCODE_DISABLE_PROJECT_CONFIG=1', 'OPENCODE_DISABLE_CLAUDE_CODE=1',
                'OPENCODE_DISABLE_FILEWATCHER=1', 'OPENCODE_DISABLE_MODELS_FETCH=1',
                'OPENCODE_RIPGREP_PATH=/usr/bin/rg'):
    args.extend(['-e', setting])
args.extend(['--entrypoint=/bin/sh', cfg['image'], '-c', entry, 'seat',
             job, profile, name, head, role, model])
with Server(str(root / 'relay/model'), Relay) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        result = subprocess.run(args, timeout=1830)
    finally:
        subprocess.run(['podman', 'rm', '--ignore', '--force', name],
                       stdout=subprocess.DEVNULL, check=True)
if subprocess.run(['podman', 'container', 'exists', name]).returncode != 1:
    sys.exit(1)
sys.exit(result.returncode)
```

The unique container name is the box ID. Reserve it exclusively per job. The
planner bounds the pipes and owns an independent cleanup trap for cancellation,
including killing the named box on launcher loss. Enforce the runtime timeout as
a backstop. Close the relay and remove the private job tree after collecting the
single permitted result. Limit input and scratch sizes to the selected host.
On SELinux hosts label the private mounts for that job before use. Never disable
host protections to make the example run.

Use a trusted upstream that never reflects authorization or enables server-side
tools, remote content fetching or fallback routes from message data. Verify this
with synthetic credentials and request fixtures. The relay forwards no incoming
headers and follows no redirects. Its fixed policy overrides client choices.
Reject a profile if the provider cannot enforce these constraints. An untrusted
client can exhaust the allowance or make the job fail. Model access is disclosure.

For a builder commit locally and run `git bundle create /out/work.bundle refs/heads/work ^<base>`
with the bound full base substituted. For a gate use archive copies in scratch and
return text only. Keep the [import and receiving checks](contracts/harness-adapter.md#publication)
on the planner side.
