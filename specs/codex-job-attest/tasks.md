# Tasks: attest companion gates

## Phase 1: Tests first

- [x] T001 [US1] Prove evidence, report storage and repeat reads in tests/test_companion.py
- [x] T002 [US2] Break each record independently in tests/test_companion.py and run red

## Phase 2: Implementation

- [x] T003 [US1] Verify launches, jobs and rollouts in cli/wuwei/hook.py and share verdict and report handling
- [x] T004 [US2] Record unconfirmed reads with masked reasons in cli/wuwei/hook.py

## Phase 3: Integration

- [x] T005 Update docs/site/concepts/codex.md and charters/planner.md, rebuild agents and mirror .claude/wuwei/
- [x] T006 [US3] Run unchanged stop tests, compare tests/fixtures/routes.json on both revisions and run the suite
