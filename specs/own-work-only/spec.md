# A planner hears about its own work

A planner can end a turn without accounting for a neighbour's work.

1. With two planners in one lane, Stop lists only items the caller planned, launched a seat or job for, or raised a PR for and still holds. A planner with none gets no work reminder, even with goals and an empty plan.
2. Start, compact, resume, Stop and watch omit other lanes and active holders, including PRs and counts. All sessions see andons. A session without a planner role gets no board or open count.
3. After 24 hours without a ledger entry, the next planner watch in the lane names every unheld ID once in score order. Work with no known holder follows the same rule. A later event naming the item can start another cycle.
4. Work queued by the shared limit adds no reminder, count or request for an explanation. The shared cache expires on board events.
5. The owner sees the whole board with `wuwei status --all`. Plain JSON still returns all lanes and sessions without adding process gaps.
