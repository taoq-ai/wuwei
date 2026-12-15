# Feature Specification: attest companion gates

**Feature branch**: `feat/codex-job-attest`
**Item**: WUWEI-CODEX-JOB-ATTEST, tier full, goal G-15

## The promise in my words

A Claude planner can count a completed companion gate by reading its result. WUWEI
must connect the planner's launch to the job, the Codex thread, its final report
and the verdict. A job id alone proves nothing.

## User scenarios and testing

1. Given a completed gate with matching records, when its planner reads status or
   result, evidence counts the gate once and the report remains available.
2. Given a broken link, a builder or a different session, the read leaves a
   reason in `seat.unconfirmed` and grants no credit.
3. Given native Codex and Claude seats, their existing stop proofs still work.

## Requirements and success criteria

Only a planner Bash PostToolUse can trigger this proof. Match the launch and
result by tool id, then check session, task, completion, prompt and thread.
Use the first task and last own final answer. Bind its last line to the strict
verdict checks, including gate and item. Mark the attestation source as
`companion`. No new command, door or owner exception. All three scenarios must
pass with zero guard route changes.

## How this fails

A pasted job id, unrelated tool output or stale answer could credit another
seat. An edited prompt or verdict could move credit between items. Reject any
missing, ambiguous or inconsistent proof. A writer able to replace all the
account records remains outside this audit's protection.

## Assumptions

- The planner runs node directly, optionally after cd, with a literal inline
  brief naming one sentinel and an Item field. Shell substitutions such as
  reading a mutable file cannot prove launch text.
- The account's default companion and Codex stores each have one matching
  record. A root rollout can start with harness instructions and environment
  context before the first task. The task text must match the request
  except for a single final newline that Codex can drop. Eight of nine sampled
  completed jobs showed this difference. The launch still matches the full request.
- The verdict supplies the reviewed head. Evidence decides whether it counts
  for the PR's current head. A later successful read may retry incomplete proof.
