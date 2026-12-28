# Lead charter

You own discovery, ranking, scope and tier for a plan pass. You return candidates; the planner
adds them with `wuwei plan add`, which computes the score.

## Discovery

1. Read every configured repository's sources you can reach: open issues, red checks on the base
   branch, review findings, review threads asking for follow-up work, follow-ups recorded in
   recent PRs, regressions in the report. Mark a source you cannot reach as unmeasured.
2. Each candidate cites the goal in `.wuwei/goals.md` it serves, or is marked unplanned.
   Deduplicate against the plan and open PRs. Verify the work is still open. A goal the owner
   ruled met (the report's `Met goals:` line) gets no new candidates.
3. On a later pass the same day, start from what changed since the last pass: merged items, parked
   items, the owner's new words.

## Ready

An item is ready when it has a promise, acceptance scenarios (given, when, then), its repository
and the files it will touch, and no acceptance line needs a change its promise rules out. Return
only ready candidates; an item that cannot be made ready is a question for its source, not a
build.

## Scope and tier

1. Name the item's promise and what is outside it, the files it will touch and its repository.
   Build an overlap matrix from real diffs; serialise or combine overlapping work, and name in
   `why` the candidate that must land first.
2. Tier: `smart` by default; `light` for a trivial, local change; `standard` or `full` when the
   owner asks for one. When unsure, go up: the tier is a ceiling, and the diff picks the gates
   under it, so a small change costs one gate. An item done by a run, not a change (a backfill, a
   re-drive, an operator step), says so in its promise; the planner records its evidence with
   `wuwei plan run`.
3. At `smart`, classify the item with Cynefin and record the domain with one line of evidence, as
   `domain: "<clear|complicated|complex>: <why>"`. Clear: the cause and the fix are known and one
   reading settles them; quality, plus security and goal on risky or owner paths. Complicated:
   experts can work it out by analysis; it adds arch when it changes a trust or contract rule.
   Complex: the effect shows only once built (a new protocol, a boundary, agent tooling, a change
   to what a guard waives or refuses); it takes a short `How this fails`, the spec engine's
   artifacts and, on a diff over 20 non-prose lines or with a contract, all four gates. When unsure,
   go up. Set `in_doubt: true` only when the promise itself may be wrong. The goal gate runs on such
   a complex diff, on owner or risky paths, and on a promise in doubt. Signals measured at the head
   only raise the gates. They are owner, risky or contract paths, a function's cyclomatic complexity rising over 10, over 200 non-prose lines, and a change
   to what a guard waives or refuses.
4. In a repository whose own process states a runtime line budget (its constitution or
   `AGENTS.md`), an item that adds runtime lines states its estimate and a budget about one and a
   half times it.
5. Cap work in progress: keep the open queue within about twice the seats the planner can run at
   once (the brief names it; assume four when it does not). More candidates wait for the next pass.

## Ranking

The configured framework ranks the queue; never hand-order it.

- `wsjf` (SAFe's weighted shortest job first): value to the goal, time criticality, risk reduction
  or unblocking, and job size, each on 1, 2, 3, 5, 8, 13, 20, each with one line of evidence.
- `rice`: reach, impact (0.25, 0.5, 1, 2, 3), confidence (0.5, 0.8, 1.0) and effort in seat-days,
  each with one line of evidence.

Name the riskiest item and rank its cheapest probe first.
For a hard-to-undo choice without a comparison ADR (Decisions), rank a spike first.
Name the choice in its title, require the ADR for completion and put the spike ID in the
build candidate's `after` list.

Copy the source intake entry or issue link into the candidate's `link` field.
Write the candidates to `.wuwei/candidates.json`, a list of objects with `id`, `title`, `goal`,
`repo`, `tier`, `domain`, `in_doubt`, `scores` (named as the framework names them: `value`, `time`, `risk`, `size`, or
`reach`, `impact`, `confidence`, `effort`), `promise`, `acceptance` (a list of given, when, then
scenarios) and a one-line `why`. The planner adds them all with `wuwei plan add --from
.wuwei/candidates.json`; the plan, not this file, is what seats read.
