# Feature Specification: Defer to GitHub

## User Scenarios & Testing

### US1. Let GitHub enforce its default branch policy (P1)

When GitHub proves that every change to the default branch needs a PR and no actor can bypass
the rule, a direct push, direct branch write, or PR merge can reach GitHub. Missing, bypassable,
or unreadable policy retains the existing refusals. Outbound secrets, records, protection edits,
and gate evidence before ready or reviewer requests remain guarded.

### US2. Set up a missing ruleset (P2)

An owner can set up all configured repositories in one run. An existing ruleset stays intact.
A repository with no branches can receive a single root commit on its default branch. The owner
reruns setup after that push. Later default-branch pushes follow the normal policy.

## Requirements

- FR-001. Trust only enforced no-bypass PR requirements for the actual repository and branch.
- FR-002. Verify emptiness live and limit initialization to a single non-force root commit.
- FR-003. Create an active ruleset for the default branch with no bypass actors and preserve the
  required checks already named by the repository. Report inability to write in one line per repo.
- FR-004. Preserve guards for outbound secrets, records, protection writes, and review readiness.

## Success Criteria

- SC-001. Tests distinguish protected, bypassable, unprotected and unreadable policy.
- SC-002. A first push gets through and a second push to the unprotected branch is refused.
- SC-003. A second setup run leaves existing rulesets intact and adds no duplicates.
