# Plan: owner-review-scope

## Technical context

Stdlib Python 3.11, `cli/wuwei/` (runtime cap 4,400 lines). Touched: `verdict.py` (parse, FORMAT),
`evidence.py` (`owned`, a new `owner_due`, the owner gap in `gaps`), `report.py` (day merges),
`charters/_gate.md`, `charters/sentinel-security.md`, docs. No new config key, no new door.

## Design

- `verdict.parse`: `Trust:` field, `none`/`no` -> `''`, `widened[: text]` -> text or `'widened'`,
  else `None`. Strict: a security verdict needs it.
- `evidence.owned`: an `always:` prefix is stripped before matching.
- `evidence.owner_due(root, repo, ref, item_id, files, owners)`: the reason owner review is owed, or
  `''`. Order: rule change, always-review, then on owner paths the latest arch and security
  verdicts for this PR (missing reads as owed with the old text).
- `gaps`: owed and not approved -> the owner gap; owner paths and not owed -> process line
  `owner_paths carried by the gates (<gates>): <paths>`; `PROCESS` matches it.
- `report.day`: such process lines print as their own merge line, not as process gaps.

## Constitution check

Stdlib only, test first, shortest diff, no speculative option. The rule tightens on missing
measurements (fail closed). Guard tests per AGENTS.md: route corpus on main and head, mutants on
both copies.
