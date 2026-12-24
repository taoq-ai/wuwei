# Implementation Plan: resume from a handover

**Branch**: `feat/handover-note`

## Summary

Use the board's holders and running builders. Keep a planner's own items first. With none,
show unclaimed items, plus all stopped holders' work at preview or pass. Check activity across
lanes. Show dated lane decisions from the caller and stopped sessions over seven days,
each since its own last pass in this lane. Include decisions about unlisted work.
Warn once per caller about an interruption only if the latest other stopped session
that held work, passed or received an answer in the lane missed its checkpoint.
Count every pass for history. Only a pass with a claim registers a planner.
Escape nonprintable characters, keep full IDs and mark cuts. Rebuild the local note before a
pass. Claim one item in a dedicated field that leaves board freshness unchanged.
Exclude the note from sync.

## Constitution Check

Reuse the board, ledger and atomic writer. Keep the note disposable. Test checkpoint boundaries,
ranking, scope, recovery and an empty start with fake host data. Test consecutive
sessions across hosts, lanes and old ledgers. Compare both hooks and the pass on 20,000 rows.
