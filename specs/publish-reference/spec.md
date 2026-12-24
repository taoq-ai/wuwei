# Check and publish a boxed builder's commits

OC-PUBLISH-REFERENCE, G-22, full. The planner checks a released bundle away from live refs.
Only the checked commit may create the assigned branch or advance it from the agreed tip.

1. Refuse damaged or extra history and any forbidden change or secret, even one undone later.
   Keep the source and destination intact.
2. If another writer creates, advances or deletes the branch in either push window, preserve that state.
3. On success read back the exact commit on the one assigned branch.

## How this fails:

- A rename hides a protected source path.
- A missing hook lets a concurrent creation look like a fast-forward.
- The receiver accepts a stale advertisement after another writer advances the branch.

## Clarifications

The [contract](../harness-adapters/contracts/harness-adapter.md#publication) compares values.
A move away and back is invisible. The host owns release and the assignment.

## Assumptions:

Use a private local bare origin for replay until a production transport passes the same races.
Require a linear work history for this example. Revisit if builders need merges.
