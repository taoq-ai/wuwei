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
7. Offline clones can add separate promises without losing one at sync, even with old numeric IDs.
8. Each restore or re-add, including on separate clones, gives the reply a new
   question and a fresh notice when the result is due.

## How this fails

A send made before completion can close the reply if its hook runs afterwards.
An older clone can close it like a plain reply. A host without receipts needs the
owner for every closure.

## Assumptions

Parking pauses work and a merge counts when the plan marks the item done.
A new promise after delivery gets a new reply.
