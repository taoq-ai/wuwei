# Implementation plan

Keep the existing report reader and its callers. Skip a quoted physical line before using splitlines.
Require only blanks after a closing fence marker. Improve the existing diagnostic without adding a refusal.
Point both native seat launch instructions to the guide and spell out the report fields.

Use regression tests in test_hook.py and test_charters.py. Compare the route corpus on origin/main and the candidate.
Regenerate the vendored plugin and check agents. Run focused tests and the whole suite.

Runtime remains 6,480 lines, with zero net added lines. No dependency or public interface changes.

Rollback is a revert followed by vendor and agent regeneration.
