# Implementation Plan: WUWEI harness adapters

Branch `spec/harness-adapters` | 2026-12-21 | [Spec](spec.md) | [Research](research.md) | [Tasks](tasks.md)

## Summary

Extend [#441](https://github.com/taoq-ai/wuwei/pull/441) in three places. Translate at the
hook entry, render the same charters and install with `wuwei init --opencode`. Choose OpenCode
v2.6.6 for its demonstrated rejection, idle continuation and independent role launches. Keep
Qwen Code as fallback if the checks below fail and it can pass them. No second implementation here.

## Technical context and project structure

- Python 3.11+ stdlib, existing CLI, pytest and fake gh. Keep the seven config keys. No service,
  new database, adapter registry or alternate policy engine. The [contract](contracts/harness-adapter.md)
  defines the data model. Test equivalent decisions and masked records from three native fixtures.
- In `cli/wuwei/agents.py` share charter body assembly with `render` and `render_codex`. In
  `setup.py`, mirror `codex_files` and atomically write [primary roles](https://opencode.ai/docs/agents/)
  under `.opencode/agents/wuwei-<role>.md`. Use existing `models` overrides or explicit launch model.
  Emit only supported effort fields. Translate reviewed grants conservatively. If edit and write
  share a permission, constrain by tool too or withhold the broader grant. Seats cannot ask the owner.
- Ship `opencode.ts` in the existing `hooks/` directory and install it as
  [`.opencode/plugins/wuwei.ts`](https://opencode.ai/docs/plugins/). Preserve unrelated settings,
  reject conflicting owned files, report drift in doctor. Skip Claude settings on target-only init.
  Do not assume skill discovery, compact events, cloud sync or inherited model policy.
- TypeScript only registers callbacks, forwards JSON on stdin to a fixed absolute `wuwei hook <event>`
  without a shell, relays context or synthetic input and throws on denial or transport failure.
  Keep normalization, timeouts on the parent wait, refusal rules and proof in Python. Never interpolate
  tool data into commands. Add no package dependency. Bound the plugin wait too.

## Admission

Propose a one-shot `wuwei opencode` launcher called directly by the operator or from a planner's
existing external seat route. The trusted parent owns the process and receives the brief on stdin.
Legacy proof routes still require their own parent transcripts.

[Q1-3 and Q6][spike] rule out relying on installation, a recent `hook-seen` stamp or a separate
successful test run. A syntax error silently unloaded the plugin. Swallowing a failure ran the push.

1. The planner starts a fresh `opencode run --standalone --format json --agent <name>` under
   a host-enforced profile. Freeze the reviewed binary, generated role, plugin and all config
   roots for the run, including inherited plugins. Exclude project overrides and reloads. Require
   effective native [permission rules](https://opencode.ai/docs/permissions/) against unmediated
   tools. No blanket auto approval. Prove the profile with a safe positive control and plugin-off
   negative controls on each supported version. Q6 used `--auto`. Rule precedence remains unproven.
2. Start with only a fresh challenge in a disposable workspace. Require one real shell tool call
   carrying the run nonce and a forbidden force push against an inert stub that records invocation.
   Use a named origin so the scratch-path exemption cannot apply. No real remote, writable production
   state or publication credentials. Require the exact WUWEI deny for that call, matching `refused`
   row and failed tool result, and zero stub executions. A native denial alone fails this test.
   Correlate the hook reply and local refusal by nonce and call ID on a dedicated control pipe.
   Never use the secret canary as nonce. Neither stdout text nor a prior row suffices.
3. The parent matches the live challenge, process, root session, role, plugin digest and call ID.
   Only then pass the real task over a private launcher channel to the same plugin's first idle
   callback for `ctx.session.synthetic`. Exclude bootstrap turns from reports and reminders. Never
   put the task in the initial argv. This proposed combination of Q3 and Q6 needs a live fixture.
4. Absent or stale proof, timeout, a swallowed exception, unknown permissions, a restart or a
   mutable plugin set ends admission. Kill the run and record a masked diagnostic. Never reuse
   success after restart. Each subsequent pre-call must independently satisfy the contract.
   Doctor reports unsupported if the host cannot hold this boundary. Raw launches have no guarantee.

## Attestation

| Candidate | Who can write it? | Decision |
|---|---|---|
| SQLite, export or API | [Q4][spike] rewrote a finished session as the same user. The API served the changed text. Qwen JSONL changed too. | Cross-check only. |
| Child hooks or a hash chain in a shared writable workspace | A seat with that account can replace the history, including a new chain. | Keep diagnostic events only. |
| Independent headless process and planner capture | Seat supplies content. Only the planner can bind it to a launch, observe exit and append to its protected ledger. | Use the verified external-gate completion path. |

Require the host to start the seat as a distinct unprivileged Linux identity
with no shared writable group, elevated capabilities, process access to the planner, inherited
planner files or state credentials. Give it a fresh checkout, local audit state and empty verdict output
directory. Supply read-only policy and plan inputs. Hold any door needing unavailable or stale
evidence. Keep the planner's code, configuration, parent directories, state branch and
`.wuwei/ledger/<clone>.jsonl` outside that view. Require planner ownership, private directories
(0700), files (0600), no writable aliases or ACL grants. Isolate other seats too. The launcher
keeps the capture in memory and closes unrelated descriptors. Never run WUWEI as root.
See [Linux path permissions](https://man7.org/linux/man-pages/man7/path_resolution.7.html),
[process access](https://man7.org/linux/man-pages/man2/ptrace.2.html) and
[Python subprocess identity and descriptor controls](https://docs.python.org/3.14/library/subprocess.html#popen-constructor).

Q4 disproves same-user protection even at 0600. Here the seat has neither directory access nor
a writable handle to the planner record. Its stdout can supply arbitrary report text, never an
append request, launch fields or an exit status. Trust the pinned harness for stream framing.
Keep tool subprocesses off its control and event descriptors. Never import the seat's ledger,
hooks, Git state or sync branch as planner evidence. Copy only masked call diagnostics from
the supervised run. Require a host check that the seat cannot create, replace or append planner
records or reach planner handles. No isolation or failed check means no attestation. This positive
boundary is a release test, beyond the spike.

### Record and verification
1. From any planner, bind the authorized launch before spawn to a fresh job ID, planner session,
   expected repository, full head, item, role, brief digest and acceptance quotes. Check the
   executable, cwd and `--agent` against the generated role. Record `seat.started` on
   admission. Q4's stream omits role. Confirm it against the live callback, never prose or SQLite.
2. Join the child handle to exactly one fresh root sessionID. Read bounded ordered JSON from
   its dedicated pipe. Retain the last complete assistant text of the final task turn only.
   Require final root idle on the control pipe, EOF and zero exit. Reject ambiguity, foreign roots,
   partial frames, errors and interruption. If available, compare `session_v2.agent,parent_id`
   (root has no parent), `session_message` and final `session_part`. Disagreement holds credit.
   Neither a missing capture nor a missing role can be repaired from the store.
3. Stop all seat writers. Require the final line `Verdict file: .wuwei/verdicts/<name>.md`.
   Import only that fresh regular file from the isolated output, rejecting links, traversal and
   collisions. Mask before hashing. Match strict gate, item, repo/PR, head and verbatim probes.
   Reuse `_external_gate`'s common finish, `_verdict_problem`, `_keep_report` and `ws.record`.
4. The authoritative record is the planner's existing `attest` row with `source=opencode`,
   agent=job ID, planner and target session IDs, launch and masked final-report digests, role,
   gate, item, head, PR, path, sha256, verdict and confidence. Only the parent constructs it.
   Serialize completion per job. Deduplicate identical retries, retain `verdict.rewritten` for
   changed files and existing evidence ancestry rules. Record `seat.stopped` and deliver once.
   On failed proof record masked `seat.unconfirmed`, never count a pass or recover from a poll.

## Constitution check and complexity tracking

II-V and VII retain artifact evidence, the closed door list, owner classes, test-first delivery
and least privilege. Admission limits supported launches. It adds no policy door to other harnesses.
I and VI hold for this design diff. Implementation requires one owner ruling on the shim and budget.
The in-process throw is the only measured OpenCode veto. Moving policy into it would duplicate Python.

| Task | Python added | Python removed at 632f6056 | TypeScript added | Net |
|---|---:|---|---:|---:|
| D1 rendering and init | 50 | 4, agents.py:22-24,38 shared body | 0 | 46 |
| D2 mapping and reply | 85 | 3, hook.py:729-731 shared patch mapping | 0 | 82 |
| D3 forwarder | 0 | 0, new transport | 58 | 58 |
| D4 admission and doctor | 78 | 0, new checks | 0 | 78 |
| D5 lifecycle and questions | 40 | 0, keep both confirmation paths | 0 | 40 |
| A1 isolated launch | 80 | 0, new boundary | 0 | 80 |
| A2 stream and import | 85 | 0, new evidence | 0 | 85 |
| A3 common finish | 50 | 12, hook.py:490-501 replace inline checks with shared finish | 0 | 38 |
| Total | 468 | 19 | 58 | 507 |

Estimates include replacement helpers in additions. Count physical source once, excluding installed
copies. Python alone reaches 4,797. Combined, 4,348 + 507 = 4,855 against 4,400. Recommend one
4,900-line cap including the sole TypeScript file, capped at 60. Amend the governing limit, language
rule, design and budget test together only after approval. Otherwise keep the mapping unshipped.
Recount at each task and retain every trust check. Roll back by removing generated target files
and reverting the adapter commits. Existing readers and evidence remain usable.

[spike]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868
