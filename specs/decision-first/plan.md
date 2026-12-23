# Plan

Apply the Decisions table at ranking, plan entry and architecture review.
Make the comparison ADR the spike's deliverable. The build waits through `after`,
which already puts `waiting on <id>` on the board and defers the start.

That wait ends when the spike parks or drops, so the planner parks the build with
it or plans the build again. The board keeps its rule.

Extend the existing ADR note to `trust:` and `infra:` answers, and let the note say
when no ADR is owed. The hook does not guess from the labels whether an answer
picks between options: `Drop` or `Reject` can be a control or an alternative.
Keep the prompt record, approval rules and ADR home intact.
The arch reviewer reads the diff and the ADR. No new hook refusal is needed.

Rollback by reverting the change, including the generated agents and vendored files.
