# Implementation Plan: resume from a handover

**Branch**: `feat/handover-note`

## Summary

Render the session's board gaps and owner answers since the previous checkpoint beside the plan.
Close and idle mark the boundary in the ledger. Rebuild the note before a pass records new work.
Give established planners a preview within the orientation cap. With no claims, use the latest
stopped planner in this lane and include unclaimed work. Recover after four hours of silence
without a checkpoint. Record the chosen item on the pass so the next session sees the claim.
Keep earlier planners' items with them.

## Constitution Check

Reuse the board, ledger and atomic writer. Keep the note disposable. Test checkpoint boundaries,
ranking, scope, recovery and an empty start with fake host data. Test consecutive
sessions across hosts, lanes and old ledgers. Compare both hooks and the pass on 20,000 rows.
