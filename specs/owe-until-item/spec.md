# A reply that waits for work

A planner can promise a result and still send progress updates. The promise lasts until
WUWEI processes a matching receipt while the work is done or dropped, or the owner
confirms the exact question for this reply.

## User scenarios and acceptance

1. A progress receipt while work is open or parked leaves the promise on the board.
2. Status shows the thread and result due on completion, including a merge found
   during that read, or on drop. A missing item keeps the reply waiting.
3. A matching receipt then closes the reply. Earlier receipts never carry forward.
4. A plain reply on the same thread still closes on the progress receipt.
5. After restart the board lists each open promise with its item.
6. Manual closure fails and prints a scope question. Only the owner's verified
   `Yes` or `Yes (Recommended)` to that question releases the promise without a
   receipt. A scope delegate cannot release a promise.
7. Given a closed owe with an item, when it is restored or added again, then the
   command is refused and names `wuwei owe`, and a new owe there gets its own id,
   question and watch notice.

## How this fails

A send made before completion can close the reply if its hook runs afterwards.
An older clone can close or reopen a promise like a plain reply. A host without
receipts needs the owner for every closure. Two clones can draw the same ID and
lose a row at sync. A failed merge during pull can lose a concurrent write.
Clock disagreement can bring back a closed reply.

## Assumptions

Parking pauses work and a merge counts when the plan marks the item done.
Promises use the same numeric IDs as plain replies (#1366). If the owner needs
a uniqueness guarantee, address it separately for every R- and X- row.
