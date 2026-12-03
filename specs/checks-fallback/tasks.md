# Tasks: read CI from the Actions jobs when check-runs answers 403 (wuwei-checks-fallback)

- [x] T001 Extend the fake gh in tests/conftest.py with a check-runs error, a head_sha runs answer and a jobs route
- [x] T002 Write the failing tests in tests/test_evidence.py: 403 with green, retried, failed and running jobs; 404, 500 and a failed Actions read
- [x] T003 Run them red (5 failed, 2 passed: the 404 and 500 cases already failed closed)
- [x] T004 Add check_runs(repo, head) to cli/wuwei/gh.py and its vendored copy; call it from pr()
- [x] T005 Run the new tests green (7 passed) and the full suite green (5675 passed, 7 skipped)
- [x] T006 Security fix round: tests for an unstable PR read through the jobs (holds), a clean one and a classic-token one (pass), and an unstable one with a job running (CI running); run red (1 failed)
- [x] T007 Hold through a failing "check outside Actions" entry in check_runs when mergeable_state is unstable and every job completed; suite green
- [x] T008 Security fix round 2: tests for an unknown or missing mergeable_state read through the jobs (CI running) and on a classic token (no change); run red (2 failed)
- [x] T009 Append a queued "check outside Actions" entry in check_runs when the state is unknown or missing; suite green
