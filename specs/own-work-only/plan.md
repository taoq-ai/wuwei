# Plan

Use one ledger snapshot to identify planners by host and session. A plan pass or a seat launch for an item qualifies. A live seat wins across lanes for six hours, including after a move. Otherwise the newest planner claim in the item's lane wins. Claims include planning, rescoring, launching a seat, registering a job or builder session, recording a run and raising a PR. Rows without lane data remain eligible.

Filter after reading the shared board. Before computing, take the newest board event hash and save it with the result for at most 60 seconds. A concurrent change makes the next read miss. PR creation and observed listing changes also expire the repository listing. Count live builders toward WIP for four hours.

Startup, resume and compaction show recorded, pending and unconfirmed answers to their receiver. After 24 hours without a ledger row from that session anyone may see them within the seven-day window. A missing session counts as silent. A decision made an hour ago in an active session is absent from a new session. The ruling still applies wherever rulings are checked and remains in `.wuwei`.

# Watch

Keep separate observations by host, session and lane. Registered jobs follow their item. Unregistered jobs use the launching session on the host that wrote the file. Owed replies remain shared in their lane.

A day of silence allows overnight pauses. Collect answers on parked items that have no active holder in this lane. After restoring work, report every unheld ID in one line and record one ledger entry. Compare the recorded hash with the latest event naming that item, excluding handoffs. A move, restoration or verified answer can therefore trigger another handoff without changing the holder. A wait only wakes the session. Concurrent passes can both name one handoff. A seat, job or PR can take the item. A reason-only run still records operations work.
