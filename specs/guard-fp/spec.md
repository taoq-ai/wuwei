# Feature Specification: the Bash guards refuse a door that runs, not a door name in data

**Feature branch**: `fix/guard-fp`
**Item**: WUWEI-GUARD-FP, tier standard, goal G-15
**Input**: taoq-ai/wuwei#1117 and #1257. The guard refused every multi-line command whose text named
a door program, every write from a shell whose working directory lay below `.wuwei`, and a memory
edit through a python heredoc.

## The promise in my words

Refuse only when a door program would really run, or when WUWEI cannot read what would run. Every
true refusal stays: force and default-branch pushes, ledger and cache writes, forged hook calls,
secrets in outward calls, and a door reached through eval, `sh -c`, xargs or an unreadable command.

1. A readable multi-line command is read command by command, as sh runs it. Comments drop. A
   here-document outside quotes, `( )` and backticks becomes a here-string: its body is the stdin
   of the command on its line. A door name in that body, in a quoted argument or in a comment is
   data.
2. A body stays unread (the raw-text rule refuses it when it names a door) when it feeds a shell,
   `source`, `.`, xargs, or a program that is not a reader, `tee`, `git` or `gh`; when python code
   calls git push or gh pr, api or repo as a program or names `wuwei hook`; when an unquoted
   delimiter's body holds `$( )` or a backtick; and when its delimiter line never comes (the rest
   is then read as commands). A file the command writes and then runs, sources or hands to gh or
   wuwei is unread too.
3. `$( )` inside double quotes and backticks run commands; they are read as segments.
4. A note (the PR standard) or an ask (infrastructure) from one command no longer ends the read
   before a later command's refusal.
5. From a folder below `.wuwei` that holds no record (a day folder), the ledger and cache guard
   reads the write's words: a target or writer word holding `..`, `$` or a backtick, or any write
   after `cd`, `pushd` or `popd`, keeps the refusal. `.wuwei` itself and its ledger and cache
   folders keep the blanket refusal.
6. A memory edit by script stays refused (#1257 lets either outcome stand); the refusal names the
   Edit tool on the file's full path and a one-line `sed -i` from outside memory.

## Acceptance scenarios

- `git add -A`, `git commit`, `git push origin <item branch>` on three lines passes; `--force`, a
  `+` refspec or `main` is refused in any form.
- `cat > brief.md <<'EOF'` with `gh pr view` or `git push` in the body passes; `bash <<'EOF'` with
  the same body is refused.
- A python heredoc that runs `gh issue create --body-file` and names gh api in a comment passes;
  one that runs `os.system('gh pr merge 5 --admin')` is refused.
- From `.wuwei/days/<d>/deliverables/<x>`, `cp in_worker.sh <scratch>/` and `... | tee "<scratch>/a.out"`
  pass; `cp a ../../../ledger/a.jsonl` and `echo x > "$OUT"` are refused.

## How this fails

1. sh and the scanner disagree on where a here-document body ends, so a real command is read as
   data. Guarded by: the whole delimiter must match, an unclosed body is read as commands, and a
   real-bash probe with stub door programs.
2. A body runs through a program the guard thinks reads data. Guarded by: only readers, `tee`,
   `git` and `gh` take a body as data; python is read as code.
3. A write from a day folder climbs to the ledger by a spelling the word check misses. Guarded by:
   any `..`, `$`, backtick or `cd` keeps the blanket refusal.
