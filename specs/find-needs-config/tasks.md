# Tasks: find-needs-config

## Phase 1: Tests first

- [x] T001 [US1] `test_a_stray_folder_with_no_config_in_a_checkout_below_the_workspace_never_takes_it_over`
- [x] T002 [US2] `test_a_verdict_a_gate_wrote_in_a_checkout_below_the_workspace_lands_in_the_workspace`
- [x] T003 Run at origin/main 1aa8d33: 2 failed (find returned the checkout; the verdict copy was missing)

## Phase 2: Implementation

- [x] T004 `ws.find` takes only a `.wuwei/` that holds `config.toml`
- [x] T005 Update the old-contract tests in `tests/test_ledger.py` that used a `.wuwei/` with no config
- [x] T006 `sync.restore` sets up into a stray folder and keeps it on failure (test red first: FileExistsError)
- [x] T007 Gate charter names `<workspace>/.wuwei/verdicts/`; agents rebuilt (test red first)
- [x] T008 SubagentStop refusal names the absolute verdicts folder (test red first)
- [x] T009 Vendored copy and SECURITY.md Hooks clause

## Phase 3: Evidence

- [x] T010 Full suite green; route corpus on main and on the branch, no verdict moves
- [x] T012 Gate round 68be86a: the redirect-planted test keeps a repository with no config, a stray main checkout
  outside any workspace, a `.wuwei/` at mode 000 fails closed (find and a PreToolUse door), restore from a branch
  with no config, the no-workspace message names `config.toml` (each test red first)
- [x] T011 Live read: from the weft checkout and its worktree `find` returns the workspace; a nested workspace
  with `config.toml` returns itself
