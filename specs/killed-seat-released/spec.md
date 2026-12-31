# Release a killed seat

Trust the planner’s structured `TaskStop` success event to release the item immediately. Failures, malformed replies and unrelated stops leave it held. Ignore wording. Process exit and resumed agents remain outside this check.
