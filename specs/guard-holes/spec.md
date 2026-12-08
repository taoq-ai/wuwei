# Feature Specification: close the guard holes #1335 opened

**Feature branch**: `fix/guard-holes`
**Item**: WUWEI-GUARD-HOLES, tier standard, goal G-15
**Input**: the quality verdict on taoq-ai/wuwei#1335 (FIX at 9fc38f4): shapes where bash really runs a door
(a force push, a default-branch push, a ledger write, `gh pr merge --admin`, `wuwei hook`) that the new
multi-line scanner passes and main before #1335 refused.

## The promise in my words

Every command shape that main before #1335 refused and that bash really runs as a door is refused again,
without undoing what #1335 made pass (a heredoc brief, a quoted title, commit-then-push to the item branch).

1. A `#` is a comment only where sh starts one: at the start of a word. After an escape (`a\ #b`), inside
   `${ }`, or right after the `)` of a `(` glued to a word (`$( )`, `$(( ))`, `<( )`, `>( )`, `x=( )`,
   `@( )`), it is text. From a `case` or `[[` on, a `)` closes nothing for this reading.
2. A pending here-document takes its body after the first newline outside `( )` and backticks, so
   `cat <<EOF $(` on one line and the substitution's commands on the next are read as commands.
3. A file the command writes and then names to any program but git or a reader (a wrapper such as env,
   exec, nohup, time, command, setsid or stdbuf; find -exec; cp or ln; chmod) is unread, so the raw-text
   rule refuses it when the text names a door. dd's `of=` stages a file; `BASH_ENV` anywhere is unread.
4. Door text the shell runs later is read or unread, never data: `trap`'s action and each `alias` value
   are read as commands; a program word that is a variable (`$x`, `${x}`, `"$@"`, `$*`, also after a
   wrapper, coproc and setsid included) is unread, which covers `eval "$x"`, `bash -c "$x"` and a while-read
   loop running `$l`. So is a program word that is a `$( )` or backtick substitution (its output runs), except
   `$(cat .wuwei/executable)`, the seat's own wuwei; the word after git or gh when it is a variable (a function
   passing `"$@"`); and any alias, since an alias of git runs with the words that follow it.
5. Python fed on stdin is unread when a string in it holds git push or gh pr, api or repo anywhere, not
   only at the string's start.

## Acceptance scenarios

- Each verdict shape, with each of the four door payloads, is refused at the head and passed at
  origin/main (tests/test_guards.py, run red then green).
- The real-bash differential (stub git, gh and wuwei on PATH) over the builder's 74 classes, the gate's
  shape sets and new classes reports 0 holes at the head that main before #1335 refused.
- Every route in tests/fixtures/routes.json reads as recorded; every #1335 pass test still passes.

## How this fails

1. The comment reading disagrees with sh in a new spelling and drops a real command. Guarded by: a `#`
   counts only after a blank or operator, and the differential probes 30 spellings around it.
2. A `case` pattern's or a `[[ =~ ]]` regex's `)` is read as closing a substitution. Guarded by: from a
   `case` or `[[` on, a `)` closes nothing, which over-reads.
3. The wider staged rule refuses a common legitimate shape. Guarded by: git and readers keep reading a
   written file as data, and the #1335 pass tests run unchanged.
