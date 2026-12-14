# Implementation Plan: owner answers are read per question type

**Branch**: `fix/answer-types` | **Spec**: `specs/answer-types/spec.md`

## Summary

Replace the prefix check in `hook._answers` with one full match of an offered label, and let the
goal met ruling also count `Met`.

## Technical Context

Python 3.11 stdlib. Tests in tests/test_hook.py, tests/test_plan.py, tests/test_ask_in.py and
tests/test_breaking.py. Runtime budget 4,400 lines; main is at exactly 4,400, so the change is net
zero.

## Constitution Check

- I. Stdlib only: yes (`re`).
- III. An auditor: no new door; the same rows are written, only fewer answers approve.
- V. Test first: 14 new or updated cases ran red on the base hook.py (31 selected, 17 passed).
- VI. Budgets: no config key; runtime stays at 4,400.

## Design

- `yes = bool((word := re.fullmatch(r'(yes|approve|accept|proceed|(met))(?: \(recommended\))?[.!]?',
  answer.strip().lower())) and not word[2])`: an affirmative label, not `Met`, for plan, exception,
  owner review and breaking rulings.
- The goal met ruling records `approved: bool(word)`, so `Met` and the affirmatives count there.
- A non-approving exception, owner review or breaking Proceed answer adds the note `<answer> approved nothing
  (only a lone Yes, Approve, Accept or Proceed does): act on it, or re-ask in new words with those labels.`
- `charters/planner.md` and `charters/shepherd.md` name the labels; `bin/wuwei agents build`.
- `docs/design.md` states the rule next to the owner question classes and in the goal met bullet.
- The vendored copy under `.claude/` is refreshed with `setup.vendor('.')`.

## Lines

hook.py one line replaced, two edited in place, two added for the note; the exception follow-up call
joins one line and the plan branch drops its `ws.cache_put(root, 'board', None)`, which
`plan.approve` already does: runtime 4,400 to 4,400.
