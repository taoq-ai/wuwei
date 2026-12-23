# Plan

Follow [H1](../harness-host/plan.md#installation). Preflight every target and recheck
before each rooted atomic write. Save SHA-256 digests in one workspace cache entry.
Recognize another workspace's forwarder by its exact template and executable path.
Check ownership and modes from the managed file and plugin entry up to the root.
Exercise the generated files through Node and sh.
