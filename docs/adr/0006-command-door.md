# 0006. Keep the shared shell check

Date: 2026-12-25
Status: proposed, the owner decides

## Context

Can programs named `git` and `gh` read the arguments the shell actually
passes and replace the harness checks? The test is preserving the
[doors](../design.md#7-the-doors) for a cooperating agent making ordinary
mistakes, within the [threat model](../../SECURITY.md).

## Measured at 3402d22

Each harness had a fresh home and a scripted model on loopback. One shell
tool call started a batch in a disposable repository. Bash ran each route
separately. Two PATH entries shared one Python file. It used `shlex.join`
on the expanded arguments because the common entry point `guards.bash`
takes text. Lower-level `git_push` and `gh_command` accept lists but omit
checks made before dispatch. Guard reads used the test fake and fixed
branch and PR data. Allowed calls used exec to reach recording stand-ins.
A refusal printed the reason on stderr and exited 2.

| Harness | Same pass | Same refusal | Missed refusal | Newly refused |
|---|---:|---:|---:|---:|
| Claude Code 2.1.358 | 40 | 37 | 0 | 0 |
| Codex 0.179.0 | not measured | not measured | not measured | not measured |
| OpenCode 2.6.6 | 40 | 37 | 0 | 0 |

These are binary outcomes against [recorded verdicts](../../tests/fixtures/routes.json)
at zero-based indices 1–15, 23–34, 38–79, 81–82, 84–87, 91 and 93.
The refusal groups were create 7, merge 9, push 9, ready 1 and other 11.
The first reason lines matched between both runs and direct Bash.
The other 243 routes, including all five asks, were not measured.
Codex rejected its sandbox socket directory before starting the shell.
No login or live remote was used. This compares the child processes,
without a second WUWEI hook judging the batch launcher.

Zero of the 40 ordinary passes changed. That sample cannot estimate how
many false refusals would disappear. There was no independently labelled
set of mistakenly refused work in this run.

### Milliseconds added per call, median / p95

| Caller | git status | git log | gh pr view |
|---|---:|---:|---:|
| Claude Code | 38.8 / 40.2 | 39.3 / 46.7 | 44.2 / 59.6 |
| Codex | not measured | not measured | not measured |
| OpenCode | 41.0 / 51.8 | 40.4 / 48.3 | 44.4 / 57.3 |
| Direct | 39.4 / 43.5 | 39.4 / 45.9 | 39.3 / 46.7 |

Linux, Python 3.12.3, one warm-up then 200 pairs per cell, alternating
order. Each sample subtracts a direct stand-in from a fresh process with
the check. The timer excludes model and shell startup. The timed programs
used the stand-ins without importing the test fake. The configured POSIX
PreToolUse command alone took **81.2 / 92.8 ms** for the Bash diff payload
from [hook_latency.py](../../scripts/hook_latency.py), 200 fresh invocations
after one warm-up. That is one cost per tool call. Two checked programs
already cost about as much, and an editor can start many without a tool call.

Direct tests preserved stdin, stdout, stderr, exit 17 and termination by
SIGTERM after exec. Missing setup stopped the prototype with exit 1 and
a missing target with 127. Signals during the check were not measured.

## Read from the design and code

### Missed work outside the two programs

| Operation | Why PATH has no decision | Where to judge |
|---|---|---|
| Ledger edit | The shell or an editor writes the file | Shell redirections and edit payloads |
| Secret in a curl request | A different client sends data | Shell leak check |
| File write in a default branch checkout | A local write needs no Git process | Edit or shell policy for the target. A local edit alone is distinct from a push |
| Merge requested through curl | The HTTP client owns the request | Host policy. No general HTTP merge parser is assumed |

These are coverage requirements, excluded from the measured totals.
Program lookup depends on the environment and execution context. A
tool hook sees the submitted text and structured tool events. Neither
interface provides a trace of every descendant or library operation.

The [host contract](../../specs/harness-host/contracts/planner-host.md)
and [shell observations](../../specs/harness-host/research.md#d3) specify
`CLAUDE_CODE_SESSION_ID`, `CODEX_THREAD_ID`, and for OpenCode
`OPENCODE_SESSION_ID` and `OPENCODE=1`. The two completed runs confirmed
presence of their respective session variables. Codex here is contract
only. `ws.caller` gives OpenCode precedence and treats conflicting native
markers as unknown. `ws.find` searches from the actual working folder,
including linked worktrees. That folder can differ from the event workspace.

A session marker cannot establish the seat, permission mode or a confirmed
owner answer. The hook supplies `agent_type` for ownership checks and the
permission mode for interactive settings requests. Session keys also
deduplicate PR advice. Ready needs the repository, PR number, draft state,
body, head, CI and workspace gate evidence (`ready_door`, 626–641).
A session ID alone proves none of them. The prototype ran without a seat
and treated asks as stops. It cannot deliver a prompt or record the reply.

A missing PATH entry leaves enforcement to whatever program is installed.
A broken entry stops even reads. Today's `hook._handle` records errors
and lets ordinary work proceed, while `door` keeps named doors shut.
A PreToolUse launcher failure before judgment blocks every call (exit 2).

### Options and runtime cost

Count whole functions from `def` through the last statement, including
internal comments and blanks. Removals are safe deletions today in
`guards.py / hook.py / gh.py`. Additions count implemented runtime lines.
Unbuilt integrations have no measured implementation size.

| Option | Removes | Adds | What determines the count |
|---|---|---|---|
| Current hooks | 0 / 0 / 0 | 0 | All harnesses already call one shell reader |
| PATH pair | 0 / 0 / 0 | 23 outside the three files, one symlink | Reuses the reader. Installation, audit and owner interaction still need work |
| Git pre-push | 0 / 0 / 0 | not measured | Sees resolved ref updates. Cannot replace force intent in `git_push` (40) or PR checks. Needs a ref reader and installation |
| Refusing credential helper | 0 / 0 / 0 | not measured | Judges a credential request with no PR head or ref update. Needs credential integration and leaves `gh.run` (15) |
| GitHub rulesets and branch protection | 0 / 0 / 0 | 0 for existing delegation | Already uses `_delegated` (8) and `gh.enforces_pr` (20). Unreadable proof retains local checks. `gh.required_checks` (7) still reads CI requirements |
| Model proxy | 0 / 0 / 0 | not measured | Sees proposed tool inputs before execution. Needs provider adapters and a service, outside the constitution. Cannot supply completion evidence |

The tempting deletion is 164 lines in `guards.py` from `_body_end` (2),
`heredocs` (28), `_joined` (3), `unread_assignment` (51), `segments` (38),
`_unwrap` (32) and `_staged` (10). Other writers, network clients and
infrastructure asks still need shell structure. Moving dispatch out of
`bash` (95) would move the Git block at 790–809 and the call at 812.
It would still need `gh_command` (91). MCP shares `create_door` (14),
`ready_door` (16) and `merge_door` (16) through `guards.pre_tool` (86).
Keep `hook.pre_tool` (32), `_handle` (22) and `door` (14) for decisions,
records and failures. The same host evidence still needs `gh.pr` (19).

## Decision

Keep the shared reader and existing host delegation. Keep session start,
seat launch and stop, owner questions and answer confirmation, file edits
and MCP calls in harness hooks. No repository migration is justified yet.

## Consequences

Reconsider after all three harnesses match the full corpus, independently
labelled ordinary work shows fewer false refusals, and there is a net
deletion with equivalent failure handling. A fast path must recognize
only proven read-only argument forms before Python startup, preserve
the common checks and send everything uncertain through full judgment.
Measure it against bare execution under editor traffic.

If those conditions hold, first replace duplicate Git dispatch in a trial
repository and delete its old dispatch block once parity holds. Then
replace the gh dispatch and delete its shell call once prompts and audit
work. Remove shell parsing functions only as the last other caller gains
equivalent structured events. Stop at any step that only adds code.
