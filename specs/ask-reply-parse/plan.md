# Plan: an owner reply counts under a quote (wuwei-ask-reply-parse)

## Approach

- `cli/wuwei/__main__.py` and its vendored copy: `_label` joins the body's lines that do not start
  with `>` after spaces, then matches as before.
- `tests/test_ask_in.py`: quote cases in the answer-body probe (accepted and refused), and one test
  from `wuwei ask` through the fake gh writing as its own login to a recorded quote reply.
- `docs/site/reference.md`: the quote rule and `GH_CONFIG_DIR` for a bot identity.

## Constitution check

Stdlib only, no new module or setting, owner paths (evidence.py, guards.py, hook.py) untouched,
runtime one line longer, test first.
