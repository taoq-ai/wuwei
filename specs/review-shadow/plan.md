# Plan for WUWEI-REVIEW-SHADOW

Use the existing CLI and Python standard library. Validate one snapshot, index
its locations once, flush the request before reading a bounded reply, then
validate all findings before judging them. No new door, configuration or storage.
Exercise the CLI with host calls forbidden and check the runtime budget and copy.

## Assumptions

The caller supplies numbered lines because it already gathers context and can
identify changed lines. Revisit if callers can supply only unified patches.
A proven defect takes precedence over an unresolved lead because it already
requires a change. Revisit if comparison needs to defer all mixed cases.
