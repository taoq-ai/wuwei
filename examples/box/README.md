# Reference box for one Linux host

A tested implementation of the [box command](../../specs/harness-adapters/contracts/harness-adapter.md#host-command)
for rootless Podman and OpenRouter. It runs one OpenCode seat per container, with no network except a relay
to one pinned model route. WUWEI does not import it. WUWEI only calls the folder that `WUWEI_BOX` names.
The [reference page](../../specs/harness-adapters/podman.md) explains the design and what the host still owns.

| File | Use |
|---|---|
| `box` | The launcher: `prepare`, run, `sweep`, and the relay |
| `Containerfile` | The seat image: OpenCode v2.6.6, Git, rg, socat, Python and pytest |
| `profile.json` | A sample: image, endpoint, models and provider policy |
| `qualify.py` | Runs the tests, then one live builder and gate, then writes `qualified.json` |

No live OpenRouter run has been done with these files. Until `qualify.py` passes on your host, `box` refuses
to start a seat.

## Install

You need Linux with cgroup v2, rootless Podman (tested with 4.9.3) with subordinate IDs, `XDG_RUNTIME_DIR` set
for the user, Git, Python 3.11 or newer, openssl and pytest. On SELinux hosts, label the job folders first.

1. Build the image and read its digest. Add your project's offline dependencies to the Containerfile first.

   ```text
   podman build -t localhost/wuwei-box examples/box
   podman image inspect --format '{{.Digest}}' localhost/wuwei-box
   ```

2. Make a folder outside every repository and jobs folder. Copy `box` and `profile.json` into it from the
   revision you reviewed. Put the digest in `image`.
3. Create an OpenRouter key with a credit limit and an expiry. Save it as `key` in that folder with mode 600,
   or link `key` to the file that holds it. It is never an argument or an environment variable.
4. In the OpenRouter privacy settings choose "ZDR only", and turn off default plugins and input/output logging.
5. Run `python3 examples/box/qualify.py <folder>` from the checkout.
6. Set `WUWEI_BOX` to the folder. Run `box` with a private jobs folder as the working directory, on a disk
   with a quota.

Changing `box`, the image, the endpoint, a model or the policy needs a new qualification.

## Use

```text
box prepare <job> <role> <repository> <base> <head> <brief-sha256> <config> [<data>]
box <job> <profile> <role> <head> <model>
box sweep [<seconds>]
```

The first two are the contract's. After exit 0 the job folder holds `final`, `route` (one line per answer with its
OpenRouter routing records) and, for a builder, `out/work.bundle`. Collect them and remove the folder. After any other exit
there is nothing to collect: the box, the relay and the job folder are gone.

Code in the box wrote everything in `out/`. Check that `work.bundle` is the only entry and a regular file, not a link,
before you open it. The folder can hold closed folders and very deep paths. Leave its removal to `box sweep`, or run
`find <folder> -type d ! -perm -u=rwx -execdir chmod u+rwx {} \;` and then `rm -rf`. `chmod -R` is not enough: the one
of uutils coreutils 0.10.0, which Ubuntu 26.04 installs, fails on paths over 4,096 characters.

The launcher runs each job in a worker process and waits for it. Whichever of the two is left removes the box and the
job folder, so that also works when the launcher is killed with SIGKILL or its client disappears. The
[lifecycle rule](../../specs/harness-adapters/podman.md#one-rule-for-the-life-of-a-job) says who may remove what. The
jobs folder also holds one file, `.lock`, which carries the claims. Leave it there.

Three things stay until `box sweep` runs: a job that was prepared and never run, a finished job whose launcher was
killed right after its commit, and a job whose launcher and worker were lost together, for example when the host
stopped. In the last case the box can run on until its 1,800 second limit. `box sweep` removes job folders, and their
boxes, that nobody holds and nothing has touched for an hour. Run it from an hourly timer and at boot, and such leftovers last
at most about two hours. `box sweep 0` takes every job that nobody holds, prepared and uncollected ones too.
Run `box sweep` from the workspace root to sweep both the current folder and the matching job in each
`.wuwei/cache/seat-<job>` folder. Sweep skips links and leaves the seat folder and saved results in place.

## Import and publish a builder result

Use the reviewed checkout on a trusted Linux planner host. Only run this after verified shutdown,
sealing and release of the immutable output. Take the SHA-256 from the release receipt. Take the
source, full base OID, workspace with its config, allowed and protected globs, destination and
expected old OID from the assignment made before launch. Never read them from the job.

Run from the checkout in Bash. Quote each path pattern. Repeat `--allow` and `--protect` as needed.
Patterns match the whole repository-relative path and `*` includes slashes. The workspace's
`owner_paths` also apply. Pass the released folder exactly as `wuwei seat join` left it.
The importer accepts `work.bundle` alone or beside a regular, single-link `report` and ignores
the report contents. The box itself must still leave only `work.bundle` in `out/`.

```bash
check=(python3 -I examples/box/import_bundle.py "$released/work.bundle" "$source" "$base" "$digest"
       --workspace "$workspace" --allow 'src/*' --protect 'src/private/*')
checked=$("${check[@]}") || exit 1
```

Recheck the assignment and release before proceeding. Choose a trusted local bare repository
or one GitHub repository over HTTPS. Run the following replay on the planner host first.
Keep the canonical local path or GitHub repository name and the reviewed SHA-256 of `/usr/bin/git` in the
host qualification, separately from the assignment. Withhold publication if the binary, receiver
settings, transport or hook installation changes. Use a private, executable temporary filesystem
with a disk quota. Only direct branch refs and a fixed default branch are supported.

```bash
python3 -m pytest -q tests/test_import_bundle.py tests/test_publication.py
```

Use exactly one of `--qualified-local` and `--github` with `--publish`, and omit both for a check alone.
Use a full destination such as `refs/heads/feat/note`. Use forty zeros only for expected absence.
The second invocation repeats import, checks the OID, runs WUWEI's push door and compares the
advertised old value in the pinned hook. It checks the update status and reads back the head.

```bash
"${check[@]}" --qualified-local "$approved_path" "$git_sha256" --publish "$checked" "$url" "$dest" "$old"
```

For GitHub, qualify the host's Git installation, HTTPS transport and executable credential
helper first. Confirm the writer can update only the intended repository and cannot write
to its default branch. A single push depends on the receiver closing each connection when
asked. If it keeps a connection open, libcurl can repeat a push after a lost reply.
Before any push, check with an anonymous read of a public repository on the planner host.

```bash
GIT_TRACE_CURL=1 git -c http.version=HTTP/1.1 -c http.extraHeader='Connection: close' -c credential.helper= ls-remote https://github.com/OWNER/NAME.git
```

Require `connection: close` in every response and no `Re-using existing connection` in the
trace. For a private repository, the same anonymous read returns 401 and that response
must also show `connection: close`. Stop if either check fails.

Then try a throwaway branch on GitHub. Keep the default branch fixed during publication. A missing or
unreadable symbolic HEAD stops publication.

Supply the qualified name as `OWNER/NAME` and compare against the assignment's exact
`https://github.com/OWNER/NAME.git` URL. Use an absolute helper path containing only letters,
digits, underscores, dots, slashes and hyphens. The helper must work with a scratch HOME,
without terminal prompts, and arrange any required access itself. Git asks it for credentials
only for this URL after the checks pass. Never put a token in the URL or command.

```bash
"${check[@]}" --github "$repository" "$git_sha256" "$helper" --publish "$checked" "$url" "$dest" "$old"
```

Only open or update the draft after success. On any uncertain result inspect the branch before
retrying. Never adopt a new old value automatically. Gates, CI and review still apply.

Git treats a mode-only change from 100644 to 100664 as equal. It passes import and leaves the checkout unchanged.

The example accepts linear SHA-1 history. It scans both sides of each change with WUWEI's secret
patterns and workspace canary. Unknown secret formats can pass. Limits are 45 seconds, 64 MiB per
bundle or changed blob, 256 MiB per written file and 512 MiB of address space per process.

The local and loopback HTTPS tests pause before push and inside the hook. They cannot detect a change away and back.
They do not qualify the live GitHub transport, the host's release decision or a live box.

## The provider policy

`box` refuses a profile unless its policy has one provider in `only`, `allow_fallbacks: false`, `zdr: true` and
`data_collection: "deny"`. The relay adds the policy to every request, after it has checked the request against
its field list. The box cannot send these fields itself. Checked against the OpenRouter documentation on 2026-12-22:

- [Provider routing](https://openrouter.ai/docs/guides/routing/provider-selection): `only`, `allow_fallbacks`,
  `data_collection` and `zdr`. A base slug such as `fireworks` covers that provider's regions. If nothing fits, the
  request fails with 404.
- [Zero data retention](https://openrouter.ai/docs/guides/features/zdr): `zdr: true` can still use Safety Retention
  endpoints unless the account says "ZDR only". `qualify.py` fails if the provider has such an endpoint for the
  model. Flagged child abuse material may be kept in every case.
- [Provider logging](https://openrouter.ai/docs/guides/privacy/logging) and
  [data collection](https://openrouter.ai/docs/guides/privacy/data-collection): training opt-out and OpenRouter's
  own logging are account settings too.
- [Plugins](https://openrouter.ai/docs/guides/features/plugins): account defaults apply to every request, and `zdr`
  does not cover plugins. The sample turns web search off. Keep the others off in the account.
- [Model fallbacks](https://openrouter.ai/docs/guides/routing/model-fallbacks) need a `models` list, which the relay
  refuses.
- [Router metadata](https://openrouter.ai/docs/guides/routing/routers/router-metadata): the relay asks for it, and
  `route` keeps it for the host.
- [Limits](https://openrouter.ai/docs/api-reference/limits): `GET /api/v1/key` shows the key's spend cap.

`require_parameters` is not in the sample. OpenCode sends `max_completion_tokens`, and most endpoints list only
`max_tokens`, so it could exclude every provider. Whether OpenRouter treats the two as one there is unmeasured.

## Tests

`python3 -m pytest tests/test_box.py tests/test_relay.py tests/test_provider.py` runs from the checkout. On Linux
with openssl the relay, `prepare` and the lifetime tests run without Podman, on a stand-in engine. The tests in real
boxes are skipped until `BOX_IMAGE` holds the digest reference of your image:

```text
BOX_IMAGE=localhost/wuwei-box@sha256:<digest> python3 -m pytest tests/test_box.py tests/test_relay.py tests/test_provider.py
```

They use a scripted provider and a synthetic key. `qualify.py` runs the same tests without any inherited pytest or Python
setting, fails unless every case ran and passed, and then does the live part:

1. Both the spend cap and remaining credit are positive finite numbers. The provider serves each model without retention.
   A request for another provider gets 404.
2. A builder commits and returns one bundle. A gate returns exactly the requested PASS line and the probe result on the next line.
3. Each final text matches the relay's digest, and each answer carries its own record of the pinned provider.
4. The key is in no output, no job file, and no file, environment or command line of the running box. A look into the
   box counts only if everything could be read. The looks repeat until the box ends, and nothing is seen between two of them.

It writes `qualified.json` only for `openrouter.ai` with the system's certificates, and deletes the old file first.

## Uninstall

Unset `WUWEI_BOX`, stop the seats, run `box sweep 0` in the workspace root or standalone jobs folder,
revoke the key, and delete the installation folder and the image (`podman rmi localhost/wuwei-box`).

## Limits

- Code in the box can spend the key's allowance and send whatever it was given to the model.
- Removal takes long for a very deep tree and for many closed folders: a chain of 40,000 nested folders took seven to
  eight minutes on the test hosts, and each closed folder costs one `chmod` process: 20,000 of them took 21 seconds. The
  job stays claimed meanwhile, for 1,900 seconds at most in one turn. A quota on the files of the jobs folder bounds it.
- `read`, `glob` and `grep` refuse `/input/data`, because the config allows only the clone. Review data is readable
  with `shell`.
- The box can read, and so can send to the model: the host user's group name in `/etc/group`, the paths of its job folder and
  of the image store in its mount table, the kernel command line, and the machine's DMI fields in `/sys`, which hold the
  instance ID on a cloud host.
