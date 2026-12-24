# A planner hears about its own work

A planner can end a turn without accounting for a neighbour's work.

1. With two planners in one lane, only the one that most recently planned, launched or opened the PR gets the reminder. With no such work it stays quiet.
2. Start, resume, compact, stop and watch omit other lanes and active holders, including their PRs and counts. Andons still reach everyone.
3. If the holder is unknown or silent for 24 hours, one watch in the lane reports the total, up to ten IDs by descending score and the remaining count in one line. A new claim can start another such cycle.
4. Work queued by the shared limit adds no reminder, count or request for an explanation.
5. The owner can still see the entire board with `wuwei status --all`.
6. A watch wakes for jobs launched by this session and jobs registered on its items. A registered builder leaves the item with its planner when it opens a PR or starts a seat.
7. A reason alone on `plan run` claims an item. The plan still lists the full queue.
