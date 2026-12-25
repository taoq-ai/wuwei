# 0005. Record digest delivery at stdout

Date: 2026-12-24
Status: accepted

## Context

A scheduled sender needs a short message and a way to skip quiet passes.

| Option | Benefit | Cost |
|---|---|---|
| Record after printing and flushing | One command per poll | A failed send needs a replay |
| Require sender acknowledgement as in `watch --due` and `watch --ack` | Retry until the sender confirms | Every sender must keep state and make a second call |
| Keep no record | Simple previews | Every poll can repeat the same work |

## Decision

Use one command. After stdout flushes, record only the entries printed.
A missed update is cheap to recover. Empty stdout and exit 0 mean nothing
changed. Otherwise a successful read returns one plain-text message with up
to twelve entries and a count of omitted entries when needed. Merges and
results share the queue oldest first. Reserve up to four places for new
alerts, owner waits first. Either group may use spare places. A result with
an oversized link counts as delivered with a pointer to the item. Older
results whose links cannot join that line remain pending. The first
read failure reports unknown merges. Unchanged outages stay quiet.
An inclusive ISO `--since <time>` previews the interval without moving the mark.

## Consequences

If forwarding fails, read again with `--since` from before the failed poll.
That reconstructs a message from current evidence and can repeat entries.
A sender needing exact retries must retain stdout. A crash between flush and
append can repeat a message. The ledger syncs but the lock is local, so run
one sessionless sender. Reconsider acknowledgement if missed messages become costly.
