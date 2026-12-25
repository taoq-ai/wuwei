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
to twelve entries and a count of omitted entries when needed. Each merge
or run result has its own line. Three lists take turns, oldest first within
each list. Merges and results share one list, owner waits take the next,
and stalls the last. Empty lists skip their turn. Each line fits within
300 characters. Oversized evidence links get an item reference and the
line counts as delivered. One stall per PR uses the latest event among
its stalled rows. The first
read failure reports unknown merges. Unchanged outages stay quiet.
An inclusive ISO `--since <time>` previews the interval without moving the mark.

## Consequences

If forwarding fails, read again with `--since` from before the failed poll.
That reconstructs a message from current evidence and can repeat entries.
A sender needing exact retries must retain stdout. A crash between flush and
append can repeat a message. The ledger syncs but the lock is local, so run
one sessionless sender. Reconsider acknowledgement if missed messages become costly.

A hand-parked wait can be answered and parked again with identical wording
between polls. The sender sees a continuous wait. Questions from `wuwei ask`
have distinct links. Closing one of two items on a stalled PR can change the
latest remaining event and cause the stall to print again.
