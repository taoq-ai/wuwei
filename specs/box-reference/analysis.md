# Specification analysis: box-reference

Artifacts read: spec.md, plan.md, tasks.md, checklists/requirements.md, against the item and the harness adapter design.

## Findings

| ID | Category | Severity | Location(s) | Summary | Recommendation |
|----|----------|----------|-------------|---------|----------------|
| A1 | Coverage | HIGH (closed) | spec.md How this fails 1 | A container created after the cleanup stays | Resolved: the worker ends the engine call and waits for its group; tests `test_nothing_stays_behind[create]` and `test_the_folder_outlives_a_create_that_outlives_its_launcher` |
| A2 | Coverage | HIGH (closed) | FR-003 | An image part lets the box name a URL that the provider fetches, a way out of the network limit | Resolved: text parts only; test in tests/test_relay.py and in a real box |
| A3 | Coverage | MEDIUM | spec.md scenario 3 | Worker and launcher lost together, or a kill of the launcher right after the commit, leaves a folder | `box sweep`; stated in the README |
| A4 | Coverage | MEDIUM | spec.md scenario 4 | The live run needs the owner's key | Open by design; `qualified.json` cannot be written before it |
| A6 | Consistency | HIGH (closed) | FR-004 | Launcher, worker and sweep each decided on their own who owns a job and when it is over | Resolved: one lifecycle rule in the reference page; tests `test_nothing_stays_behind_at_either_end`, `test_a_launcher_removes_only_the_job_it_claimed`, `test_sweep_leaves_a_running_job_however_old_it_looks` |
| A7 | Coverage | HIGH (closed) | FR-006 | Inherited pytest options could narrow the suite | Resolved: test `test_the_suite_passes_only_when_every_case_ran_and_passed` |
| A5 | Inconsistency | LOW | harness-adapters/podman.md | The config lets no native tool read `/input/data` | Recorded in the README for the item that renders configs |

No open finding above MEDIUM.

T017 covers FR-006 before the first model call and after the second seat returns.
The scripted pair can check the evidence rules. A4 still requires a live run.

## Coverage

| Requirement | Tasks | Tests |
|---|---|---|
| FR-001 | T001, T002 | `test_prepare_shared_head`, `test_prepare_refuses_and_leaves_nothing`, `test_started_boxes_hold_their_own_inputs` |
| FR-002 | T006 | `test_no_network`, `test_no_host_files_credentials_or_other_jobs`, `test_rights_and_limits`, `test_mounts_come_from_the_launcher_alone` |
| FR-003 | T003 to T005 | tests/test_relay.py, `test_no_second_model_route`, `test_a_model_inside_the_box_has_no_matching_digest` |
| FR-004 | T007, T008 | `test_nothing_stays_behind` and the lifetime tests beside it |
| FR-005 | T010 | `test_run_refuses_before_ready` |
| FR-006 | T009 | tests/test_provider.py |
