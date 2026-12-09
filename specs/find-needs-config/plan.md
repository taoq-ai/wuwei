# Implementation plan: find-needs-config

**Spec**: `specs/find-needs-config/spec.md`
**Item**: WUWEI-FIND-CONFIG, tier standard, goal G-15

## Technical context

- `cli/wuwei/ws.py` `find(start)`: callers `__main__._root`, `__main__` doctor, `hook.main` (payload cwd),
  `sync.restore`. Every WUWEI writer takes its root from one of these; `setup.init` makes a workspace on purpose.
- `hook._verdict_problem` already copies a verdict named under any `/.wuwei/verdicts/` into the root it is given.
- Runtime at the base: 4,344 lines of 4,400.

## Design

1. `find`: one predicate, `.wuwei/config.toml` is a file (`os.path.isfile`, which never raises) or `.wuwei/`
   cannot be searched, used by the redirect, the look-ahead boundary and the final scan.
2. `sync.restore`: `mkdir(exist_ok=True)`, a workspace only when the pull brought `config.toml`, and `rmtree`
   only a folder it made.
3. `charters/_gate.md`: the verdict path from `<workspace>`, then `wuwei agents build`; the SubagentStop refusal
   names `<root>/.wuwei/verdicts/`. Vendored copy refreshed with `setup.vendor`. One clause in SECURITY.md Hooks.

## Tests

- `tests/test_ledger.py`: a stray in a checkout and its linked worktree resolves the workspace above; a nested
  `config.toml` wins. Old-contract tests that used a `.wuwei/` without config now write one.
- `tests/test_hook.py`: `hook.main('SubagentStop')` with the checkout as cwd copies the verdict into the root and
  attests it there; the missing-line refusal names the absolute folder.
- `tests/test_sync.py`: restore into a stray folder, and a failed restore keeps the stray.
- `tests/test_charters.py`: the gate charter and the four sentinels name the `<workspace>` path only.
