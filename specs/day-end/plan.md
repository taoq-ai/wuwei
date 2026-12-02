# Plan: the day ends by itself when nothing moves, or at a set time (day-end, G-5)

## Approach

- `cli/wuwei/ws.py`: `day_end(root, default)` reads `WUWEI_DAY_END` (else the default) as today's
  local time, moved by today's `day.extended` row; `retro_due(root)` is true while today's retro
  file is missing.
- `cli/wuwei/__main__.py`: `wuwei idle` (running seats from `board.running`, moving items from the
  board's `CI running`, `job running` and `unreadable` gaps, the last human row in the planner
  transcripts through `hook.transcript_rows`) and its checkpoint or full-close line. `wuwei watch`
  runs `_day` after `_answered`: an `Extend` answer to today's notice records `day.extended`, the
  notice posts through `cmd_ask` once in the last 30 minutes, and past the end it says to start no
  new seats. `wuwei watch --extend 1h|3h --source` records the owner's keep going.
- `cli/wuwei/hook.py`: `stop` gives the day-end message once a day (`day.ended`), before the closed
  day check, still only in a planner session with no seat of its own running.
- `skills/wuwei-watch/SKILL.md`: the idle step and the day end; `skills/wuwei-close/SKILL.md`: a
  close never stops a seat or answers an owner question. Design section 4 and 8 and the reference
  name the command and the env.

## Constitution check

Stdlib only, no new module, no new config key, no new door (the Stop message is a reminder).
Runtime within 4,400 lines. Test first.
