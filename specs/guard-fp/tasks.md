# Tasks: the Bash guards refuse a door that runs, not a door name in data

## Phase 1: Tests first

- [x] T001 Probe the issue cases on main: cp and tee from a day folder, commit then push, python heredoc
- [x] T002 Tests for each case and for each refusal that stays (tests/test_guards.py)
- [x] T003 Run the new tests on main: 43 red

## Phase 2: Implementation

- [x] T004 `heredocs`: comments dropped, top-level here-documents made here-strings
- [x] T005 `_unwrap`: stdin as data, as python code, or unread; xargs, `source` and `.` unread
- [x] T006 `$( )` in double quotes and backticks read as segments
- [x] T007 `_staged`: a file written then run or handed to gh or wuwei is unread
- [x] T008 `bash`: raw-text rule on unread commands only; day-folder writes read by their words; notes and asks wait
- [x] T009 The memory refusal names the Edit tool and `sed -i`

## Phase 3: Integration

- [x] T010 Real-bash probe on main and the branch; each hole found became a test
- [x] T011 Route corpus at main and at the head
- [x] T012 Mutants, one per loosened condition
- [x] T013 Full suite with an empty HOME; docs/design.md updated
