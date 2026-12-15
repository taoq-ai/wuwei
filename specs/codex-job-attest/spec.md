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

## Clarifications

### Session 2026-12-15

- Q: Which role counts? A: Exactly one `Role: sentinel-<gate>` line at column one.
  A builder may quote findings from any gate without taking that role.
- Q: What proves a file brief? A: The transcript must show exactly
  `"$(cat /absolute/path)"` as the prompt. After Bash removes trailing newlines,
  the current file must equal both the job request and the first rollout task.
- Q: Which reads count? A: The planner can pipe output to tail, use a local script
  variable or request JSON. A running status poll records nothing. Other failed
  proofs give the planner the masked reason recorded on the unconfirmed row.
- Q: Where do settings come from? A: Use each available model and effort from
  the last turn context before the final answer, then the job request or record.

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

- The planner runs node directly, optionally after cd, with a quoted inline
  brief or the exact file form above. Require `--background` and accept
  `--write`, `--model x` and `--effort x` in any order before the prompt.
- The account's default companion and Codex stores each have one matching
  record. A root rollout can start with harness instructions and environment
  context before the first task. For inline briefs the task text must match the request
  except for a single final newline that Codex can drop. Eight of nine sampled
  completed jobs showed this difference. The launch still matches the full request.
- The verdict supplies the reviewed head. Evidence decides whether it counts
  for the PR's current head. A later successful read may retry incomplete proof.
