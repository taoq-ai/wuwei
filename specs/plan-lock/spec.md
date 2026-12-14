# Spec: plan writers take one local lock, and an unreadable plan is never replaced (WUWEI-1351-PLAN-LOCK)

## In my words

A seat runs the deputy loop, the runner and owner sessions in one workspace. Each plan writer
reads the whole plan.json, changes it and replaces it, with no lock, so two writers at once lose
one change. A plan.json that does not parse reads as an empty plan, and the next writer replaces
it with one item. After this change, every writer reads its rows under one local lock and holds it
through the atomic replace. A plan.json that is present but unreadable makes a writer fail and
stay unchanged. Only a missing file starts an empty plan. No network call runs under the lock.

## Acceptance scenarios

1. Two writers in one workspace: one parks an item while the other adds an owed reply. Both
   changes are in plan.json, and the ledger has both rows.
2. A malformed plan.json: any mutation fails, and plan.json's bytes are unchanged.
3. A sync whose fetch is slow: a mark from another session completes while the fetch waits.

## Requirements

- FR-1: `plan.lock(root)` takes an exclusive lock on `.wuwei/cache/plan.lock` through
  `ws._locked` and yields the rows read under it. A writer in the thread that holds it goes on.
- FR-2: add, mark, approve, owe, followup, merge and upgrade's import read and save under it.
- FR-3: `plan.items(root, strict=True)` raises ValueError for a plan.json present but unreadable or
  not a JSON object; a missing file gives []. Readers keep the lenient read.
- FR-4: merge returns None for an unreadable local plan and writes nothing; sync's file rules
  decide, as before.
- FR-5: a link at `.wuwei/cache` is refused, never followed.

## Out of scope

Cross-clone id collisions (WUWEI-1353-ID-COLLISION).
