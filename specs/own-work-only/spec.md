# A planner hears about its own work

A planner can end a turn without accounting for a neighbour's work.

1. With two planners in one lane, only the one that most recently planned, launched or opened the PR gets the reminder. With no such work it stays quiet.
2. Start, resume, compact, stop and watch omit other lanes and active holders, including their PRs and counts. Andons still reach everyone.
3. After a holder ends or goes quiet for six hours, one watch in that lane names the open item once. A later handoff can start another such cycle.
4. Work queued by the shared limit adds no reminder, count or request for an explanation.
5. The owner can still see the entire board with `wuwei status --all`.
