# Implementation plan for the owner digest

Branch `feat/digest` · [Issue 1382](https://github.com/taoq-ai/wuwei/issues/1382)

## Read

Use the board's four-hour `STALE_HOURS` and its last event, including PR updates.
A non-author approval must match the current head of an open, ready PR.
An owner review or merge gap takes precedence. A parked question stays open
until the board drops it. Questions without an item belong to the workspace.
The first read includes current stalls and waits even if they started earlier.

Reuse the board's repository loop and its closed PR read with the digest window.
GitHub supplies merge identities, including human merges. A merge check alone
cannot prove a merge. The run command writes `item.open` with `work` on a run
item. Include its final `item.done` and explicit `item.run` events. Keep links
provided in the evidence. A local run has no implicit public URL.

A new job registration carries `job: true` on its ledger row. It starts work
without reporting a result. Older registrations lack that flag and can appear.
For each item show the newest unseen result in ledger order. Record every
result hash for that item only when its line fits. A merge can have independent
run evidence, so keep the result even if the same item merged. The ledger has
no field distinguishing a merge-only note from verification after the merge.

## Delivery

Start 24 hours back. Use an inclusive UTC second sampled before reading.
A normal read records a digest even when silent so a cleared wait can recur.
Keep the merge cursor at its previous time during an outage. Report the outage
once and include new results from readable sources. A retry skips delivered PRs
by repository and number. Keep only fingerprints for delivery and active alerts.
The board's session and lane scope has its own mark. A shell without a session
has one workspace mark.

Serialize the read, stdout flush and append with the existing file lock on a
dedicated cache lock file. The plan and ledger writers remain free during
network reads. A broken pipe leaves the mark unchanged. A crash between
delivery and append may repeat a message. Use one sending clone, since
independent clones cannot share a local lock.

Check run hashes back to the first window. A synced run stamped before the
latest mark still appears once. Earlier history needs `--since` with an ISO
time (UTC by default). This previews results and current waits without moving
the mark. Mask before escaping and cutting. Show up to 12 entries of at most
300 characters each. Show merges first, then run results, owner questions and
owner waits, then stalled work. Reserve up to four of the twelve places for
new owner questions and waits, one per entry. Return unused places to results.
Only visible groups of results enter the delivery record.
Keep the merge cursor back when results overflow so an omitted merge remains
in reach. A later pass skips delivered results and drains the rest.

Count omitted waits in the last line and remember all current waits. Unchanged
waits therefore cannot flood a sender on successive passes. A preview includes
current waits again. Use the board's PR and session flags and its queue decisions.
Past builder seats, jobs and run evidence distinguish started work from free
slots in the queue. The digest shows the last event in UTC.

## Verification

Exercise the CLI against the fake host, including two sessions, concurrent
readers, late sync, outage recovery, a failed flush and head-specific approval.
Compare command medians and the Stop latency tool on the base and branch.
No new configuration, service, dependency or refusal.
