# Plan: item-less questions for other tools (WUWEI-ASK-KEY)

## Approach

- `cli/wuwei/__main__.py` and its vendored copy:
  - `cmd_ask` takes `--repo` (checked against `repos`) and `--key`; with a key, the lookup and
    `_ask` run under `ws._locked` on `.wuwei/cache/ask.lock`. The posting body moves unchanged
    into `_ask`. The `ask.posted` row adds `recommend` and `key`.
  - `cmd_answers` joins item-less `ask.posted` rows with their `prompt` row by id.
- `tests/test_ask.py`: --repo, --key (sequential and two threads), the answers read, and the
  5.7.4 row and output without the flags.
- `docs/site/reference.md`: the flags, `wuwei answers`, and that ledger rows are internal.

## Constitution check

Stdlib only, no new module or config key, owner paths (evidence.py, guards.py, hook.py)
untouched, reuses `ws.record`, `ws._locked` and the prompt row `hook._answers` writes. Test first.
