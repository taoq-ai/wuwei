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

Read substantive evidence from `plan run` and `plan done` on run items.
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
the mark.

## Six delivery rules

1. Each merge or result has its own token and line. Two runs of one item
   keep their own evidence and their own places in the queue.
2. Flush stdout before recording exactly the new tokens printed. Unprinted
   entries stay pending while relevant. Count entries beyond twelve.
3. Three lists take turns, one line at a time. Merges and results share the
   first list, owner waits take the second and stalls the third. Each runs
   oldest first. Skip empty lists. With `k` older pending entries in its list,
   an entry gets a turn within `k // 4 + 1` successful polls.
4. Mask and escape data before fitting a line to 300 characters. Give whole
   links and the ID priority, then up to 140 characters of result and 60 of
   title. Replace links that displace the first 40 result characters with
   `see <ID>`.
   Show IDs through 60 characters intact, otherwise the first 57 plus `...`. Tokens use full IDs.
5. For each PR take the latest event among its stalled rows, ordered by
   time then kind. Include both in the token. A cleared alert loses its token.
6. When nothing is new, print nothing and exit 0.

A merge or result stays delivered. shortcut: the set of delivered hashes grows
with history. Revisit retention if loading the ledger slows scheduled polls.
On an ASCII-only stream, escaped characters can make a line longer than 300 characters.

Use the board's visible evidence for stalls in both status modes and the digest.
Flow applies the four-hour threshold, approval, dependencies and holds. Queueing
removes eligibility. Event times in the message are UTC.

## Verification

Exercise the CLI against the fake host, including two sessions, concurrent
readers, late sync, outage recovery, a failed flush and head-specific approval.
Compare command medians and the Stop latency tool on the base and branch.
No new configuration, service, dependency or refusal.
