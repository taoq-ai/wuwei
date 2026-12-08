# Tasks: close the guard holes #1335 opened

## Phase 1: Tests first

- [x] T001 Rebuild the gate's shapes and the builder's 74 classes as templates; differential at main before #1335 and origin/main
- [x] T002 One test per head-only shape, four payloads each, plus the ledger write (tests/test_guards.py)
- [x] T003 Run the new tests at origin/main: red

## Phase 2: Implementation

- [x] T004 `heredocs`: a `#` starts a comment only at the start of a word
- [x] T005 `heredocs`: a body starts after a newline at depth 0
- [x] T006 `_staged`: any word of a program but git or a reader; dd of=; BASH_ENV unread
- [x] T007 `_unwrap`: trap and alias read as commands; a variable program word unread; python strings
- [x] T008 New probe classes; each hole found became a test (x=( ), case in $( ), ${x%% }, @( ), [[ =~ ]], coproc $x, env $x)

## Phase 3: Integration

- [x] T008a Second round: `$(echo $x)`, `` `echo $x` ``, `$(cat s)` of a written file, `alias g=git`, `f() { git "$@"; }` became tests
- [x] T009 Real-bash differential at the head: 0 holes that main before #1335 refused
- [x] T010 Route corpus at the head
- [x] T011 Mutants, one per fix
- [x] T012 Full suite with an empty HOME; docs/design.md updated
