## What and why

The planner records the promised outcome and measurable results before a builder starts. The plan view flags incomplete approved items. The launch check reads the plan, and reviewers use those same lines in their briefs and verdicts.

## Breaking change and migration

This is a SemVer major change. Planners and automation that launch builders for items without a nonblank promise and at least one nonblank acceptance line now receive a refusal, even for approved items. Gate authors and tools that generate briefs or verdicts must include explicit quotes for every acceptance line.

1. Run `wuwei plan show <id>`. Reuse the item's title, scores and other options in `wuwei plan add <id> ... --promise "<outcome>" --accept "<measurable result>"`. Repeat `--accept` for additional results. For example, a plan using the default scoring method can use the following command.

   ```sh
   wuwei plan add I-1 "Count rows" --value 5 --time 3 --risk 2 --size 2 --promise "Report the row count" --accept "Two input rows print 2"
   ```

2. Review the revised plan for approval and retry the launch.
3. Put `> Two input rows print 2` on its own line in the gate brief and again under `## Probes` in the verdict. Give the observed result below each verdict quote. A missing brief quote cannot be supplied later by the verdict.

## Assumptions

The planner and reviewer judge whether a result is measurable. The hook checks presence and verbatim text. Existing plan files need no format conversion.

## Tests

`python -m pytest -q` passed 6,469 tests with three skips. `bin/wuwei agents check` passed and the vendored hook matched byte for byte. The runtime uses 4,399 of 4,400 lines.

Regression tests cover missing and blank fields, retry after a plan update, session builders, inline and file briefs, redirects, shell escapes, unreadable plans, direct and delayed transcript checks, and quote placement.

The route corpus passed all 319 cases on main and the branch. Decisions and reasons matched byte for byte. The corpus SHA-256 is `200af54698bff1e0a09d410632590269f262f1829f398a6880d6c6a682aef9e7`.

A Bash probe generated 300 commands and ran all 300 against local stubs. It crossed role, item position, completeness, quoting, file paths, redirects and working directories. All delivered the expected argument and all launch decisions matched.

## Review notes

The checks ran offline with synthetic transcripts. Live session event delivery remains unverified.

Size: The change includes generated agents, the vendored runtime and regression tests for each launch path.

Rollback: Revert the acceptance checks and matching charter changes together. Existing plan fields remain readable.

---
<sub>[WUWEI 5.11.0](https://taoq-ai.github.io/wuwei/) · Item `WUWEI-ACCEPT-FIRST` · Acceptance before code · Goal G-15 · Tier standard</sub>
