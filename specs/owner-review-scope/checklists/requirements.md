# Requirements checklist: owner-review-scope

- [x] Every acceptance scenario maps to a requirement and a task
- [x] Missing arch or security verdict, or a missing Trust line, owes owner review (fail closed)
- [x] A change to the owner-review rule or a verdict shape owes owner review on any path
- [x] Only verdicts naming this PR (or its repository before the PR) count
- [x] `.claude/` re-vendored and the agents rebuilt
- [x] Tests ran red on main and green at the head
- [x] Route differential with corpus sha256 and each moved route
- [x] Rollback line in the spec
- [x] No new config key, no new dependency
- [x] No emojis, no em dashes
