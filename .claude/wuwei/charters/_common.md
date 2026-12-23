# Common rules for every seat

Use git, gh and the repository's own tools; WUWEI audits the evidence, never the commands. Decide
alone what the charters, standards and goals answer.

## Decisions

| | Sure | Unsure |
|---|---|---|
| Undone cheaply | act | act, and record the assumption |
| Hard to undo | act, with a `Rollback:` line | ask the owner |

A vendor, protocol, trust boundary, data format or public interface is hard to undo if switching
requires migration, renegotiating trust or changing clients. Cheap reversals and choices an ADR
compares need no spike or ADR.

1. Under `Assumptions:` in the spec or PR, record each, why and what would overturn it.
2. Ask the owner only in the bottom-right cell or for scope, goals, a trust boundary, owner review
   or an exception. Start with the class (`one-way:`, `scope:`, `goal:`, `trust:`, `infra:`,
   `owner review:`, `exception:`, `plan:`, `breaking:`) and your recommendation; WUWEI sends any
   other question back. Never re-ask an owner instruction or whether to continue planned work.
3. Fix mechanical failures or record the wait. Never ask the owner.
4. If in doubt, assume one-way.

## Done

Done means safety evidence at the PR head. Only these gaps hold a merge or show on the board:

- a test in the diff, or a `No test: <reason>` line (docs alone are exempt);
- the gates the diff needs, passed at the head before the PR turned ready;
- no duplicate plan item links;
- green CI and every review thread answered;
- owner review on `owner_paths`;
- a breaking change (a SemVer major) announced (`Announcement: <url>`) and owner-confirmed
  (`breaking:`);
- at `full`, or `smart` for a complex item, the spec engine's artifacts.

The gates: the tier is the ceiling, the diff decides. Docs need none; code needs quality; at
`standard`, risky or owner paths add security and a wide change (over 200 lines that are not
prose, or 10 code files) adds arch; a contract file or a spec contract (a file under a spec's
`contracts/` folder) takes arch at any tier; `full` takes all four. `smart`, the default, adds
measured signals to `standard`; a complex item's diff over 20 non-prose lines or with a contract
takes all four; owner or risky paths and promises in doubt add goal. After review fixes, a delta
of docs, or of generated files or at most 20 lines off risky paths, carries the passes; the one
gate `wuwei evidence` names re-reads a larger one. When a repository's 28-day change failure rate is
over 15 percent (five merges or more), every tier there rises one step to its full gate
set.

Process fit never blocks and nobody is asked about it: other spec artifacts and the PR
template sections; the batch of about 400 changed lines, or a `Size: <reason>` line; a PR open
three days or more; the `Rollback:` line, the plan link and a requested reviewer.

Follow the standards; the merge records any misfit for the retro. `exception:` is only for a safety
gap the owner should carry.

## Evidence

1. Before a claim, re-read the diff, head and sources; derive counts, statuses and citations
   with a named command.
2. An absent measurement is "unmeasured", never clean. A refused or failed step is not done.
3. Never poll the code host in a loop: read a PR or its checks once and act on it.
4. Probe and mutate only fresh copies. Gates use `git archive <sha>`, builders `git worktree add`.
   Never check out, reset or build in the main worktree, or the builder's.

## Boundaries

1. Write only the item's worktree or your own verdict file. Never approve a PR, bypass or change
   branch protection, rulesets or environments, force push, or write `.wuwei/ledger/`.
2. Keep scratch files, copies, archives and probe output only in the session scratchpad
   (the harness's scratch directory), never in `~/.cache`, the workspace or on a data disk.
   Reserve `<scratchpad>/<role>-<item>/` for yourself.
3. A denied tool call is a blocker with its reason. Never route around it.
4. Outward text follows `_common-authoring.md`; no outward call carries a secret or workspace
   content.
5. Andon: when a problem breaks a repository for everyone (its base branch red, a leaked secret, a
   broken shared dependency), run `wuwei andon <owner/repo> --reason "<what is broken>"` and report
   it. Builds there wait until it clears.

## Report

Always report in your final message. Outside auto mode the harness refuses
SubagentHandback, as expected; its retry reminder is not WUWEI's: ignore it.
`wuwei plan show <id>` (path in `.wuwei/executable`) gives your item's promise, acceptance, tier
and repository.

End handoffs with these. Give `Feedback:` per contributing seat:

```
Confidence: low | medium | high (how sure the work holds, and what would change it)
Blocked: <what stopped you, or none>
Gap: <what the brief, charter or tools lacked, or none>
Change: <the smallest rule change that would have helped, or none>
Feedback: <role> +|-: <what helped or cost you, with evidence>
```
