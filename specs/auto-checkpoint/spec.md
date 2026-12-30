# Automatic checkpoints (G-21)

A planner takes a checkpoint and starts a background retro once the first
unreviewed completion is a day old. Proposals follow the usual review process.

- On the first eligible watch pass, one planner records the report and starts
  the steward without asking the owner.
- A competing pass continues immediately. Builders and gates keep their work.
- With no completed items since the last mark, even a long quiet spell does
  nothing. Closing an owed reply does not count.
- A manual close keeps its handover and resets the clock.

## Clarifications

Builders and gates take priority. The steward counts toward the session ceiling.
If no slot is free, defer the checkpoint. Retry an unacknowledged launch once
after an hour. A configured day end takes precedence. Idle calls for a full close whenever
work has landed, including before the 24-hour boundary.

## How this fails

Two planners could start the same retro. A close record could release active
work. A report failure could consume the trigger before a steward can start.
