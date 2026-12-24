# Implementation Plan: resume from a handover

**Branch**: `feat/handover-note`

## Summary

Use the board's holders and running builders. Keep a planner's own items first. With none,
show unclaimed items, plus all stopped holders' work at preview or pass. Check activity across
lanes and keep decisions since each covered session's last pass. Escape nonprintable characters,
keep full IDs and mark cuts. Rebuild the local note before a pass. Claim one item in a dedicated
field that leaves board freshness unchanged. Exclude the note from sync.

## Constitution Check

Reuse the board, ledger and atomic writer. Keep the note disposable. Test checkpoint boundaries,
ranking, scope, recovery and an empty start with fake host data. Test consecutive
sessions across hosts, lanes and old ledgers. Compare both hooks and the pass on 20,000 rows.
