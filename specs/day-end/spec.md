# Spec: the day ends by itself when nothing moves, or at a set time (day-end, G-5)

## In my words

A host cannot tell whether WUWEI is idle: the 20-minute watch loop keeps the session busy. Now
`wuwei idle` tells it. It exits 0 when no seat runs, no item moves (a seat, a Codex job or CI
working on it; parked and owner-waiting items do not count) and the owner wrote nothing in a planner
session for 20 minutes. A watch-loop or scheduled prompt, a task notification or a seat's hand-back
is not an owner message: only a transcript row the harness marks as the human's (`origin.kind`
`human`). Else it exits 1 and prints each reason, naming the seat.

When a watch pass started nothing and `wuwei idle` exits 0, the pass ends its loop and checkpoints:
`wuwei close` writes the day report and `wuwei sync` pushes the state to `wuwei/state`. When no retro
was written today and the time is past the day end (`WUWEI_DAY_END`, else 17:00 local), `wuwei idle`
says the full close is due, and the pass runs `/wuwei-close` with the steward's retro instead. A
second idle the same day finds the retro and checkpoints only. A later plan pass reopens the day,
as before.

`WUWEI_DAY_END=HH:MM` (host setup, no new config key) turns on the time-based close. In the 30
minutes before the end, `wuwei watch` posts one `scope:` notice through `wuwei ask` on the pinned
workspace issue with the labels `Close at HH:MM`, `Extend 1h` and `Extend 3h`. No answer means the
day closes on time. An owner answer `Extend 1h` or `Extend 3h` (read by gh-ask-in, so only from the
owner) moves the end once and records `day.extended` with the comment URL. The owner saying keep
going in the session is recorded with `wuwei watch --extend 1h|3h --source "<where>"`, once a day as
well. Past the end, `wuwei watch` says to start no new seats, and the next Stop in the planner
session (once its own seats finished) tells it once: start no new seats, let running seats finish,
then `/wuwei-close`. A close never stops a seat or answers an owner question.

Without `WUWEI_DAY_END` there is no notice and no Stop message: only the idle rules apply.

## Acceptance scenarios

1. Only watch-loop turns for 25 minutes and no seat running: `wuwei idle` exits 0.
2. A seat running: `wuwei idle` exits 1 and names the seat.
3. Idle and nothing approved to start: the watch pass ends its loop, writes the day report and
   pushes the state.
4. A second idle the same day after the full close: the pass checkpoints without a second retro.
5. `WUWEI_DAY_END=19:00` and an owner comment `Extend 1h q<id>`: the end moves to 20:00 and
   `day.extended` names the comment URL.
6. `WUWEI_DAY_END` unset: the route corpus reads the same at main and the head.

## Clarifications

- Owner messages are read from the transcripts of planner sessions (a `plan.session` row, or a
  seat launched for an item), under the harness's projects folder. With no such transcript readable,
  owner activity is unmeasured: `wuwei idle` exits 2 (unknown) when nothing else moves, so a host
  falls back to its own quiet minutes, and lists it under exit 1 when something else does.
- A board gap the host could not read (`<repo> unreadable`) is unmeasured, so not idle.
- "Once per calendar day" reads the retro file `.wuwei/retro/<date>.md` of the report's date, so
  the steward's own output is the evidence; the day-end time is local.
- The notice uses the `scope:` class: `plan:` answers are read as plan approvals by `hook._answers`,
  and a `scope:` question with no item takes only the owner's login.
- The day is the local calendar day for the end, its extension, the Stop, the checkpoint's report
  folder and so the retro the steward names by it (gate rounds 1 and 2).
- Past the end, `wuwei watch` keeps saying to start no new seats even after the retro, and the Stop
  gives no other reminder (gate round 1).
- Only the owner's session runs `wuwei watch`: it moves the owner's day end and posts the notice, so
  a seat is refused it like `wuwei ask` (gate round 1).
- The runtime budget is 4,400 lines (the owner's scope: ruling of 2026-12-01, already in the
  constitution and the budget test).

## How this fails

1. The harness stops writing `origin.kind` on human rows: every planner transcript reads as having
   no owner message, so idle fires 20 minutes after the last seat. Overturn: read `turnOrigin`.
2. A watch pass misses the 30-minute window (no pass ran in it): no notice, and the day closes on
   time without the owner's chance to extend; the session `--extend` still works.
3. A host-session builder whose session died stays a running seat, so idle never fires; the board's
   stale row shows it.
