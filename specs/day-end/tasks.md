# Tasks: the day ends by itself when nothing moves, or at a set time (day-end, G-5)

- [x] T001 Write the failing tests in tests/test_day_end.py (idle, the checkpoint and full close, the notice, the Extend answer, keep going, the Stop)
- [x] T002 Run them red (10 failed, 2 passed: the two tests that hold the off state)
- [x] T003 `ws.day_end` and `ws.retro_due`
- [x] T004 `wuwei idle`, `_day` and `_extend` in __main__.py, `wuwei watch --extend --source`
- [x] T005 The day-end message in `hook.stop`, once a day, before the closed day check
- [x] T006 skills/wuwei-watch steps 6 and 7, skills/wuwei-close housekeeping line, design sections 4 and 8, the reference rows; copy into .claude/
- [x] T007 Full suite green; route corpus at main and the head with WUWEI_DAY_END unset
- [x] T008 Round 1: tests for a seat running the watch, the day end after the retro, a later Stop past the end, one local day, yesterday's rows, the origin rule, planted session ids, a job or an unreadable board, run red (18 failed)
- [x] T009 `ws.local_day` for the day end, its extension, the Stop and the retro; the watch says no new seats after the retro; no Stop nudge past the end; a seat is refused `wuwei watch` (SEAT_CLI, SEAT_WORDS) with three corpus rows
- [x] T010 Round 2: the zone test (four zones, six close times) run red (15 failed); the report folder and the retro by the local day only
- [x] T011 Round 3: the zone test checks the report's passes, checkpoint diff and merges by its local day, run red (18 failed); `ws.day_of` keys ws.rows, ws.traces, since_checkpoint, the merges and hook.closed; `wuwei report` defaults to the local day
