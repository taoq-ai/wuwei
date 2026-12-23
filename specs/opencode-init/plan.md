# Plan

Follow [H1](../harness-host/plan.md#installation). Preflight every target and recheck
before each rooted atomic write. Append a SHA-256 comment to each file and verify it on upgrades.
Check for .git entries above the forwarder and identify the managed plugin by its template.
Check ownership and modes from the managed file and plugin entry up to the root.
Exercise the generated files through Node and sh.
