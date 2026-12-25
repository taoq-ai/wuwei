# Implementation plan for the owner digest

Branch `feat/digest` · [Issue 1382](https://github.com/taoq-ai/wuwei/issues/1382)

## Read

Use the board's four-hour `STALE_HOURS` and its last event, including PR updates.
A non-author approval must match the current head of an open, ready PR.
An owner review or merge gap takes precedence. A parked question stays open
until the board drops it. Questions without an item belong to the workspace.
The first read includes current stalls and waits even if they started earlier.

The board reconciles open items independently of the digest. Its single
page starts with the earliest item date. Check each item's date before closing it.
A preview can reconcile a plan even though it leaves the delivery mark alone.
The digest separately reads merges for configured repositories, open work and
items changed in the read window, including recently closed items.

Use explicit run records and work on run items with substantive evidence.
Blank completions, session registrations and job starts leave the result intact.
Old registrations without a marker can still appear. Keep independent run
evidence alongside a merge. The ledger cannot distinguish a merge-only note
from verification after the merge.

## Delivery

Follow [ADR 0005](../../docs/adr/0005-digest-delivery.md). Start 24 hours back.
Choose the last mark by append sequence within board scope, including across
clock rollback. The inclusive host window overlaps the last read by an hour
and reaches back to the oldest pending merge. During an outage keep the old
bound and the affected repositories' delivered alerts. Report unknown merges
once. Skip quiet writes until an alert clears or the read bound needs refreshing.

Serialize the read, stdout flush and append with the existing file lock on a
dedicated cache lock file. The plan and ledger writers remain free during
network reads. A broken pipe leaves the mark unchanged. A crash between
delivery and append may repeat a message. Use one sending clone, since
independent clones cannot share a local lock.

Check run hashes back to the first window. A synced run stamped before the
latest mark still appears once. Earlier history needs `--since` with an ISO
time (UTC by default). This previews results and current waits without moving
the mark. Mask before escaping and cutting. Show up to 12 entries of at most
300 characters each. Merges and result groups share a queue ordered by their
oldest pending event. Reserve up to four places for new alerts, owner waits
before stalls. Either group can fill unused places. Count lines beyond twelve.
Flush the selected lines and record only the tokens they represent.

Use the newest unseen result per item. Cap its title at 80 characters and
keep the first 60 characters of prose if present. Keep links whole, then
the item ID. A standalone ledger result can give up its default label and
ID to fit a full link. For links that cannot fit, print “link too long,
see <item ID>” and record the result. Add older results while all their links
fit. The first one that does not fit leads the item's next message if no new
result arrives. Even a backlog of oversized links drains on quiet polls.

A cleared alert loses its token. A stall includes the reported event time and
kind in its token, so activity between reads can start a new stall. A merge
or result stays delivered. shortcut: the set of delivered hashes grows with
history. Revisit retention if loading the ledger slows scheduled polls.

Use the board's visible evidence for stalls in both status modes and the digest.
Flow applies the four-hour threshold, approval, dependencies and holds. Queueing
removes eligibility. Event times in the message are UTC.

## Verification

Exercise the CLI against the fake host, including two sessions, concurrent
readers, late sync, outage recovery, a failed flush and head-specific approval.
Compare command medians and the Stop latency tool on the base and branch.
No new configuration, service, dependency or refusal.
