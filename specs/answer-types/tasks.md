# Tasks: owner answers are read per question type

## Phase 1: Tests first

- [x] T001 [US1] A goal answered Met, Met (Recommended) or met. is met and its new items are not auto-approved (tests/test_plan.py)
- [x] T002 [US1] An owner's `Met q1` reply on GitHub puts the goal in the met list (tests/test_ask_in.py)
- [x] T003 [US2] Plan, exception and owner review: a conditional answer is kept and approves nothing; exact labels approve (tests/test_hook.py)
- [x] T004 Update the tests of the old prefix contract: free-text goal answer, goal met probe, breaking Proceed (tests/test_hook.py, tests/test_breaking.py)
- [x] T005 Run the new tests red

## Phase 2: Implementation

- [x] T006 Full match of an offered label in `_answers` (cli/wuwei/hook.py)
- [x] T007 The goal met ruling counts Met (cli/wuwei/hook.py)
- [x] T008 Run the full suite green, runtime at 4,400 or fewer

## Phase 3: Docs and checks

- [x] T009 docs/design.md states the rule
- [x] T010 Re-vendor .claude/ with setup.vendor('.')

## Phase 4: Gate round 1

- [x] T011 Met, Met (Recommended) and ` Yes! ` on plan, exception, owner review and breaking Proceed (tests/test_hook.py)
- [x] T012 A non-approving exception, owner review or breaking Proceed answer says it approved nothing (cli/wuwei/hook.py)
- [x] T013 The planner and shepherd charters name the labels; agents rebuilt; .claude/ re-vendored
