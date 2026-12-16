# Event-driven watch

A scheduled pass checks for finished jobs and seats, local answers, reply deadlines,
day-end notices and day end at least once a minute. A planned PR change or verified
owner answer wakes it within one poll of the read returning. A quiet hour ends with
a silent record and skips the board. Keep the loaded skill below 2,367 characters.

## Plan and checks

Compare local events and PR list fingerprints with the last acknowledged observation.
Keep one read in flight per repository or question thread. Let a read span polls
for up to 75 seconds within the wait. Retry a timed-out
listing on the next poll. Under the plan lock, check that the question is still
outstanding and its parked item is unchanged before applying a queued answer.
Record stale answers as ignored. Keep reasons available until the pass records
its work. Test with temporary job files, a fake forge list and a monotonic clock,
then check the skill and runtime budgets.
