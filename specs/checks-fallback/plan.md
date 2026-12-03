# Plan: read CI from the Actions jobs when check-runs answers 403 (wuwei-checks-fallback)

## Approach

- `cli/wuwei/gh.py` and its vendored copy: a `check_runs(repo, head)` function. It reads check-runs;
  on a `GhError` matching `\bHTTP 403\b` it reads `actions/runs?head_sha=<head>&per_page=100` and
  each run's `actions/runs/<id>/jobs?per_page=100`. `pr()` calls it in place of the direct read and
  keeps the newest-by-id rule.
- `tests/conftest.py`: the fake gh gains `checks` (an error check-runs raises), a `head_sha` answer
  on `actions/runs` and an `actions/runs/<id>/jobs` route built from the PR's rollup.
- `tests/test_evidence.py`: the acceptance scenarios through `evidence.gaps`.

## Constitution check

Stdlib only (`re`), no new module, evidence.py untouched, runtime at 4,214 lines under the 4,400
cap, test first.
