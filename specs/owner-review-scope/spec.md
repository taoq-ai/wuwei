# Feature Specification: owner review on owner_paths only when a gate marks the change Breaking or a widened trust path

**Feature branch**: `feat/owner-review-scope`
**Item**: owner-review-scope, tier full, goal G-5
**Input**: owner 2026-12-01: every change to `cli/wuwei/guards.py`, `hook.py` or `evidence.py` asked for
owner review after four independent gates passed (#1309, #1310). The owner wants fewer questions.

## The promise in my words

Today `evidence.gaps` owes an owner review on every PR that touches a path in `owner_paths`. After
this change it owes one on such a PR only when one of these holds:

1. The latest arch verdict for the PR says `Breaking: yes`.
2. The latest security verdict for the PR says `Trust: widened: <what>`. `Trust:` is a new line in
   the verdict shape: `none`, or `widened: <which trust path a caller can now reach>`. The
   sentinel-security charter and the parser's `FORMAT` name it, and the parser reads it.
3. The touched path is marked always-review in `owner_paths` (an entry that starts `always:`).
4. The diff changes the owner-review rule itself or a verdict shape: `cli/wuwei/verdict.py`, or an
   `evidence.py` patch whose changed lines or hunk headers name the owner rule (`owner`, `owned`).
   This holds on any path, in `owner_paths` or not.

Otherwise there is no owner-review gap, and the merge door records the merge as one on owner paths
that the gates carried. The day report lists each such merge with its gates.

Acceptance, restated:

1. A PR touching `guards.py` (an owner path) with every gate PASS, `Breaking: no` and `Trust: none`:
   no owner-review gap, and after the merge the day report names it and its gates.
2. The same PR with a security verdict that says `Trust: widened: ...`: owner review is owed.
3. A PR that changes the owner-review rule itself: owner review is owed, gates or not.

## How this fails

1. Fail open on a missing measurement: an owner-path PR whose gates never read Breaking or Trust
   (no arch or no security verdict, or a security verdict written before the Trust line existed)
   merges without the owner. Guard: owner review is owed unless the latest arch verdict and the
   latest security verdict both exist and say no; a security verdict with no Trust line counts as
   unmeasured. Tests pin each case.
2. A stale verdict: an earlier PR of the same item, or another PR, says Breaking no and this PR is
   breaking. Guard: only verdicts naming this PR (or the repository, before the PR existed) count,
   and the latest one per gate wins.
3. The rule edits itself out: a PR that rewrites the owner rule or the verdict shape passes its own
   loosened rule. Guard: rule 4 above reads the patch, and a file whose patch GitHub omits counts as
   a rule change.

## Clarifications

### Session 2026-12-01

- Q: What does "latest verdict at the head" mean when a later delta was re-read by another gate?
  A: The latest attested verdict of that gate for this PR, at any head on its line. A delta review
  by quality leaves the latest security verdict in force, as the gate rule does.
- Q: What if the diff did not need arch or security, so no verdict reads Breaking or Trust?
  A: Unmeasured is never clean: owner review stays owed, as today.
- Q: How does `owner_paths` mark a path always-review without a new config key?
  A: An entry that starts `always:`, for example `"always:cli/wuwei/evidence.py"`. The glob after
  the prefix matches as any other entry, so the entry still counts as an owner path everywhere.
- Q: Is a missing `Trust:` line refused?
  A: Yes, at attestation, for a security verdict, as a missing `Breaking:` line is for arch.

## Requirements

- FR-001: `verdict.parse` reads `Trust:` into `trust`: the widened text, `''` for none, `None` when
  absent or unreadable; strict parsing refuses a security verdict without it.
- FR-002: `evidence.gaps` owes owner review on owner paths only by rules 1 to 4 above, with missing
  arch or security verdicts as owed.
- FR-003: rule 4 holds on any PR.
- FR-004: with owner paths and no owner review owed, `gaps` adds a process line naming the paths
  and the gates; the merge door records it and the day report lists it as its own line.
- FR-005: `charters/sentinel-security.md`, `verdict.FORMAT`, docs/design.md and the site pages say
  so (the shared charters stay as they are: sentinel-arch sits at its word ceiling); the agents are
  rebuilt and `.claude/` re-vendored.

## Rollback

Revert the PR. Verdicts with a `Trust:` line still parse on the old code (it ignores the line).
