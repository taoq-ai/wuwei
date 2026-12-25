# Reference host command for Linux

This is a reference implementation of the [box command](contracts/harness-adapter.md#host-command)
for a single-user Linux host. It needs no orchestration service. The files are in
[examples/box](../../examples/box/README.md): the [launcher](../../examples/box/box) with
`prepare` and the relay, the [Containerfile](../../examples/box/Containerfile), a sample
[profile](../../examples/box/profile.json) and the [qualification command](../../examples/box/qualify.py).
Their tests are [test_box.py](../../tests/test_box.py), [test_relay.py](../../tests/test_relay.py) and
[test_provider.py](../../tests/test_provider.py). They run one builder and one gate against a scripted model.
No live provider has run. The files have not passed the [release checks](tasks.md#release-checks). Do not enable a
profile on the strength of this example.

## Install

Use rootless Podman with subordinate IDs, cgroup v2 delegation and a local image
pinned by digest. The [README](../../examples/box/README.md#install) has the steps. Build the image from trusted inputs with OpenCode, Git, rg,
socat, a shell and the project's offline build and test dependencies. Include no
secrets, volumes, startup hooks, project code or service integrations.

Put four files in one host-owned folder outside every job folder and every
repository. `WUWEI_BOX` names this absolute installation folder. Run `"$WUWEI_BOX/box"`
with the trusted interpreter. Nothing in this folder is ever mounted.

| File | Content |
|---|---|
| `box` | The launcher, run with a trusted absolute interpreter |
| `profile.json` | `image` (digest reference), `endpoint` (fixed HTTPS chat completions URL), `models` (exact CLI setting to `[upstream model ID, effort or null]`) and `policy` (provider routing and data controls added to every request: one provider, no fallback, no retention, no training) |
| `key` | A short-lived, spend-capped credential restricted to this route |
| `qualified.json` | `{"box": <SHA256 of box>, "profile": <SHA256 of profile.json>}`, written by the host's qualification suite after it passes |

The command refuses to start a box unless both digests in `qualified.json` match
the installed bytes. WUWEI compares both digests before each verb and passes the profile digest.
Changing the launcher, image, endpoint, model map or policy therefore
needs a new qualification. Use an account policy at the provider that rejects
unapproved routing and retention.

Run both verbs with the private jobs folder as the working directory and a
clean environment holding only what rootless Podman needs. Give the jobs folder a quota.

## The two verbs

`box prepare <job> <role> <repository> <base> <head> <brief-sha256> <config> [<data>]`
builds `<jobs>/<job>` and fails if it exists. `job` is 32 fresh hex characters.
`repository` is the admitted repository as a path or URL. The clone is fetched
by commit into a new repository on branch `work` with no remote, no hooks, no
alternates and empty Git configuration. `config` is the folder the planner
rendered for this role, holding `opencode/opencode.json`. Optional `data` holds
`assignment.json` with the plan row, base, head and ref for WUWEI jobs.
Both are copied. A link or special file in either is refused.

The config is refused unless it denies every tool and then allows exactly
`read`, `glob`, `grep` and `shell`, globally and for the agent named after the
role, makes that agent the default, points every provider at
`http://127.0.0.1:8123/v1` and declares no MCP server. For a gate the list also
allows the clone at `/tmp/work` as an external folder. The config should also
turn off plugins including local provider discovery, snapshots, sharing, LSP,
formatting and updates. The command does not check those, and qualification checks
only the outcome of one builder and one gate. The exact wire inventory of all roles is a later
[release check](tasks.md#release-checks), `test_boxed_tool_surface`.

`box <job> <profile> <role> <head> <model>` runs the prepared job once.
The box allows null effort, but WUWEI requires every entry to map
`box/M#E` exactly to `[M, E]` with a non-null effort.
The command checks the qualification and the prepared job, creates the container and then
prints `READY <job> <profile> seat-<job>` on stdout. It reads the brief from
stdin to the end, refuses it unless its SHA256 is the one given to `prepare`,
and starts the box with it. From then on stdout carries only the harness's
JSON lines.

READY comes from the launcher, never from inside the box. It means: the
installed bytes are the qualified ones, the job is the prepared one and Podman
accepted the pinned image with the requested arguments. It does not mean that
the mounts were inspected. Two things cover that. Podman runs with
`CONTAINERS_CONF` and `CONTAINERS_CONF_OVERRIDE` set to `/dev/null`, so volumes and settings from host or user
configuration do not apply. And the first thing the box does, before the
harness reads the brief, is to compare its own mount table with the expected
one. Any other mount point ends the run with status 97, except below `/dev`, `/proc` and `/sys`, where the engine's own
mounts differ between hosts. `podman inspect` is
not used for this: on Podman 4.9.3 it did not list a volume that
`containers.conf` had added.

A builder starts in the clone, so the repository's own instruction files apply.
A gate starts in an empty folder beside the clone. In that layout the harness
treats `AGENTS.md` files in the pull request as file content.

While the box runs, the relay records the SHA256 of the text of the last answer
the upstream ended with `stop` in `<jobs>/<job>/final`. It cuts an answer with more than one choice and records
no digest for it. The box cannot reach
that file. The planner compares it with the hash of the final text it captured
and counts nothing on a mismatch or a missing file.

## What the host still owns

The unique container name is the box ID. Podman's own 1,800 second limit
ends the box in any case. WUWEI only signals the command. It never calls a container engine.

### One rule for the life of a job

`prepare`, a run and `box sweep` follow the same rule. A process removes only a job that it has claimed, and a
claimed job is removed unless it reaches its commit.

1. The claim is a lock on the job's name: one byte of the file `.lock` in the jobs folder, taken before the job folder
   exists and held until it is gone. It belongs to the open file, so every process that inherits the descriptor holds
   it, and it ends with the last of them. Whoever does not get the claim touches nothing. Under the claim `prepare`
   refuses a name whose folder exists, and a run refuses a job that is a link or has a `relay` folder, so each happens
   once. A run reads `meta.json` under the claim as well, so the job that it checked is the job that runs.
2. The launcher claims the job and only then forks a worker in a session of its own. Both hold the claim from that
   moment, and nothing has been made before it. The worker does the work. The launcher waits and passes the worker's
   exit code on. In its own session the worker is out of reach of a kill of the launcher's process group, and a
   terminal on stdin cannot stop it.
3. A signal only leaves a note. Nothing acts on it but the look that the worker takes between its steps: one `poll`
   call that sees a signal to either process, a closed reader of stdout, a lost client and a lost launcher. The
   worker's last look, when the work is done and the box is gone, is the commit. Until then every end removes the box
   and the folder, and the launcher does not exit 0. After it nothing removes the job, and the launcher exits 0
   whatever arrives. Rule 5 has the one exception: a worker that is lost after the commit.
4. The worker is the parent of every child, and every child runs the same way: git, each engine call (`create`, the
   attached `start`, `rm`, `container exists`) and the two tools that remove the folder. A wrapper leads the child's
   process group and holds the claim, and shares it with its command. The attached start alone gets none of it: the
   engine's monitor would inherit it and keep it while the box lives. The wrapper passes SIGTERM on to the group and
   kills the group five seconds later, or at its deadline if that comes first: 1,900 seconds for git, the attached
   start and the removal of the folder, 120 for the other engine calls. It never ends by itself. It reports the exit
   code of its command and waits, and its parent then kills the whole group, so no helper outlives its command. The
   kernel sends the wrapper a SIGTERM when its parent is lost, and then it kills the group itself. On a signal or a
   lost client the worker ends a fetch or a create by SIGTERM and the attached start by SIGKILL. Then it removes the
   box, and the folder last.
5. If the worker is lost, the launcher waits until every child of the worker is gone, removes the job itself and
   exits 1, also after the commit. If the launcher is lost, the worker does. If both are lost, the children end the
   same way, the folder stays and `box sweep` finds it. Sweep claims a job only when nothing has touched its folder for
   an hour, looks at the age again under the claim and removes the box first. With an hourly timer that is the first
   turn after that hour, so up to about two hours after the loss. A job whose launcher was killed right after the
   commit is a kept job that nobody collects, and sweep takes it too. Only a claim that someone holds makes sweep skip
   a job. After any other failure, an engine that cannot be started included, sweep goes on to the next job and exits 1.

A box or a reviewed commit decides what is in the folder: closed folders, paths over 4,096 characters, any depth and
any number of folders side by side. The launcher opens each closed folder with
`find <folder> -type d ! -perm -u=rwx -execdir chmod u+rwx {} \;` and then removes the tree with `rm -rf`. Neither
follows a link. Both run with the claim and a deadline like every other child. `chmod -R` is not used: the one of
uutils coreutils 0.10.0, which Ubuntu 26.04 installs, fails on such paths. This pair is tested with GNU findutils and
GNU `rm`, which Ubuntu 24.04 and 26.04 install.

After exit 0 the planner collects `final` and, for a builder, the
single `out/work.bundle`, then the host removes the job folder or leaves it to `box sweep`. After any other exit
nothing is left to collect. A builder
commits locally and runs `git bundle create /out/work.bundle refs/heads/work ^<base>`
with the bound full base substituted. A gate uses archive copies in scratch and
returns text only. Keep the [import and receiving checks](contracts/harness-adapter.md#publication)
on the planner side.

The `/tmp` scratch is memory. Its 2 GB limit counts toward the 6 GB container
limit, which leaves 4 GB for the harness and the tests. Size both for the
project. `/dev/shm` is a separate 64 MB tmpfs so that test suites using shared
memory work with a read-only root. On SELinux hosts label the private mounts
for that job before use. Never disable host protections to make the example run.

The relay accepts one path, streaming chat requests under 10 MB with a known
set of fields, the pinned model and effort, function tools only, and messages with a known set of keys and text
only. An image or file part would let the box name a URL for the provider to fetch, and OpenRouter
[takes a new effort inside a message](https://openrouter.ai/docs/guides/best-practices/reasoning-tokens). The relay
forwards no incoming headers, follows no redirects, adds the fixed policy
last and cuts an answer that contains the key. Podman keeps no log of the stream. Qualify the field list per
provider package and model: a client that sends an unlisted field gets 403 on
every request. Code in the box can spend the allowance, make the job fail and
send supplied data to the model. Model access is disclosure.

Code in the box runs as the same user as the harness. It can replace the
in-box forwarder or write to the harness's output. The `final` digest exists so
that neither yields a counted verdict. See the [credit standard](plan.md#credit-standard)
for what that leaves open.
