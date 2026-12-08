# Implementation Plan: close the guard holes #1335 opened

**Spec**: `specs/guard-holes/spec.md` | **Item**: WUWEI-GUARD-HOLES

## Approach

All in `cli/wuwei/guards.py` (vendored copy kept identical); no new module, no dependency.

- `heredocs`: a `word` flag (a word is in progress), a stack telling a substitution's `(` from a
  subshell's, and a `${ }` depth decide whether `#` starts a comment. Pending bodies start only at a
  newline at depth 0. From a `case`, a `)` changes no depth.
- `_staged`: every word of a later command counts, unless its program is git or a reader (find only
  without an action); dd stages its `of=` file.
- `_unwrap`: `trap` and `alias` join eval on the body route; a variable or substitution program word (but `$(cat .wuwei/executable)`), a variable git or gh subcommand and an alias are unread; the
  python stdin regex finds git push or gh pr anywhere in a string.
- `bash`: `BASH_ENV` in the unquoted text makes the command unread.

## Verification

- Tests in `tests/test_guards.py`, run red at origin/main, green on the branch.
- Full suite from a short /tmp path with an empty HOME.
- Real-bash differential at main before #1335, origin/main and the head.
- Route corpus at the head; one mutant per fix.
