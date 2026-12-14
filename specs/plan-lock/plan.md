# Plan: plan writers take one local lock (WUWEI-1351-PLAN-LOCK)

## Approach

- `cli/wuwei/plan.py`: `items(root, strict=False)`; a `lock(root)` context manager over
  `ws._locked` on `.wuwei/cache/plan.lock` (via `ws._cached`), re-entrant per thread through a
  thread-local handle that is open while held; add, mark, approve, owe and followup run their
  bodies under `with lock(root) as rows`; merge takes it inside its suppress; save reads strictly.
- `cli/wuwei/upgrade.py`: `_add` saves under `plan.lock`.
- sync.py is untouched: it fetches before it calls merge, so no network call runs under the lock.
- `tests/test_plan.py`: the three acceptance scenarios and a missing-plan case.

## Constitution check

Stdlib only (`threading`, `contextlib`), no new module, no config key, test first. Runtime held at
4,400 lines: lines removed in ws.py (`_toml`), plan.py (`add_from`, `approve`, `followup`) and
`__main__.py` (flags through `command()`).
