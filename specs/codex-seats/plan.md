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
All three keep Claude checks unchanged (4) and pair v1 by call ID and returned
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
The implementation adds 79 net runtime lines, replacing the path-only join
and the combined failure message.
A missing pair, conflicting fields or stale report leaves a reason. Keep the
existing verdict parser and quote checks. Test both transports through hooks,
compare routes and run the unchanged Claude suite. Owner review required.
