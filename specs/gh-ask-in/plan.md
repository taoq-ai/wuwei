# Plan: an owner answer on GitHub is recorded like a widget answer (gh-ask-in, #1306)

## Approach

- `cli/wuwei/__main__.py`: `_answered(root)` runs at the start of `wuwei watch` under
  `owner-on-github` with `WUWEI_OWNER` set. For each `ask.posted` row not yet answered (no prompt
  row with its id) whose item is still parked on its URL, it lists the issue comments of the
  question's issue or PR, finds the question comment by id, and reads each reply quoting the id
  (and, for a head-bound class, each approving review). The checks run in order: login (not gh's,
  then the owner or the class's answerer), created after the question, review commit at the asked
  head, `updated_at` equal to `created_at`, review class refused for a comment, exact label
  (`_label`), GraphQL `lastEditedAt` null, PR heads unmoved. The first valid reply goes through
  `hook._answers` and restores the item; others are `ask.ignored` rows, one per URL and reason.
- `wuwei ask` tells the owner the exact lines to reply with (`<label> <id>`).
- `cli/wuwei/gh.py`: `edited(node)`, a comment's GraphQL `lastEditedAt`.
- gh's login once per pass, `WUWEI_BOT_LOGIN` when `GET /user` is refused; each issue read once per pass.
- `cli/wuwei/hook.py`: `_answers` copies `url`, `author` and `head` into the prompt row when given.
  A widget answer's kept entry never holds these keys.
- `cli/wuwei/evidence.py`: `owner_login` reads `WUWEI_OWNER` first.
- `cli/wuwei/board.py`: a parked item's row lists its ignored answers; questions with no item get
  one `owner` row. `adopted` reads gh's own login.
- `skills/wuwei-watch/SKILL.md` step 1 names the GitHub answers; `docs/site/reference.md` the
  watch row.
- Lines: the change adds 62 runtime lines. The owner's scope: ruling of 2026-12-01 raises the
  runtime budget from 4,000 to 4,400 lines for G-5 (constitution VI, design, AGENTS.md and the
  budget test). No lines are joined.

## Constitution check

Stdlib only, no new module, runtime at 4,000 lines, test first.
