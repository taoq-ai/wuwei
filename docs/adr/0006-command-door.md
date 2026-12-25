# 0006. Can WUWEI control a new harness from outside?

Date: 2026-12-25
Status: proposed, the owner decides

## Context

The owner wants the same workflow controls across harnesses and tools.
A box can separate the work from the owner's workspace. A door outside
can decide what gets published. Can those two controls replace live hooks?

## Decision

Keep the hooks. Try a new harness first as a second reader whose report
earns no gate credit. Keep its output outside the working tree and give it
no authority to act. Require a qualified box before using real work.

The [rule table](../../specs/outside-control/rules.md) compares 276 decisions,
checks, records and notices at 3402d22. Five component comparisons matched,
104 rows are weaker in the prototype and 167 are assessed by reading only.
**Every weaker or unmeasured row blocks the switch.** Even a perfect
publication check would come too late to prevent lost local work.

## Measured

### A harness unknown to WUWEI

Goose 1.64.0 ran headless with fresh homes, no login and a scripted local
model. No WUWEI runtime line names it. A Python driver called
`hook.session_start` on an empty workspace, sent state on stdin and read
JSON from stdout. It restarted the process with the open item and prior
results after each exit.

1. The planner returned a promise, acceptance and a scope question. The
   endpoint checked the question and recorded it once. A fixture answered.
2. The builder returned a one-line addition fix. The driver accepted only
   the expected source, wrote it in a disposable repository and tested 2 + 3.
3. The first PASS omitted the acceptance quote. `hook.missing_quotes` held
   it. A fourth launch supplied the quote and closed the toy item.

This tested restart from supplied state. It did not resume a native session,
verify a human answer, import arbitrary work or attest a verdict.
**Isolation was not measured.** Rootless Podman could not map user IDs.
The [reference box](../../specs/harness-adapters/podman.md) remains unqualified.

### One decision before three recording servers

Each of seven requests ran against GitHub, GitLab and Linear stand-ins
with one prerequisite present and absent. All 21 positive cases reached
only the intended recorder. All 21 negative cases stopped before a write.
The counts describe routing. No remote service or credential participated.

| Action | Required in this trial | Allow ms | Refuse ms |
|---|---|---:|---:|
| Publish | Complete builder item | 2.39 / 4.08 | 2.02 / 3.14 |
| Ask for review | Passing check | 2.37 / 3.90 | 1.98 / 3.20 |
| Merge | Passing check | 2.43 / 3.61 | 2.10 / 3.33 |
| Change protection | Owner flag | 2.51 / 3.62 | 1.99 / 3.13 |
| Change ticket | Approved item | 2.52 / 3.80 | 1.98 / 3.13 |
| Release | Merged flag | 2.48 / 5.21 | 2.08 / 3.19 |
| Deploy | Owner flag | 2.42 / 3.76 | 2.04 / 3.14 |

Median / p95 including local HTTP and ledger append, 20 timed rounds
after one warm-up, 60 observations per cell pooled across servers.
A longer ordered run rose from 1.43 to 26.28 ms median as the ledger
grew. Host and order were confounded. Real evidence reads remain untimed.

Publish reused `plan.builder_problem`. Review and merge reused
`evidence.ci_gaps` and `blocking` on supplied checks. The remaining four
are hypothetical prerequisites. None of these short tests implements a
complete publication policy. A new refusal needs a design decision.

## Read from the contracts and public APIs

Each mock connector took one Python line plus a registry entry and local
endpoint. Only the path and envelope differed. Real connector size is
unmeasured. Configure project identity, supported actions, credential
scope and evidence mapping outside the seat. Hold unsupported actions.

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

The [host contract](../../specs/harness-adapters/contracts/harness-adapter.md#host-command)
can share preparation, READY, relay, teardown and sealed import. Supply
pinned argv, brief input, final output, config location and provider settings
as host data. The [example](../../examples/box/box) still knows OpenCode's
command (56), grants and config (206–227) and environment (397–399).
`seat.profile` and `seat.result` encode its role and event semantics.
Plain output cannot prove tool completion.

### What each alternative sees

| Option | Rule groups and cost per harness | Personal login |
|---|---|---|
| Native hooks | G, Q and H events feed S, E and B. Map and test each event schema | Stays in native app |
| PATH | Part of G only. Install two names, delete zero runtime lines | Inherited environment |
| [MCP gateway](https://modelcontextprotocol.io/docs/learn/architecture) | Submitted G and Q actions can consult E. Configure client and tools. No local or stop events | Model login stays native, gateway needs separate tool authority |
| [ACP](https://agentclientprotocol.com/protocol/overview) | Some H and Q events. Test each client's capabilities. No guarantee of complete G or S receipts | Depends on agent authentication |
| Model proxy | Model traffic only. Map each provider protocol. Cannot confirm effects or answers | Requires supported routing and authorization |
| Box and door | Profile plus qualification and output validation. Can consult B and E. Loses live G, H and Q events | No personal login inside. Needs authorized relay access |

PATH matched 40 passes and 37 refusals on 77 selected routes per harness,
zero misses or new refusals in that subset. Added median / p95 ms over
200 pairs each for status, log and PR view respectively were Claude Code
38.8/40.2, 39.3/46.7, 44.2/59.6, OpenCode 41.0/51.8, 40.4/48.3,
44.4/57.3 and Codex 56.3/94.9, 51.2/84.8, 56.4/99.4 (planner rerun
under load). The common hook took 81.2/92.8 ms per tool call.

## Consequences

Hand-back can reject wrong-branch output, protected edits or secrets in
any imported commit, even reverted ones. It cannot undo a local commit,
repair work already computed from changed files or recall data sent to a
model. Require controls at write and relay time. Keep hooks for interactive
work. Vendor-hosted connectors and phone or desktop attachments need the
same authority and event guarantees. Non-Linux hosts need separate
qualification. None of these paths was measured.

1. Run the independent comparison on synthetic work as a test fixture
   (+0/−0 runtime). It can reject unsuitable harnesses today.
2. Qualify an advisory reader outside runtime (+0/−0). Compare reports
   with the existing reviewer. Keep all existing decisions.
3. Stop before integration. At 6,278 of 6,600 lines the planned box alone
   adds about 330, requiring at least eight deletions. The trial's 143 lines
   include fixtures. No safe runtime deletion was demonstrated. Replacing
   the 30-line profile and 66-line result reader would still owe their
   checks. Reconsider only with measured parity, qualified isolation and
   a counted replacement that fits the cap.
