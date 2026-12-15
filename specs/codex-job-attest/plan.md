# Implementation Plan: attest companion gates

**Spec**: `specs/codex-job-attest/spec.md` | **Item**: WUWEI-CODEX-JOB-ATTEST | **Tier**: full

## Technical context and design

1. Exercise hook.handle with synthetic Claude JSONL, companion request.prompt,
   dated Codex JSONL and a strict verdict. Check evidence against fake GitHub.
2. In cli/wuwei/hook.py recognize planner reads before looking up files.
   Resolve one job by id under the account state and one rollout by thread.
   Correlate ordered main-session Bash blocks. Compare the inline prompt or current file argument
   with the job request and first task after optional harness context. Reuse native row
   validation and read the last final answer after that task.
3. Share report storage and verdict validation with stops. Pass companion
   identity and item internally. Mask failure reasons. Keep native proof and
   the evidence reader intact.
4. Regenerate agents, mirror the plugin and compare every route decision and
   reason with the merged origin/main. Run the full suite.

## Constitution check

Test first, Python 3.11 stdlib only. Recover space from extra separator lines
before adding code. Keep the 4,400 line cap and all trust checks.
