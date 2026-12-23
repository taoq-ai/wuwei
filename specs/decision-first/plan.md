# Plan

Apply the Decisions table at ranking, plan entry and architecture review.
Make the comparison ADR the spike's deliverable. The build waits through `after`,
which already puts `waiting on <id>` on the board and defers the start.

Pass each question's offered labels from the answer cache or posted question to
the existing ADR note. Keep the prompt record, approval rules and ADR home intact.
The arch reviewer reads the diff and the ADR. No new hook refusal is needed.

Rollback by reverting the change, including the generated agents and vendored files.
