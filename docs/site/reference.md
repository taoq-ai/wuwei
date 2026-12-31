# Reference

## Commands

| Command | What it does |
| --- | --- |
| `wuwei init [dir] [--cloud] [--codex] [--opencode] [--rulesets]` | Create the workspace and merge Claude Code settings. See [setup options](#setup-options). |
| `wuwei background <path> --item <id>` | Register a new Codex builder job file on Linux or macOS. |
| `wuwei background <path> < brief.md` | Start the registered job with a brief on stdin. See [Codex](concepts/codex.md). |
| `wuwei seat opencode` | [Start a seat](#opencode-seat-admission) in OpenCode on Linux. |
| `wuwei seat join JOB` | Release the result of a finished seat once. Exits nonzero while it runs. |
| `wuwei --help`, `wuwei <command> --help` | Show usage. Ask for seat help inside OpenCode. |
| `wuwei sent owner/repo#n <link>` | Record a review request posted outside the session |
| `wuwei sync` | Pull, then push `.wuwei/` on the `wuwei/state` branch |
| `wuwei doctor` | Install, workspace, ledger, harness rules, and each door's strength per repository |
| `wuwei plan [--json]` | The ranked plan; `--json` for machines |
| `wuwei plan show <id>` | One item as JSON, promise and acceptance included |
| `wuwei plan add <id> "<title>" --goal G-n --repo owner/name --value 5 --time 3 --risk 2 --size 2` | Add or update an item. All four scores are required. See [plan options](#plan-options). |
| `wuwei plan add --from <file>` | Add the lead's candidates (`.wuwei/candidates.json`): a list, or `{"candidates": [...]}`, each with an `id`, a `title` and all four scores. A wrong shape or a missing `id` or `title` adds nothing. A candidate with missing scores stops the import there, and the ones before it stay in the plan |
| `wuwei plan restore <id>` | Reopen a parked or dropped item |
| `wuwei plan park <id> --reason "..."` | Park the item. Use `wuwei plan drop` or `wuwei plan done` with the same arguments to drop or finish it. |
| `wuwei plan run <id> --reason "<what ran, what it showed>"` | Record run evidence for an operations item; refused without `--reason` or `--job` |
| `wuwei plan run <id> --job <job file>` | Register a Codex companion job file; the board shows its state (running, completed with the HANDOFF path, failed, asked a question, or `job state unreadable`) |
| `wuwei plan session <id> <session id>` | Record the builder session of an open `--host session` item; while the item is open the board counts it as a live builder seat and names the session, and with no PR and no event for four hours shows the row stale; refused for an item with host `agent` or a done, parked or dropped item |
| `wuwei plan pass --reason "..."` | Show the handover, claim one item on takeover with a session ID and reopen the day |
| `wuwei plan pass --input FILE` | Start an unattended pass from `/wuwei-run <file>` with a [planner trigger](https://github.com/taoq-ai/wuwei/blob/main/docs/design.md#planner-trigger-input) |
| `wuwei plan view [--html]` | The plan as a view: writes `.wuwei/plan.html`, prints a summary and the question line (`--html` prints the page). Beside the build hours it shows an AI estimate: open size points times this workspace's seat wall-clock per size point (builders and gates of items merged in the last 28 days), unmeasured below 5 items |
| `wuwei status [--json]` | Text shows your items in this lane. `--json` and shells without a session ID keep the whole board. Use `--all` to include process gaps. Past the WIP limit, an approved item with no PR shows `queued` |
| `wuwei review --shadow` | Compare an offline opinion with your own decision on one PR head (trial) |
| `wuwei evidence owner/repo#n [--json] [--record DIR]` | List safety gaps and exit 1 if any remain. Use `--record DIR` to save a replay case. |
| `wuwei report [--day YYYY-MM-DD] [--snapshot]` | The day report. `--snapshot` lists open items from the local plan without reconciling the board. Merge history still uses the code host. |
| `wuwei report --dora [--window 28]` | The DORA keys per repository |
| `wuwei close` | Write the day report and a handover for open work |
| `wuwei andon owner/repo --reason "..."` / `--clear` | Pull or clear the cord on one repository |
| `wuwei ask [<id>] "<class: question>" [--option <label>] ... --recommend <label> [--repo <owner/name>] [--key <key>]` | Post an [owner question](#owner-questions) on GitHub and park the linked item. |
| `wuwei answers [--key <key>] [--json]` | Each question asked with no item: its key or ID, your answer's label or none, and the URL. `--json` adds the options, the recommendation and the answer's time, author and URL. Other tools read questions and answers here and post through `wuwei ask`, never in the ledger |
| `wuwei owe <thread link> "<what>" --who <name> [--within 4h] [--item <id>]` | Use `--due <ISO>` for an absolute deadline. With `--item`, [wait for a result](concepts/watch.md#owed-replies) until the item is done or dropped. For example, `wuwei owe thread-42 "Post the rollout result" --who team --item A`. |
| `wuwei watch [--record "<summary>"]` | Collect [owner replies](#owner-replies), show the last pass and replies owed, or record a pass. Plain watch can offer a Claude Code planner [due checkpoints](concepts/the-day.md#checkpoints). |
| `wuwei watch --shepherd` | Request [unattended merges](#unattended-merges) for eligible PRs with `auto-merge` enabled. |
| `wuwei watch --wait [--max 1h]` | Wait for a job, seat, owner answer, reply deadline, planned PR change, day-end notice or day end. Poll every 30 seconds. A slow read continues across polls for up to 75 seconds. A timed-out listing retries on the next poll if time remains. Results are checked within one poll of completion. A quiet timeout prints nothing. Durations use s, m, h or d. |
| `wuwei watch --due` | Check once and list pending reasons. A planner sees every unheld ID in its lane once, in score order. Both checks collect verified replies to posted questions. A queued answer is recorded as stale if the parked item changed or the question was already answered. |
| `wuwei watch --ack "<summary>"` | Record the scheduled pass silently and acknowledge the last observation. Run plain watch during an active pass to handle day-end notices and extensions. |
| `wuwei status --all` | Every lane and session, including process fit. Plain status and watch show your own work. |
| `wuwei digest [--since <time>]` | Show [changes and waits](#digest). |
| `wuwei idle` | Write the handover for open work and exit 0 when no seat runs (except the automatic steward at day end), no item moves (a seat, a job or CI on it) and the owner wrote nothing in a planner session for 20 minutes, with `checkpoint` or `full close due` (past the day end, no retro today); exit 2 (unknown) when only that is unmeasured, with no planner transcript readable; else exit 1 and why |
| `wuwei watch --extend 1h --source "<where>"` | Extend the day once by `1h` or `3h` at the owner's request (`WUWEI_DAY_END`, else 17:00). See [day end](#day-end) for GitHub notices and OpenCode. |
| `wuwei config [key value]` | Show, or set one of the seven keys; setting runs in your own session only, a seat is refused |
| `wuwei verify` | Check the ledger's hash chain |
| `wuwei agents [check]`, `wuwei agents build` | Check or build the role agents from the charters |
| `wuwei --version` | The plugin version |
| `wuwei hook <event>` | Called by the harness only |

## Setup options

`wuwei init` creates `.wuwei/` and merges allow, deny and ask rules into
`.claude/settings.json`. See [getting started](getting-started.md).

- `--cloud` copies the plugin into `.claude/` for Claude Code web sessions.
- `--codex` writes role agents and door rules into `.codex/`.
- `--opencode` installs the Linux forwarder, project command and skills.
- `--rulesets` creates a default-branch PR ruleset without bypass in each configured
  repository with no rulesets. It requires a PR and preserves required checks. The new ruleset
  requires zero approvals. Setup uses the active
  `gh` token. Push a root commit first in an empty repository.

## Plan options

`wuwei plan add` updates an existing ID in place. Parked items stay parked until
`plan restore`, or your answer when they were parked for a question. Reopened items compete for automatic approval again on limited goals.
When someone else closes the latest PR without merging, the board waits for `wuwei plan restore <id>` even on an open item. A direct launch still works.
Like merges, declines count only among the 100 most recently updated closed pull requests. The higher PR number breaks ties in close time. Cached open lists and logins can delay or offer work early for one cache period.
Changing the promise or acceptance clears approval. Use `--lane` to choose an [item lane](#item-lanes).

- Give `--link <url>` or a candidate's `link` to record the source in `plan show <id>`.
  Another ID cannot reuse it, even after a drop. Only trailing slashes are ignored.
  A batch reports each conflict with the existing ID, status and reason, adds the
  independent candidates and exits nonzero. Candidates with missing dependencies get their own refusals.
- Supply `--why`, `--promise` and one `--accept` per scenario. All four scores of the workspace's
  ranking are required: `--value`, `--time`, `--risk`, `--size` for WSJF (the default; each 1, 2, 3, 5, 8, 13 or 20) or
  `--reach`, `--impact`, `--confidence`, `--effort` for RICE.
- Choose `smart` (default), `light`, `standard` or `full`. Give `--domain "clear: evidence"` with one line of
  evidence for `clear`, `complicated` or `complex`. Use `--in-doubt` if the promise may be wrong.
- Choose `--class` from `expedite`, `fixed-date`, `standard` and `intangible`.
  Only one expedite item can be open. Repeat `--after <id>` for dependencies.
  Missing items and cycles are refused.
- `--host` accepts only `agent` (default, a native seat) or `session` (a separate
  builder session). It selects the builder only. Gates stay with the planner.
  A planner’s successful `TaskStop` releases the seat’s item immediately. A seat stopping its own child leaves the child’s record unchanged. If the session dies, the process is killed another way, or the reply differs from the formats observed in Claude Code 2.1.355 to 2.1.358, the seat counts as live for six hours from launch. Resuming a stopped seat does not make it count as live again.
- Link a taken-over PR without a footer with `--pr owner/repo#n`. Otherwise the
  board reports `PR owner/repo#n not linked`.

## Planner trigger

Use `wuwei plan pass --input FILE` without `--reason`. Supply UTF-8 JSON inside the
workspace, up to 65,536 bytes. For example, `{"reason":"scheduled check"}`.
Optional fields are `source` and `intake` (a list of objects with `link` and `text`).
Repeating identical input on the same local day prints `already read`.

## Owner questions

Use `wuwei ask` from the planner in Codex or with `owner-on-github` in `allow`.
Set `WUWEI_OWNER` to the owner's login. Point `GH_CONFIG_DIR` at a separate
writer's gh config, such as a GitHub App's. Seats cannot ask.

Start with an [owner class](concepts/decisions.md#asking-the-owner). Repeat
`--option` for the labels and use `--recommend` to pick one. Questions starting
with `one-way:`, `trust:` or `owner review:` require the item's open PR and an
approving review at its head. Only these can omit labels. A recommendation is required.

WUWEI mentions the owner in one comment on the item's open PR, then falls back
to its issue (numeric ID or `issue` field), then a workspace issue it tries to pin.
For plan approval and goal completion omit the ID to use that workspace issue.
With no item ID, use `--repo` to choose a configured repository instead of the first in `repos`.
An unconfigured repository is refused. Repeating `--key`, even concurrently,
returns the first URL without posting again.

The ledger records the question as `ask.posted`. The item waits on the board
with reason `owner: <class> <url>`.

## Owner replies

In Codex or with `owner-on-github`, `wuwei watch` checks open questions.
It records a valid answer like a session answer, with the URL, author and
PR head where applicable, then restores the item.

Reply after the question with exactly `<label> <question id>`. WUWEI ignores
blank lines and quoted lines starting with `>`. Edited replies do not count.
For `one-way:`, `trust:` and `owner review:`, approve the PR at the requested
head. If the head moves, ask again. The board shows why a reply was ignored.
WUWEI keeps no ignored reply text.

The reply must come from `WUWEI_OWNER` or an authorized extra login.
Set `WUWEI_ANSWERER_PLAN` for plans, `WUWEI_ANSWERER_GOAL` for goal completion
or `WUWEI_ANSWERER_SCOPE` for scope on an item with an open goal.
Each setting names one extra login. The writer's login never counts.
WUWEI reads it once per pass. Set `WUWEI_BOT_LOGIN` if an App token cannot
read `GET /user`. Without a writer login no answers are read.

## Day end

Seats cannot run `wuwei watch`. Set `WUWEI_DAY_END` to a local time in `HH:MM`.
With `owner-on-github`, watch posts a notice in the last 30 minutes and reads
the owner's Extend answer. Past the end it says to start no new seats.
In OpenCode, answer that notice to extend the day. Direct `--extend` is refused.

## Digest

Run `wuwei digest` for new merges, run results and waits in your scope.
The first digest looks back one day. An unchanged digest is silent.
Use `--since` with an ISO time to preview without advancing the mark. See [delivery and retries](https://github.com/taoq-ai/wuwei/blob/main/docs/adr/0005-digest-delivery.md).

## OpenCode seat admission

Inside [OpenCode](concepts/opencode.md), run `wuwei seat opencode --help` for
the required order. Use the workspace root and a qualified box.

```text
wuwei seat opencode --role ROLE --item ID --repo OWNER/NAME --ref BRANCH --head SHA --model MODEL --effort LEVEL --brief NAME
```

Use `builder` or a sentinel role, the open plan ID, the full head SHA and a
qualified model and effort. For a builder the branch is the lowercase item ID.
For a reviewer use the linked PR branch.

Put the brief in `.wuwei/briefs/NAME`, readable by you alone. The name takes letters,
digits, `_` and `-`. The brief needs one `Role:` line and one `Item:` line that match the
command. A reviewer's brief also quotes each acceptance line of the item on a line of its
own, after a greater-than sign and one space, for example `> test passes`. A builder's item must be approved and have a promise and
acceptance lines.

Success records `seat.admitted`, prints the job ID and starts the worker, which has
30 minutes. `wuwei seat join JOB` releases its result once. See
[how to run a seat](concepts/opencode.md#run-a-builder-or-reviewer).

## Shadow review

This command is a trial. The exchange and JSON formats may change.
Run `wuwei review --shadow < snapshot.json 3< reply.json` on Linux or macOS.
The caller supplies one UTF-8 JSON object with these fields.

- `repo` (owner/name), `number` (positive integer), `head` (40 hex digits),
  `title` and `body` (strings, body may be empty).
- `diff` and `context` are arrays of numbered lines such as
  `{"file":"main.py","line":12,"text":"+return total"}`. Keep the change
  marker in diff text. Use positive line numbers and repository-relative paths.
- `evidence` is the complete array from `wuwei evidence owner/repo#n --json`.

The first stdout line contains the review `method`, reply `schema` and snapshot
as untrusted `data`. The caller can read that line, obtain a reply, write it to
descriptor 3 and close the writer. WUWEI calls no model or network service.
The reply is one UTF-8 JSON object of at most 1 MiB, for example
`{"head":"0123456789abcdef0123456789abcdef01234567","findings":[]}`.
The reply must name the same head, ignoring hex letter case.
Each finding needs a supplied `file` and `line` pair, a concrete `failure` string,
`severity` (low, medium, high or critical) and `state` (proven, refuted or open).

Read the final JSON line for `head`, `opinion`, `reason`, `findings`, `gaps` and
`eligible`. At medium or higher, any proven finding means `fix`, otherwise
an open lead means `hold`. All other valid replies mean `approve`. Only approval
with no gaps is eligible. A malformed reply, wrong head or unreadable channel
gives a hold with a reason. Invalid snapshots and Windows produce just the
hold line. Ignore unknown keys. On `hold`, nonempty `findings` means an open
lead and empty `findings` means the run failed, so skip it in comparisons.
Use the opinion for comparison only. This command can neither vote
nor merge and changes no gate.

## Item lanes

Set `WUWEI_LANE` before starting a session so its hooks and commands inherit the
same lane. New items belong to that lane. Sessions without a setting and older
items without a lane use `default`.

To queue work for another session, include `--lane b` in `wuwei plan add`.
With `--from`, this flag overrides each candidate's optional string `lane`. Updating an
item without specifying a lane keeps its current lane.

`wuwei plan` and `wuwei status --all` show all items and label named lanes. Only the owning lane can launch
a builder, register a job with `wuwei plan run <id> --job`,
or record a hosted builder with `wuwei plan session`.

Give builders a plain `Item: <id>` line. Copy the full plan ID, including any spaces or
punctuation. Leave off Markdown and trailing prose. A missing, unknown or conflicting
item stops the launch. Gates can review items in any lane. A gate uses the same item
line when present. Otherwise it reads the full ID after the first inline `Item:`,
as in `Review Item: OP/42`.

Use string IDs in candidate files and synced plans. For example, write `"42"` for
a numbered item. A numeric ID stops the import or sync and leaves the plan intact.

## Configuration

`.wuwei/config.toml` has seven keys. Everything else is discovered or part of the process. Only your own session changes it and
`.wuwei/plan.json` (`wuwei config <key> <value>`, the `wuwei plan` actions that write, an edit or a redirect); a seat reads
them (`wuwei plan show`, `wuwei plan view`, `wuwei config`, `cat`) and is refused any write, so it cannot change its own gates.
With `auto-approve` in `allow`, `wuwei plan view` fills available slots by score on each open goal of `.wuwei/goals.md`, from any session.

| Key | Default | Meaning |
| --- | --- | --- |
| `repos` | the origin of the init directory | the repositories in the workspace |
| `owner_paths` | `[]` | glob patterns you review yourself when arch says `Breaking: yes`, security says `Trust: widened` or either verdict is missing; an entry that starts `always:` (`"always:infra/**"`) asks every time |
| `prioritisation` | `wsjf` | `wsjf` or `rice` |
| `tracker` | `github` | issue tracker label. Only GitHub is supported |
| `telemetry` | `true` | local tool-call traces |
| `models` | `{}` | your rows over the [model table](concepts/models.md): `"<role>[ <tier>]" = "<model> <effort>"`; set with `wuwei config models "builder light=opus medium"` |
| `allow` | `[]` | Workspace [options](#allow-options) for approvals, owner questions, settings and merges. |

### Protect fitness checks

A fitness check is a test or CI step that holds a limit: a size budget, a forbidden import, a coverage floor. The agent that
writes the code should not be able to loosen it unseen. List the files that hold the check with `always:`:

```toml
owner_paths = ["always:tests/fitness/**", "always:.github/workflows/ci.yml"]
```

`wuwei evidence` then asks for your review on each pull request that changes one of them, even when every gate passed.
The other parts stay where they already are, so there is no extra key:

- the limit is in the check itself, so list that file, and any file it reads the limit from;
- the owner is you: the login in `WUWEI_OWNER`, or the one `gh` is signed in with. Your approving review or
  `owner review:` answer at the PR's head clears the gap. A `CODEOWNERS` approval is GitHub's own rule and does not;
- the reaction is the check's own: a violation must turn a CI check red, because WUWEI sees neither a local failure
  nor a failed step that its job ignores.

The quality gate plants one violation for each check a change touches or puts to the test, and expects it to fail.

### Allow options

`wuwei config allow <names>` replaces the whole list across the workspace.
For example, `wuwei config allow "admin-merge, auto-approve"` writes
`allow = ["admin-merge", "auto-approve"]`.

- `require-approval` asks for more evidence, unlike the other options. Before a merge
  or enabling auto-merge, the latest review from an eligible account must approve
  the exact head. GitHub must mark the account as `User` and confirm write access.
  WUWEI excludes the author and the login in `WUWEI_BOT_LOGIN`, ignoring case.
  Automation using any other ordinary user account with write access counts.
  Set `WUWEI_BOT_LOGIN` to that login or give the account no write access.
  This check includes releases and repositories with verified GitHub rules.
  An owner review ruling cannot substitute for a review.
  Keep this value in later `wuwei config allow` commands. Remove it by hand in
  `.wuwei/config.toml`.
- `admin-merge` suppresses the gap for a merge GitHub blocks for an unidentified reason.
  WUWEI always refuses `gh pr merge --admin`. Eligible default-branch operations
  defer under [verified GitHub rules](concepts/doors.md).
- `auto-approve` lets `wuwei plan view` and `wuwei plan add` approve open items on
  open goals up to their optional `Limit:` without a `plan:` question. These are headings in `.wuwei/goals.md`
  you have not ruled met. Other goal labels still wait. Each `plan.approved`
  ledger row carries `auto: true` and the view line. See `wuwei report`.
- `repo-settings` lets your Claude Code session in `default`, `acceptEdits` or
  `auto` [ask before each settings write](concepts/doors.md#repository-settings).
  Add it by hand to `.wuwei/config.toml`. A restored config omits it.
- `owner-on-github` routes every owner question to GitHub. The question tool
  refuses the question and names `wuwei ask`. Infrastructure commands are
  refused too. Park the item as an owner-run step.
- `auto-merge` enables [unattended merges](#unattended-merges).

### Unattended merges

Add `auto-merge` to the existing `allow` list to opt in across the workspace.
Only the planner session runs `wuwei watch --shepherd` during a pass. It checks each open
PR on its own board again and requests a squash merge at the checked head when
`wuwei evidence` has no safety gaps. Drafts, unresolved findings and incomplete
security gates wait. GitHub still decides whether the merge is allowed.

The board names files that need you to merge, including renames. These are
your `owner_paths` and the merge, review, verdict and attestation files in
`OWNER_ONLY` in `cli/wuwei/evidence.py`. A refusal leaves that head with you.
The ledger records each attempt as `auto.merge`. Only a confirmed merge adds
`merge.checked` with its process notes. This mode requires a clean merge state,
complete check pages and current requirements. It accepts no gate exceptions,
imported passes or admin bypasses.

The pass pauses a repository when its 28-day change failure rate exceeds 15%
with at least five merges, or the rate cannot be read. The next pass checks
again. Remove `auto-merge` to turn unattended merges off.

## Files

| Path | Holds |
| --- | --- |
| `.wuwei/plan.json` | the running queue |
| `.wuwei/goals.md` | the goals, the direction |
| `.wuwei/plan.html` | the plan view you approve |
| `.wuwei/handover.md` | the local handover, rebuilt on each pass and excluded from sync |
| `.wuwei/standards.md` | rules the retro promoted, per role; a `Review requests: <where>` line names where reviews are asked; a `Generated (<owner/repo>, <date>): <globs>` line names files, off risky, owner and contract paths, whose change after a pass needs no delta review |
| `.wuwei/verdicts/<item>/` | the sentinels' verdict files |
| `.wuwei/ledger/<clone>.jsonl` | the hash-chained record, one file per clone; its row format is internal and may change, so tools use `wuwei ask` and `wuwei answers` |
| `.wuwei/.gitignore` | keeps the state out of working branches; it travels on `wuwei/state` |
| `.wuwei/traces.jsonl` | local telemetry |
| `.wuwei/days/<date>/report.md` | each close's report |
| `.wuwei/retro/<date>.md` | the steward's retro |
| `.wuwei/canary` | the workspace canary token |

## PR body lines

| Line | When |
| --- | --- |
| `` <sub>[WUWEI <version>](https://taoq-ai.github.io/wuwei/) · Item `<id>` · <title> · Goal <G-n> · Tier <tier></sub> `` | End with one footer per item. Omit the old `WUWEI-Item: <id>` line. It still links on its own. |
| `No test: <reason>` | a change no test can hold |
| `Size: <reason>` | over about 400 changed lines |
| `Rollback: <how to undo>` | full tier, or `owner_paths` touched |
| `BREAKING CHANGE: <what>` (and `!` in the title) | a major only: an incompatible change to the public API, as [Breaking changes](concepts/evidence.md#breaking-changes) declares it; a stricter check of a rule the docs already state is a `fix:` (a patch) with release notes in the body |
| `Announcement: <url>` | a breaking change: one http(s) URL alone on the line, without brackets, of a communication that already exists (a PR or issue comment, or a published release note or migration guide); a changelog entry written at release does not count |

## Verdict format

```
Verdict: PASS | FIX | ESCALATE
Gate: arch | quality | security | goal
Item: <plan item id>
PR: <owner/repo>#<number>   (or <owner/repo> alone before its draft PR exists)
Head: <the 40-character sha you reviewed>
Confidence: low | medium | high
Breaking: no | yes: <what breaks for which clients>   (arch only)
Trust: none | widened: <the trust path a caller can now reach>   (security only)

## Findings
- [critical|high|medium|low] <file>:<line> blocks: yes. Failure: <the concrete scenario>
- [low] <file>:<line> blocks: no. <a note>   (the <file>:<line> is optional on a note)
(or none)
```

A blocking finding names its `<file>:<line>`; a note without a place in the code leaves it out. The
reviewer ends its report with `Verdict file: <path>`. A written verdict file is never edited: a
corrected or second verdict for the same head goes to the next free `<gate>-<sha7>-2.md`.
