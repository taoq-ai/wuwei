# Implementation Plan: resume from a handover

**Branch**: `feat/handover-note`

## Summary

Render the session's board gaps and owner answers since the previous checkpoint beside the plan.
Close and idle mark the boundary in the ledger. Rebuild the note before a pass records new work.
Give planner sessions the first line within the existing orientation cap.

## Constitution Check

Reuse the board, ledger and atomic writer. Keep the note disposable. Test checkpoint boundaries,
ranking, scope, recovery and an empty start with fake host data. Compare both hooks on 20,000 rows.
