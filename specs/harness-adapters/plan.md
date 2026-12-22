# Implementation Plan: WUWEI harness adapters

Branch `spec/harness-isolation` | 2026-12-22 | [Spec](spec.md) | [Contract](contracts/harness-adapter.md) | [Tasks](tasks.md)

## Staging

References A1-D5 below point to the [2026-12-22 measurements](research.md#measurements-2026-12-22).
Any code run for a seat can oppose the planner's decision or impersonate a report.
A2 showed both failures. Separate work that needs no code from work that needs no trusted report.

| Option | Useful work and boundary | Reliance on OpenCode | Net runtime estimate |
|---|---|---|---|
| Stage 1 first | Independent inspection and arch credit on Linux. No tool runs seat code. | Pinned reader inventory, discovery and JSON events, C1-C3. | 226 |
| Zero tools | Portable second opinion on a supplied packet. Cannot follow a new caller. | Must prove empty inventory and no helper or implicit context. | Saves 24 profile and 22 export lines before packet handling. |
| Stage 2 builder | Build and test in a host box. Import untrusted commits. | C4 needs only a headless builder and standard Git. | 0 in WUWEI, host work separate |
| Stage 2 executing reviewer | Pre-use decisions for quality and security if A4 holds. | Private spawn behavior and server integrity unresolved. | Earlier ACP design estimated 395 + 284 for both stages, before host work. Reprice after proof. |
| Everything together | Delays useful reviews behind an unproved execution boundary. | Inherits A4 even for the first release. | Earlier 679 lines already exceed the shared allowance of 426. |

Choose the first row. On hosts without Landlock keep existing routes. A possible fallback
is a planner-packed diff and graph-selected files on stdin with `*` denied. No tree, path
grant or follow-up reads. Test every wire request, discovery after prompts and cold-start
helpers before offering it as advice. A missing file can hide a consumer. Never silently
substitute that packet for a gate or run the three readers unconfined.

## Selection and admission

Implement [selection](spec.md#seat-harness-selection) as a read-only
`wuwei config --harness <role> <tier>` lookup in `__main__.py`. Inspect `ws.raw_config`
before filtering. Return the matched harness without `use `, `unset` only for two absent keys,
and an error for malformed input. Leave both model filters and the seven keys alone.
The planner uses its known host, handles prose defaults and records any authorized
switch in the brief. No new host detector, switch command or ledger type. D3 rules out guessing
from inherited markers. Keep native and companion launches intact.

At the shared `guards.pre_tool` Bash branch require a string `command` before calling
`bash`. Refuse missing or other types without coercion or echoing the input. Preserve
valid strings exactly. [Q2 on #1363][first] exposed the array case.

For OpenCode the planner calls `wuwei seat opencode` with the brief on stdin. The trusted
planner supplies role, item, repository, PR or pushed branch, full head, model setting
and any measurement record separately from reviewer output. Reuse `hook.launch_problem`
for the Agent-shaped brief, item, holder and verbatim acceptance lines. Require one
matching role and item. Resolve the authorized ref in the assigned repository and check
the full SHA. Fail closed on unreadable evidence. A review has no builder lane check.

Limit the entry to primary architecture and goal reviews. Goal always returns advice.
Use the reviewed grants in `agents/allowlist.json` intersected with exactly the three
readers. Refuse an incomplete intersection, a wider requested profile, builder, executing
role, extra tool, arbitrary arguments or untested provider. Never accept a tool list from
a model row. Ship no execution flag, ACP client, auto mode or container launcher.

## Reader profile

Use one dictionary in `cli/wuwei/seat.py`. A later compatible harness adds a tested row
for binary pins, argv, charter and config template, tool names, environment and event
fields. Selection uses the table alongside the two existing routes. Keep role eligibility,
isolation, publication and evidence shared. A new protocol needs its own review.

| OpenCode v2.6.6 entry | Required value |
|---|---|
| Command | `opencode run --standalone --format json --agent <role> --title <t> --model <provider/model#effort>` with fixed title, argument vector and stdin brief. |
| Role | Reuse `agents.render` charter bodies from the installed plugin. Set the named primary and default agent. Replace native write, retry and hand-back directions with final text only. Keep the verdict grammar. |
| Permissions | In order, deny `*`, allow `read`, `glob`, `grep`, then allow `external_directory` only for `<export>/*`. Set the same rules globally and on the agent. The last rule scopes paths and adds no tool. |
| Global config | Read-only, outside writable trees. Deny `plugin.use` on all resources, restrict `provider.use` to the pinned provider, no MCP. Set `plugins` to `["-opencode.provider.ollama","-opencode.provider.lmstudio","-opencode.provider.vllm"]`. Set `snapshots`, `lsp`, `formatter` false, `update` to `disable`, `share` to `disabled`. |
| Environment | Set `OPENCODE_DISABLE_PROJECT_CONFIG=1`, `OPENCODE_DISABLE_CLAUDE_CODE=1`, `OPENCODE_DISABLE_FILEWATCHER=1`, `OPENCODE_DISABLE_MODELS_FETCH=1`, `OPENCODE_RIPGREP_PATH` to pinned rg. PATH contains only pinned helpers and excludes Git. Fresh HOME, XDG data, cache, state and temp, XDG config points at the read-only config. |
| Completion | One `sessionID`, `part.messageID`, `text`, `step_finish` and `reason` as in C1. Use [planner capture](#attestation). |

In the reader charter, direct the primary to inspect the supplied plan and measurements
in place of running shell probes. Arch returns one complete verdict as final text with
no path. Goal returns observations and lists probes it could not run. Preserve native
charters and their execution duties.

Verify absolute executable and rg digests against the tested entry. Require a trusted host
installation with no config overrides or dynamically loaded packages. Start with a clean
environment, a narrow short-lived model key and no other credentials, inherited project
settings, session handles or unrelated descriptors. Use a fresh private run directory
outside any checkout, with no instruction, skill or Git ancestors.

1. Make an empty planner-owned launch directory and an export **beside** it. Run from
   the empty directory. C3 found a child export injected instructions after the first read.
   From trusted Git metadata use `git ls-tree -rz --full-tree <head>` and
   `git cat-file blob <oid>` for literal regular blobs (100644 and 100755). Validate
   relative components, create files exclusively, reject path collisions and skip links
   (120000), gitlinks and other nonregular entries. No checkout, filters or `git archive`
   substitutions. Keep the export immutable. Disclose omissions in the brief. If a
   required input is missing, withhold the gate. Supply the diff, plan extract, standards
   and evidence as delimited review data. Only provider-cleared material may enter.
2. Apply the C2 file-only Landlock profile to the child before exec, inherited by helpers.
   Use stdlib `ctypes` with the tested Linux ABI and no-new-privileges. Deny filesystem
   access by default. Allow read and required execution for pinned binaries, export,
   launch directory, config, system paths (`/usr`, `/bin`, `/lib`, `/etc`, `/sys`, `/proc`)
   and resolver directory. Grant writes only in private runtime storage and `/dev`.
   Keep the real home, workspace and planner state outside grants. Rules add together,
   so never grant a writable ancestor of protected input. Fail before delivering the brief
   on unsupported hosts, missing rules or any setup error. No TCP or seccomp claim here.
3. Keep the harness path rule too. C2 found a link could defeat that rule alone. OpenCode
   needs proc access. The harness refuses `/proc/self/environ` by external-directory policy
   and, with that policy opened, as binary. The kernel permits it. Process command lines,
   the model key and network remain reachable. Treat system paths and allowed text as
   potentially disclosed. Masking later cannot recall input. Use a host with separate
   egress controls if needed or decline the launch.

## Attestation

The record that counts is the planner's `attest` row in `.wuwei/ledger/<clone>.jsonl`.
The only eligible role is the runtime constant `sentinel-arch`. Every other role is
advisory at best, even with perfect verdict text. There is no role inference from prose.

1. For arch the planner supplies a separate head-bound record of commands and results for
   each budget the diff can move (lines, keys, dependencies), required guard or parser
   reruns, failure probes and mutant evidence under the [common rules](../../charters/_gate.md).
   Include counts, explicit inapplicability and permitted skips with reasons. The planner
   obtains execution evidence from trusted measurements at that SHA, outside this reader.
   Require a matching head and populated measurement sections before arch admission.
   Missing mandatory evidence requires a capable existing gate. The reader cites supplied
   results as such. Checking completeness of the work remains a review duty.
2. Bind a fresh job, planner session, role, item, repository, target, head, brief and
   measurement digests, pinned profile and actual launch arguments in planner memory.
   Record `seat.started` with job, session, role, item, head, requested model and effort.
   The stream carries no role, model or effort. Leave confirmed settings and provider
   resolution unknown.
3. Capture only that process's private stdout, separately from stderr, under an external
   deadline. Require EOF, exit 0 and a final `step_finish` with `reason:"stop"`. Join in
   order just the `text` parts with the last stop's `messageID` in the same session.
   Ignore reasoning, tools and earlier messages. Fail on malformed or mixed streams,
   ambiguous or empty completion, later unfinished work, provider errors, unexpected tools
   or failed tool events even on exit 0. Bound output and runtime. On cancellation or
   timeout terminate and reap the process group. Remove private files after the run.
   No file, database, replayed JSON or report path can substitute for live capture.
4. Mask secrets and canary before persistence. For arch require one strict verdict with
   unique fields, no path directive, matching Gate, Item, PR and full Head, `Breaking:`
   and the plan quotes under Probes. Recheck the target head and plan. Reject mismatches.
   The renderer requests text alone. The three readers can neither write planner files
   nor emit protocol events. The planner never parses text as a command or nested event.
   A misleading diff can still induce a bad PASS. Attribution proves who was launched
   and what came back, never the correctness of a judgment.
5. The planner selects `.wuwei/verdicts/<item>/arch-<sha7>.md` from bound values.
   Require a safe single item component. Use the first free suffix from -2 through -998
   if occupied. Reuse `ws.atomic_write`'s descriptor walk with exclusive publication
   in place of replacement. Never follow links or overwrite. Share `hook._verdict_problem`
   checks on the exact masked bytes, supplying the path internally. Bind SHA256, relative
   path, job as agent, role, item, target, head, verdict and confidence with
   `source=opencode`. Preserve ancestry, rewrite and supersession rules.
   Finish the job once and return the masked report once. On failed proof record
   `seat.unconfirmed` with a masked reason and grant no credit. A retry is a fresh launch.

## Builders

Adopt the [bundle contract](contracts/harness-adapter.md#boxed-builder) as a separate
host integration. The host or higher-level runtime provisions isolation and implements
the import checks. WUWEI owns the contract and existing planner doors. A builder has
no authority to answer questions, publish or attest. There is no approval channel to
protect inside the box. C4 demonstrated transport, leaving import safety to prove.

## Executing reviewers

Defer quality and security execution. A4 kept the client and ACP bridge outside and
confined only the server and all descendants through a wrapper at the bridge's executable
path. Ask upstream to let `opencode acp` attach to a specified, separately launched server.
This would remove the private lookup dependency. It would leave server integrity to prove.

Before reconsidering, repeat A4 on each pinned release and supported kernel. Verify
actual server identity and applied restrictions before any brief, including failed
wrapper and missing-control cases. Require Landlock ABI 6+, file and TCP rules, signal
and abstract socket scopes, Yama scope at least 1, no new privileges and seccomp against
alternate transports, local sockets and cross-process interference. Isolate the control
port from every allowed endpoint, proxy and helper. Measure UDP, DNS and credential
exposure. Keep project config off and immutable policies denying `experimental.tool.auto`,
`experimental.permission.save` and `plugin.use`. Deny first, then ask only for mapped tools.

The server still shares its domain with hostile code. Require the [E1 controls](tasks.md#deferred-execution)
for writable caches, database integrity, complete mediation and live report attribution.
Direct HTTP lost raw input in the permission event (A2). Reconsider it only after
correlating original tool parts, cwd, MCP, children and interrupted streams. A separate
account or container would need the same proof across helpers and inherited handles.
Moving the whole gate into the builder box supplies no such proof. Reprice after measurement.

## Constitution and runtime budget

Physical lines in `cli/wuwei/*.py`, Python 3.11+ stdlib, seven config keys. No daemon
or new policy engine. The 2026-12-21 approval covers 4,800 shared lines. Coordinate one
update of the still-4,400 test, design, constitution and AGENTS.md with the first build.

| Task | Added | Removed | Net | Basis |
|---|---:|---:|---:|---|
| R1 Selection and Bash | 16 | 1 | 15 | Raw lookup and CLI 13, typed dispatch replaces coercion |
| R2 Reader entry | 36 | 2 | 34 | Share charter assembly, static config and environment templates, grant intersection |
| R3 Admission and export | 50 | 0 | 50 | CLI and launch checks 28, literal tree 22 |
| R4 File profile | 24 | 0 | 24 | Fixed Landlock rules and checked syscalls, no policy parser |
| R5 Launch and completion | 36 | 0 | 36 | Timed subprocess 14, JSON stream and stop selection 22 |
| R6 Arch evidence | 70 | 3 | 67 | Binding and measurements 25, validation 23, exclusive write and shared finish 19 net |
| Stage 1 | 232 | 6 | 226 | R1-R6 including selection |
| B1 Box contract | 0 | 0 | 0 | Host implements and tests, planner uses existing doors |
| E1 ACP measurements | 0 | 0 | 0 | Research only, no executing runtime proposed |

4,348 at the design base plus 26 for #1394 gives 4,374. Stage 1 reaches 4,600.
Reserving 200 for the parallel planner host brings the projection to 4,800 exactly.
Recount after each item. Share existing code or defer shipment if the estimates slip.
Never trim boundary checks. No increase requested. Revert the affected build to roll back.

[first]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868
