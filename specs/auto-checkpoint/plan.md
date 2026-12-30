# Plan

Use existing ledger, local clock, cache checks and launch advice. No dependency or
configuration change. Keep close, idle, day end and wait behavior intact.

| Place | Search | Next action |
| --- | --- | --- |
| ws | item.done, item.open, reply.owed | Compare first valid landing per cycle with the local day's retro |
| CLI | _due, cmd_watch | Peek on due, exclusively create an empty dated cache entry on plain watch |
| board | cache_prune, crowd | Drop old entries and count only other roles |
| hook | crowded, seat_role | Skip steward advice and exclude it from the count |
| report | report.day, board.compute | Pass local plan rows for snapshot reads |
| steward | wuwei report | Use snapshots throughout, append the retro and link earlier days |
| planner and rules | Watch pass details | Dispatch in background and apply step 3 only on confirmed write |
