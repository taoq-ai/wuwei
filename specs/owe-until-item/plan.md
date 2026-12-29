# Implementation plan

Under the plan writer lock, validate the target, keep its canonical ID on the reply
and in reply.owed, and check its current state for each receipt. Reuse the send
matcher and verified answer paths. Compare the whole owner question under that lock.
Read replies after merge detection. Watch uses changed or status for equality only.

Keep plain reply records compatible. Use the existing stdlib runtime, budget and
route corpus. Exercise both orders with a frozen clock, independent processes,
a synced plan, and a finish racing a receipt.
