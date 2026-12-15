# Tasks: bind a plan answer to the items shown (WUWEI-1349-APPROVAL-DIGEST)

- [x] T001 Probe main in a tree copy: one Approve after a second item approves both, in both channels
- [x] T002 Write the failing tests: tests/test_view.py (widget), tests/test_ask_in.py (GitHub), tests/test_plan.py (repo or goal change)
- [x] T003 Run them red (8 failed: the 3 widget cases, the GitHub case, 2 repo or goal cases, 2 line format)
- [x] T004 Add plan.SHOWN, plan.digest and approve's shown check; the view line's digest; the hook's plan branch
- [x] T005 Clear approval in plan.add on a change to any SHOWN field
- [x] T006 Update the old-contract tests and the plan question fixtures to carry their plan's digest
- [x] T007 Hold the 4,400-line runtime budget; re-vendor .claude/wuwei and the run skill; full suite green
- [x] T008 Re-run the probe at the branch head: nothing approved in either channel
