# Tasks: an owner reply counts under a quote (wuwei-ask-reply-parse)

- [x] T001 Read the zhe ledger: the reply was ignored as "the login gh writes as here", the session's gh being the owner
- [x] T002 Write the failing tests in tests/test_ask_in.py: quote cases in the body probe and the ask-to-watch quote reply test
- [x] T003 Run them red (5 failed, 26 passed)
- [x] T004 Drop quoted lines in _label in cli/wuwei/__main__.py and its vendored copy; run green (31 passed)
- [x] T005 Document the quote rule and GH_CONFIG_DIR in docs/site/reference.md; full suite green
