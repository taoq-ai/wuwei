# Plan: bind a plan answer to the items shown (WUWEI-1349-APPROVAL-DIGEST)

## Approach

- `cli/wuwei/plan.py`: `SHOWN`; `digest(rows)` through the ledger's own `ws._digest` (sha256 of
  sorted JSON); `approve` takes `shown` and checks it under `lock`; `add` clears `approved` on a
  change to any `SHOWN` field.
- `cli/wuwei/view.py`: the line ends with the digest; the summary cuts the line at `; the plan`.
- `cli/wuwei/hook.py`: the `plan:` branch of `_answers` passes the question's `digest <hex>` and
  picks the note from `approve`'s result. The GitHub path (`wuwei watch`, `_answered`) already
  hands the posted question text to `_answers`; `_label` reads only the reply body.
- Tests: the widget and GitHub scenarios, the repo and goal change, and the old-contract tests
  and fixtures (plan questions now carry the digest of their plan).
- Docs: `skills/wuwei-run/SKILL.md` step 9 and `docs/site/concepts/the-day.md`.

## Probe (before the change)

`probe_1349.py` (kept in the PR body) in a `git archive` copy of main 1402142: add A, run
`wuwei plan view` and keep its Ask line, add B, answer Approve. Widget channel approved `['A', 'B']`;
GitHub channel (`Approve q1` reply, `wuwei watch`) approved `['A', 'B']`; `_label` returned
`'Approve'`, so the reply parse never sees the question text. The same probe at the branch head
approves nothing in both channels.

## Constitution check

Stdlib only, no new module or config key, test first. Runtime held at 4,400 lines (main was at
4,401): lines joined in plan.py (`add`, `owe`) and hook.py's plan branch.
