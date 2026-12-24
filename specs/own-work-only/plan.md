# Plan

Read host and session from ledger events in order. Apply ownership after the shared board read and before counting duties. Use the same selection for watch inputs, with separate watch cursors and a shared record of reported handoffs. Preserve the workspace limit.

## Assumptions

Plain status follows the caller when identifiable. A standalone shell retains the workspace view. Owed replies stay shared in their lane because anyone can deliver them. A missing holder needs a watch handoff. Concurrent passes can both announce one item.
