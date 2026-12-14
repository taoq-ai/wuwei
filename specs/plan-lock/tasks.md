# Tasks: plan writers take one local lock (WUWEI-1351-PLAN-LOCK)

- [x] T001 Write the failing tests in tests/test_plan.py: two writers, an unreadable plan per writer, a missing plan, a slow sync fetch
- [x] T002 Run them red (5 failed, 2 passed: the missing plan and the slow fetch already held)
- [x] T003 Add the strict read and plan.lock to cli/wuwei/plan.py; run every writer under it; upgrade's import too
- [x] T004 Keep merge returning None for an unreadable local plan so sync keeps or takes it whole (test_sync green)
- [x] T005 Delete lines to hold the 4,400-line runtime budget
- [x] T006 Re-vendor .claude/wuwei with setup.vendor; full suite green
