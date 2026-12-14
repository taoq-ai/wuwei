# Tasks: wuwei sync tells a missing state branch from an unreadable origin (#1352)

- [x] T001 Write the failing tests in tests/test_sync.py: an unreachable origin fails `wuwei sync` and names the read; a host SessionStart names it, fails open and leaves no `.wuwei/`
- [x] T002 Run them red: 2 failed (sync exited 0; stderr empty)
- [x] T003 `_fetch` asks ls-remote on a failed fetch and raises unless it exits 2; `restore` removes the folder it made in a `finally`
- [x] T004 Fold the identity fallback in `push` for the line budget, pinned by a new test with no git identity (killed the inverted-condition mutant)
- [x] T005 A test that a failed fetch of a branch origin holds still fails (kills the `== 128` and `not in (0, 2)` mutants)
- [x] T006 Mirror to `.claude/wuwei/`, a line in docs/site/concepts/cloud.md, full suite green
