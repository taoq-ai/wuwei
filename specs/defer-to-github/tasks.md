# Tasks: Defer to GitHub

## Setup and foundations

- [x] T001 Record the main route corpus from `tests/fixtures/routes.json` with its verdicts and reasons.

## US1. Let GitHub enforce its default branch policy

- [x] T002 [US1] Write and run failing policy, target, and leak tests in `tests/test_guards.py`.
- [x] T003 [US1] Resolve effective policy in `cli/wuwei/gh.py` and defer eligible writes in `cli/wuwei/guards.py`.

## US2. Set up a missing ruleset

- [x] T004 [US2] Write and run failing first-push and setup tests in `tests/test_guards.py` and `tests/test_setup.py`.
- [x] T005 [US2] Implement first-push verification in `cli/wuwei/guards.py` and setup in `cli/wuwei/setup.py`.

## Verification

- [x] T006 Document scope in `README.md`, `SECURITY.md`, and `charters/_way.md`.
- [x] T007 Regenerate `agents/` and `.claude/` and verify the full suite and route differential.

Tests precede their implementation. US2 reuses the GitHub adapter from US1. Verification
depends on both stories.
