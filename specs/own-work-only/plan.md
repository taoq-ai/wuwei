# Plan

Read host and session from ledger events in order. Apply ownership after the shared board read and before counting duties. Use the same selection for watch inputs, with separate watch cursors and one ledger record for the whole reported batch. Preserve the workspace limit.

## Assumptions

Plain status follows the caller when identifiable. A standalone shell retains the workspace view. Owed replies stay shared in their lane because anyone can deliver them. A missing holder needs a watch handoff. Concurrent passes can both announce one item.

A day of silence lets a holder pause overnight. A registered builder can open the PR or start a seat while its planner keeps the item. Watch matches jobs by session ID or by the job path on a held item. A wait only wakes the session. A pass records the batch and shows how to claim an item with `wuwei plan run <id> --reason "..."`.
