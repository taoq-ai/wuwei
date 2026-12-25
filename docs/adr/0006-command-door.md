# 0006. Can WUWEI control a new harness from outside?

Date: 2026-12-25
Status: proposed, the owner decides

## Decision

**Bring a new harness in as an unattended builder or reviewer, in the box,
with every outward action through one door. Keep the hooks where they run
today, and for planners and people who work in a harness themselves.**

WUWEI can start a harness it has no code for, resume its work, record its
questions and hold its hand-back. It cannot yet do this with every rule as
strong as today, so nothing moves off hooks now. A role moves only when each
of its rules has been measured as equal or stronger.

| Who | Can control move outside? | What blocks it |
|---|---|---|
| Unattended builder | Yes, after more work | The shared list below |
| Unattended reviewer | Yes, after more work | The shared list, and review files it cannot change (G837) |
| Unattended planner | Not yet | It can restart, but compaction (H989) and native questions and launches (H1016) are invisible |
| Person in the harness | No | Permission mode (G549) and live tool events (H1016) |

Both unattended roles need all of this before their work earns credit:

* grants and settings the seat cannot change, checked by the host (S30, G770)
* the ledger and other records kept outside the box (G763, G803)
* a report of each tool call that shows it finished (S62 to S105)
* a second run from clean inputs whenever a hand-back is refused, because
  tests may have used the refused files (G765, G837)
* no start on an authorization that has aged (H1107)

## Context

The [rule table](../../specs/outside-control/rules.md) separates design
from trial coverage. Of 281 rows, 218 can use the same judgment, 10 gain
stronger evidence and 16 harness proofs become redundant. Seven judgments
come later and 30 lose information. **32 rows ran, 249 were read.**
These counts include individual checks within the same request.

The 30 lost rows are five different things:

* Seven judge a command or call as it is typed (G435, G678, G731, G740, G797,
  G916 and a launcher that fails after the start). Most of what they protect
  is a door, and a box without a login or a network has none to reach. They
  also refuse local acts: a commit with a machine's sign-off, a change to
  settings or records. Outside, such an act can happen and be rewritten before
  the hand-back, and nobody sees it. It stays in a copy WUWEI throws away or
  checks, but the refusal itself is lost, so these hooks stay wherever local
  acts matter.
* Four are for the box to settle: fixed settings, read-only review files,
  its own grants, and records kept outside (G770, G837, S30, G803).
* Eleven need the harness to report its tool calls: complete output, order,
  end reason, cost and traces (S62 to S105, H26, H477, H737). A harness that
  cannot report them can advise, but its work earns no credit.
* Seven concern live sessions and messages (G549, H790, H803, H989, H1016,
  H1099, H1128).
* One is advice about scratch copies (G717).

## Measured

### A harness unknown to WUWEI

Goose 1.64.0 ran headless against a scripted local model. No WUWEI
runtime line names it. The driver sent session orientation and item state
on stdin and read JSON back. It restarted with saved state after each exit.

The plan produced one recorded scope question with a fixture answer.
The driver applied the expected one-line fix and tested 2 + 3. The first
review lacked the acceptance quote. `hook.missing_quotes` held it until
the fourth launch returned the quote. No native resume, verified human
answer or verdict attestation was tested.

The planner repeated all four launches in a digest-pinned Python 3.12
slim image with a read-only root, writable disposable copy, networking
disabled, all capabilities dropped and one model socket. The toy workflow
worked under those flags. No breakout test, resource limits or provider
login were involved. This does not qualify the [reference box](../../specs/harness-adapters/podman.md).

### Outside checks against the existing rules

Ten local GitHub fixtures ran full `evidence.gaps`, `ready_door` and
`merge_door`. Each door held eight and allowed two. All 19 paired hook
decisions matched. The remaining body rewrite case ran directly. An open
thread held only merge. Missing checks held both.

The reference importer accepted clean work and refused a protected edit,
wrong bundle branch, protected generated file and synthetic secret removed
in a later commit. A stale plan digest, active andon, second planner claiming
a reserved item and empty success all held. The planners ran sequentially.
A synthetic secret stopped before a recording list. Real relay filtering
remains unmeasured.

### One decision before three recording servers

Local and boxed runs agreed on all 42 cases. The outside driver sent
seven actions to GitHub, GitLab and Linear stand-ins. All 21 positive cases
reached only the intended recorder. All 21 negative cases stopped before
a write. No remote service or credential participated.

| Action | Required in this trial | Allow ms | Refuse ms |
|---|---|---:|---:|
| Publish | Complete builder item | 2.39 / 4.08 | 2.02 / 3.14 |
| Ask for review | Passing check | 2.37 / 3.90 | 1.98 / 3.20 |
| Merge | Passing check | 2.43 / 3.61 | 2.10 / 3.33 |
| Change protection | Owner flag | 2.51 / 3.62 | 1.99 / 3.13 |
| Change ticket | Approved item | 2.52 / 3.80 | 1.98 / 3.13 |
| Release | Merged flag | 2.48 / 5.21 | 2.08 / 3.19 |
| Deploy | Owner flag | 2.42 / 3.76 | 2.04 / 3.14 |

Local median / p95 including HTTP and ledger append, 20 timed rounds
after one warm-up, 60 observations per cell pooled across servers.
A longer ordered run rose from 1.43 to 26.28 ms median as the ledger
grew. Host and order were confounded. Real evidence reads remain untimed.

Publish reused `plan.builder_problem`. Review and merge reused
`evidence.ci_gaps` and `blocking` on supplied checks. The remaining four
are hypothetical prerequisites. None of these short tests implements a
complete publication policy. A new refusal needs a design decision.

## Read from the contracts and public APIs

[Estimated connector costs](../../specs/outside-control/rules.md#counting-assumptions)
are **230–350 Python lines for GitLab** and **70–135 for Linear tickets**.
GitHub has 174 lines of functions in `gh.py`. Twelve functions in
`evidence.py` reference the host module. Share policy, map the facts.
Configure project, credential scope, supported actions and evidence mapping.
Refuse unsupported actions.

* GitHub supplies [PR state and head](https://docs.github.com/en/rest/pulls/pulls),
  [reviews by commit](https://docs.github.com/en/rest/pulls/reviews),
  [check runs](https://docs.github.com/en/rest/checks/runs) and
  [protection](https://docs.github.com/en/rest/branches/branch-protection).
  WUWEI also reads rulesets, threads, files and local verdicts.
* GitLab [merge requests](https://docs.gitlab.com/api/merge_requests/)
  expose draft, SHA and head pipeline. Verify [approvals](https://docs.gitlab.com/api/merge_request_approvals/)
  against the reviewed version, [protected branches](https://docs.gitlab.com/api/protected_branches/)
  and [external checks](https://docs.gitlab.com/api/status_checks/).
  A green pipeline alone cannot prove all required checks ran.
* Linear [issue mutations](https://linear.app/developers/graphql) can change
  tickets. A [linked PR](https://linear.app/docs/github-integration) still
  needs its code host for head, reviews, checks and protection. Route code
  actions to that host or refuse them.

## How to build the next seat steps

Keep the [host contract](../../specs/harness-adapters/contracts/harness-adapter.md#host-command).
Move the [example's](../../examples/box/box) launch argv (56), config path,
grant mapping (206–227), environment (397–399) and output format selector
into a qualified installation profile. Keep grant checks and charter policy
in code. At this revision `seat.py` admits jobs. Launch lives in the example.
Estimated profile size falls from 30 to 24 lines, file total 238 to 232.

**Collect with a validated event reader. Publish from a sealed result.**
Keep `seat.result` (50–115) for the current format. The box can prove
launch, output bytes, exit and teardown. Plain output plus exit cannot
prove tool completion, truncation, call order or a terminal answer.
Require equivalent evidence from each new format before granting credit.
Keep publication independent of events. Recheck target, digest, verdict
or bundle and expected destination before any write.

## Alternatives

[Hooks, PATH, MCP, ACP and a model proxy](../../specs/outside-control/rules.md#what-each-alternative-sees)
see different parts of the workflow. PATH matched all 77 selected cases
in each of three harnesses but left all shell checks in use. Gateways see
submitted requests. Only live events show local tool use and user interaction.

## Consequences

Discarding private commits costs rework without touching the owner's tree.
Discarding a changed file cannot repair a review computed from it. Freeze
review inputs. Check model traffic before forwarding. Vendor connectors,
attached phone and desktop clients and non-Linux hosts remain unmeasured.

1. Finish the boxed seat for the first harness. Keep its launch command,
   settings, grants and output format in the installation, not in the code.
2. Add a second harness with a new installation and one output reader (the
   first is 66 lines). Until its rules are measured, it advises only.
3. Put a second code host behind the door. The estimate for GitLab
   (230 to 350 lines) does not fit in the 322 lines left of 6,600 once the
   boxed seat takes its planned 330, so it needs
   its own decision on where connectors live.
