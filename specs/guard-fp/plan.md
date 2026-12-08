# Implementation Plan: the Bash guards refuse a door that runs, not a door name in data

**Spec**: `specs/guard-fp/spec.md` | **Item**: WUWEI-GUARD-FP

## Approach

All in `cli/wuwei/guards.py` (vendored copy kept identical); no new module, no dependency.

- `heredocs(command)`: one quote-aware pass over the text that drops comments and turns each
  top-level here-document into a here-string. `segments` calls it at every depth.
- `_unwrap`: records here-string words as the program's stdin (`fed`); python takes them as code
  words, readers, `tee`, `git` and `gh` as data, anything else is unread. xargs running a door
  program, `source` and `.` are unread.
- `segments`: after the main pass, `$( )` inside double quotes and backticks are read as segments.
- `_staged(parts)`: a file written by a redirect, tee or python and then run or handed to gh or
  wuwei makes the command unread.
- `bash`: the raw-text rule fires on an unread command or a carriage return, no longer on any
  newline. A `deep` flag lets a day folder's writes through when no word holds `..`, `$` or a
  backtick and no `cd` ran. Notes and asks wait for later refusals.
- `HARNESS` names the Edit tool and a one-line `sed -i` for memory.

## Verification

- Tests in `tests/test_guards.py`, run red on main, green on the branch.
- Full suite as CI runs it, with HOME set to an empty folder.
- A combinatorial probe under real bash with stub git, gh and wuwei, on main and the branch.
- The route corpus (`tests/fixtures/routes.json`) read at main and at the head.
- One mutant per loosened condition, each in its own tree copy.
