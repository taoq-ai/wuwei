# Native gate evidence

The v2 child receives the encrypted token. In the public
[rust-v0.179.0 source](https://github.com/openai/codex/tree/rust-v0.179.0/codex-rs),
`core/src/tools/handlers/multi_agents_v2/spawn.rs` passes the message to
`agent_message_from_tool` (multi_agents_v2.rs lines 53-65). Direct plaintext and
code mode are exceptions. `core/src/agent/control/delivery.rs` preserves encryption.
`protocol/src/protocol.rs` lines 1063-1090 build an agent_message with a readable
frame and encrypted_content. `rollout/src/policy.rs` lines 93-113 retain that row.
The hook cannot inspect the sealed instructions. No account session files were read.

## Choices

Estimated net runtime lines include the shared v1, diagnostics and stop changes.
All three retain the Claude attestation tests (4) and pair v1 by call ID and returned
agent ID (2). The numbers below refer to the acceptance lines in plan order.

* Choose task_name, about 65 lines. A unique prefix and double underscore
  precede the folded plan ID. Resolve exactly one ID at launch (1). Compare
  the delivered token and require the latest child report to repeat item and
  head, checked against the file (3). A planner can put a different instruction
  inside the token. Only visible disagreements can be detected.
* A brief file named by the task, about 95 lines including safe reads and
  snapshot comparison, could meet 1 and the visible part of 3. The planner
  can point the child at a different file or change its contents between reads.
* SubagentStart, about 100 lines with pending launch state and context delivery,
  has session, agent ID and role but no call ID or task name
  (hooks/src/schema.rs lines 582-595). The planner can launch two gates of
  one role before either result. Alone it cannot guarantee 1 or 3.

For v1 check the readable launch against the child's own user input.
The launch can have namespace `multi_agent_v1` or none. The hook name
stays `spawn_agent` in either case (core/src/tools/registry.rs lines 1391-1396).
In multi_agents/spawn.rs the default fork_context is false. V2 defaults to
forking all turns. Require the inherited boundary unless the launch is fresh.
The initial implementation added 79 net runtime lines, replacing the path-only join
and the combined failure message.
A missing pair, conflicting fields or stale report leaves a reason. Keep the
existing verdict parser and quote checks. Test both transports through hooks,
compare routes and run the unchanged Claude suite. Owner review required.

## Nested spawns in rust-v0.179.0

The planner's first outside run confirmed the two v2 starts, the full-head
quality attestation and rejection of the wrong report item. Both v1 starts
were recorded but neither stop matched a direct call. All four v1 hook pairs
in the earlier rehearsal had matching inputs and an `exec-` ID. The following
is from the public tag under `codex-rs/`. No live rollout was opened.

* `core/src/tools/code_mode/delegate.rs:419-445` creates a UUID per nested
  call with the prefix from `code-mode-protocol/src/lib.rs:68`.
  `core/src/tools/code_mode/mod.rs:412-458` dispatches that ID and returns a
  code-mode result to the cell. The outer exec script and output are visible
  to the model. There is no separate nested spawn response pair to read.
  `core/src/tools/registry.rs:1274-1275,1358-1375,1391-1396` supplies the hook
  IDs, result and plain v1 hook name. Direct calls still produce a call and
  output retained by `rollout/src/policy.rs:93-113`.
* V1 emits a completed `CollabAgentToolCall` with sender, receiver, role,
  call ID, status and prompt (`core/src/tools/handlers/multi_agents/spawn.rs:194-233`).
  The message passes through unchanged for a single text input
  (`multi_agents_common.rs:200-221`, `core/src/agent/control.rs:766-770`).
* V2 sends the collaboration item only to analytics but emits a
  `SubAgentActivity` start with the call ID, child UUID and task path
  (`core/src/tools/handlers/multi_agents_v2/spawn.rs:45-85,169-199`).
  `multi_agents_v2.rs:43-65` emits completion and sends code-mode text in
  plaintext. `protocol/src/legacy_events.rs:452-462,659-661` maps the ID to
  `event_id` for the legacy activity.
* `core/src/session/mod.rs:3445-3475` emits ItemCompleted with the parent
  thread (`protocol/src/protocol.rs:2264-2267`). In `rollout/src/policy.rs:149,
  173-184,239-243,247-297`, paginated history keeps both completed item
  types. Legacy history drops the v1 completion and both legacy spawn events
  but keeps the v2 start activity. Require the event whenever retained.

Nested proof needs the two ordered hooks, the post's returned identity and
the opening brief after the fork. Hash the role, task name, item and brief
together. Never interpret a script or the text it prints as a spawn.
The model can choose a misleading brief. It cannot manufacture a matching
child by printing a call. A process with write access to the owner's records
or permission to run arbitrary hook invocations remains outside this guarantee.

## Gate review

Pair a direct spawn by call ID and returned child identity. A sibling may end
with a plain-text refusal. Only a matching result supplies evidence. Reject
duplicate IDs, multiple matches and unknown versions, history modes or fork
values. V1 defaults to a fresh context and v2 inherits all turns by default.
Code mode checks one session's ordered receipts and seat starts in the same
ledger snapshot. Each retry takes a fresh snapshot. A proven path identifies
the seat on the board even if the latest answer or brief check fails.

For readable messages compare the whole delivered brief. Use the item, role
and head to name a difference before falling back to a text mismatch. A
digest alone can establish equality but cannot identify which field changed.
Keep the launcher's inline and planned item rules. Check each stated item
against that choice and compare the delivered item with the recorded seat.
Use the same line reader for briefs and reports. Ignore block quotes, strip
list markers, table borders and paired emphasis, then read a field name,
a colon or cell border and one word. A table value must be a planned item,
known role or hexadecimal ID. Repeated values must agree even in fenced
examples. A report names exactly one verdict file with a plain line outside
code fences. Native, Claude Code and companion gates accept text after it.

## Cost on Linux

Ordinary shell PreToolUse, PostToolUse and Stop take no new import or plan
read. The new receipt code runs only on launches. Using the repository
latency fixtures, alternate which tree runs first in 60 pairs per event
after two warmups. Paired median differences in ms (branch minus main)
were -2.67, +0.48 and -0.44 respectively. The intervals between the 22nd
and 39th sorted differences were [-6.82, 3.82], [-1.05, 2.08] and
[-4.82, 5.44]. All include zero. The Stop p95 was noisier at 179 ms
versus 138 ms on main. This comparison does not certify the pinned CI limit.

Stream JSON lines, check ordinals throughout, retain relevant row kinds and
reuse parsed records within a stop until inode, size or modification time
changes. Wait up to two seconds between attempts in total, then check the stamps once more without sleeping. With `ulimit -v 524288` and a 15 s
timeout, two synthetic 64 MiB records of 8 KiB rows took 0.314 s and
167616 KiB peak RSS for a confirmed builder stop. One large padding row per
file took 0.355 s and 283228 KiB. A stale report took 2.12 and 2.17 s
respectively. RSS covers the process including fixture preparation. These
are sample costs, not bounds on arbitrary JSON. The default command timeout
is 600 s (`hooks/src/engine/discovery.rs:1095`).
