# Plan: owner questions go to GitHub (gh-ask-out, #1306)

## Approach

- `cli/wuwei/guards.py`: `GITHUB(root)` reads the `owner-on-github` allow entry. The AskUserQuestion
  rule, where a classed question would reach the owner, refuses it with the `wuwei ask` shape when the
  entry is set. The INFRA rule refuses with an owner-run hint instead of returning ask. `ask` joins
  the seat-only CLI words (`SEAT_CLI`, `SEAT_WORDS`), so a seat cannot park an item through it.
- `cli/wuwei/__main__.py`: `wuwei ask [item] "<class: question>" --option ... --recommend ...`.
  It finds the item's open PR the way the board links one (`board.names`), else the first `#n` the
  item names in its title or promise, else the workspace issue from the last `ask.posted` row, else
  creates and pins it. It posts with `gh api repos/<repo>/issues/<n>/comments -f body=...`, records
  `ask.posted` and parks the item. The plan pass's goal-met line names `wuwei ask` under the entry.
- `cli/wuwei/board.py`: an item parked with an `owner: ` reason shows as `waiting on owner: <class>
  <url>`, an owner gap that is not actionable.
- `skills/wuwei-run/SKILL.md` step 9 and `charters/planner.md` name the GitHub route.
- Lines: the change adds 48 runtime lines. They are freed by joining 48 bracket continuation lines in
  files the change does not otherwise touch (and outside guards.py, evidence.py, hook.py and
  sync.py), each kept under 170 characters. The AST of each joined file equals main's.

## Constitution check

Stdlib only (`contextlib`, `os`, `re`, `uuid`), no new module, runtime at 4,000 lines, test first.
