# Reference

## Commands

| Command | What it does |
| --- | --- |
| `wuwei init [dir] [--cloud]` | Create `.wuwei/` and merge WUWEI's allow, deny and ask rules into `.claude/settings.json`; `--cloud` also copies the plugin into `.claude/` for cloud sessions; `--codex` writes the role agents and door rules into `.codex/` |
| `wuwei sent owner/repo#n <link>` | Record a review request posted outside the session |
| `wuwei sync` | Pull, then push `.wuwei/` on the `wuwei/state` branch |
| `wuwei doctor` | Install, workspace, ledger, harness rules, and each door's strength per repository |
| `wuwei plan [show] [<id>]` | The ranked plan; `--json` for machines; with an id, that item as JSON (promise and acceptance included) |
| `wuwei plan add <id> "<title>" --goal G-n --repo owner/name --tier smart\|light\|standard\|full` | Add an item (tier `smart` by default, with `--domain "clear\|complicated\|complex: <one line of evidence>"` and `--in-doubt` when the promise itself may be wrong) with `--value --time --risk --size` (WSJF) or `--reach --impact --confidence --effort` (RICE) and `--why`, `--promise`, one `--accept` per scenario, `--class expedite\|fixed-date\|standard\|intangible` (the class of service; at most one open expedite item), one `--after <id>` per item it waits on (never one that waits on it), `--host agent\|session` (where its builder runs: an Agent-tool seat, the default, or its own session; gates always run as Agent-tool seats in the planner's session; any other value is refused), and `--pr owner/repo#n` to link a PR whose body has no WUWEI footer (a taken-over PR; the board otherwise says `PR owner/repo#n not linked`); an id already in the plan is updated in place, and a changed promise or acceptance clears its approval |
| `wuwei plan add --from <file>` | Add the lead's candidates (`.wuwei/candidates.json`): a list, or `{"candidates": [...]}`, each with an `id` and a `title`; any other shape is refused and nothing is added |
| `wuwei plan restore <id>` | Reopen a parked or dropped item |
| `wuwei plan park\|drop\|done <id> --reason "..."` | Change an item's status |
| `wuwei plan run <id> --reason "<what ran, what it showed>"` | Record run evidence for an operations item; refused without `--reason` or `--job` |
| `wuwei plan run <id> --job <job file>` | Register a Codex companion job file; the board shows its state (running, completed with the HANDOFF path, failed, asked a question, or `job state unreadable`) |
| `wuwei plan session <id> <session id>` | Record the builder session of an open `--host session` item; while the item is open the board counts it as a live builder seat and names the session, and with no PR and no event for four hours shows the row stale; refused for an item with host `agent` or a done, parked or dropped item |
| `wuwei plan pass --reason "..."` | Show the handover, claim one item on takeover with a session ID and reopen the day |
| `wuwei plan pass --input FILE` | Start an unattended pass from `/wuwei-run <file>` with a [planner trigger](https://github.com/taoq-ai/wuwei/blob/main/docs/design.md#planner-trigger-input) |
| `wuwei plan view [--html]` | The plan as a view: writes `.wuwei/plan.html`, prints a summary and the question line (`--html` prints the page). Beside the build hours it shows an AI estimate: open size points times this workspace's seat wall-clock per size point (builders and gates of items merged in the last 28 days), unmeasured below 5 items |
| `wuwei status [--json]` | Text shows your items in this lane. `--json` and shells without a session ID keep the whole board. Use `--all` to include process gaps. Past the WIP limit, an approved item with no PR shows `queued` |
| `wuwei review --shadow` | Compare an offline opinion with your own decision on one PR head (trial) |
| `wuwei evidence owner/repo#n [--json] [--record DIR]` | One PR's gaps; exit 1 when there are gaps |
| `wuwei report [--day YYYY-MM-DD]` | The day report |
| `wuwei report --dora [--window 28]` | The DORA keys per repository |
| `wuwei close` | Write the day report and a handover for open work |
| `wuwei andon owner/repo --reason "..."` / `--clear` | Pull or clear the cord on one repository |
| `wuwei ask [<id>] "<class: question>" --option <label> ... --recommend <label> [--repo <owner/name>] [--key <key>]` | In Codex or with `owner-on-github` in `allow`, post an owner question as one GitHub comment that mentions `WUWEI_OWNER` (the owner's login, required), on the item's open PR, else the issue the item names by a numeric id or an `issue` field, else one pinned workspace issue (the only place for `plan:` and goal met, which take no id); `one-way:`, `trust:` and `owner review:` go only on the item's PR and ask for an approving review at its head. It posts with the identity gh holds: point `GH_CONFIG_DIR` at a bot's gh config (for example a GitHub App's) so the question is the bot's comment, not yours, and your reply is not one by the login gh writes as. It records an `ask.posted` row with the question, and parks the item with `owner: <class> <url>`, which the board shows as waiting on the owner. Refused without `WUWEI_OWNER`, a class, labels or a recommendation among them, and from a seat. With no item, `--repo` names the configured repository to ask on instead of the first in `repos`; one not in `repos` is refused. `--key` posts at most once per key: a repeat, even one running at the same time, prints the first question's URL and posts nothing |
| `wuwei answers [--key <key>] [--json]` | Each question asked with no item: its key, URL, options, recommendation and your recorded answer (label, time, author, URL) or none. Other tools read questions and answers here and post through `wuwei ask`, never in the ledger |
| `wuwei owe <thread link> "<what>" --who <name> [--within 4h \| --due <ISO>]` | Record a reply someone is waiting for |
| `wuwei watch [--record "<summary>"]` | The last watch pass and replies owed; record a pass. In Codex or with `owner-on-github`, it first reads the replies to each open `wuwei ask` question and records one as the owner's answer, like a widget answer with its URL, author and head, and restores the item, only when it is by `WUWEI_OWNER` (never the login gh writes as), created after the question, never edited, and exactly `<label> <question id>` once quoted lines (starting with `>`) and blank lines are dropped, so a quote reply counts; `one-way:`, `trust:` and `owner review:` take only the owner's approving review at the asked head. A head-bound question whose PR moved is asked again. Other replies show on the board as ignored answers with their reason; no reply text is kept. `WUWEI_ANSWERER_PLAN`, `_GOAL` (goal met) and `_SCOPE` (an item on an open goal) may name one more login for that class. gh's own login is read once per pass, from `WUWEI_BOT_LOGIN` where an App token is refused `GET /user`; with neither, no answer is read |
| `wuwei watch --wait [--max 1h]` | Wait for a job, seat, owner answer, reply deadline, planned PR change, day-end notice or day end. Poll every 30 seconds. A slow read continues across polls for up to 75 seconds. A timed-out listing retries on the next poll if time remains. Results are checked within one poll of completion. A quiet timeout prints nothing. Durations use s, m, h or d. |
| `wuwei watch --due` | Check once and list pending reasons. A planner sees every unheld ID in its lane once, in score order. Both checks collect verified replies to posted questions. A queued answer is recorded as stale if the parked item changed or the question was already answered. |
| `wuwei watch --ack "<summary>"` | Record the scheduled pass silently and acknowledge the last observation. Run plain watch during an active pass to handle day-end notices and extensions. |
| `wuwei status --all` | Every lane and session, including process fit. Plain status and watch show your own work. |
| `wuwei digest [--since <time>]` | New merges, run results and waits. Silent when unchanged. An ISO time previews without advancing the mark. See [delivery and retries](https://github.com/taoq-ai/wuwei/blob/main/docs/adr/0005-digest-delivery.md). |
| `wuwei idle` | Write the handover for open work and exit 0 when no seat runs, no item moves (a seat, a job or CI on it) and the owner wrote nothing in a planner session for 20 minutes, with `checkpoint` or `full close due` (past the day end, no retro today); exit 2 (unknown) when only that is unmeasured, with no planner transcript readable; else exit 1 and why |
| `wuwei watch --extend 1h\|3h --source "<where>"` | The owner said keep going: move the day end (`WUWEI_DAY_END`, else 17:00) once today. With `WUWEI_DAY_END`, `wuwei watch` also posts one notice in the last 30 minutes, reads an owner Extend answer to it, and past the end says to start no new seats. A seat is refused `wuwei watch` |
| `wuwei config [key value]` | Show, or set one of the seven keys; setting runs in your own session only, a seat is refused |
| `wuwei verify` | Check the ledger's hash chain |
| `wuwei agents [check\|build]` | Check or build the role agents from the charters |
| `wuwei --version` | The plugin version |
| `wuwei hook <event>` | Called by the harness only |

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
With `auto-approve` in `allow`, `wuwei plan view` also approves each waiting item on an open goal of `.wuwei/goals.md`, from any session.

| Key | Default | Meaning |
| --- | --- | --- |
| `repos` | the origin of the init directory | the repositories in the workspace |
| `owner_paths` | `[]` | glob patterns you review yourself when arch says `Breaking: yes` or security `Trust: widened`; an entry that starts `always:` (`"always:infra/**"`) asks every time |
| `prioritisation` | `wsjf` | `wsjf` or `rice` |
| `tracker` | `github` | where issues live |
| `telemetry` | `true` | local tool-call traces |
| `models` | `{}` | your rows over the [model table](concepts/models.md): `"<role>[ <tier>]" = "<model> <effort>"`; set with `wuwei config models "builder light=opus medium"` |
| `allow` | `[]` | what you allow WUWEI to let through: `admin-merge` suppresses the gap for a merge GitHub blocks for an unidentified reason. WUWEI always refuses `--admin`. Eligible default-branch operations defer under [verified GitHub rules](concepts/doors.md). `auto-approve` lets `wuwei plan view` and `wuwei plan add` approve each open item on an open goal (a heading of `.wuwei/goals.md` you have not ruled met) without a `plan:` question; each approval is a `plan.approved` ledger row with `auto: true` and the view line, which `wuwei report` lists, and an item on any other goal label still waits for you. It applies to every repository in the workspace; `wuwei config allow <names>` replaces the whole list, so name both to keep both: `wuwei config allow "admin-merge, auto-approve"` writes `allow = ["admin-merge", "auto-approve"]`. `repo-settings` lets your Claude Code session in `default`, `acceptEdits` or `auto` [ask before each settings write](concepts/doors.md#repository-settings). Add it by hand to `.wuwei/config.toml`. A restored config leaves out `repo-settings`. `owner-on-github` sends every owner question to GitHub: the question tool refuses each one and names `wuwei ask`, and an infrastructure command is refused (park its item as an owner-run step) instead of asking you in the session |

### Unattended merges

Add `auto-merge` to the existing `allow` list to opt in across the workspace.
Only the planner session runs `wuwei watch --shepherd` during a pass. It checks each open
board PR again and requests a squash merge at the checked head when
`wuwei evidence` has no safety gaps. Drafts, unresolved findings and incomplete
security gates wait. The forge still decides whether the merge is allowed.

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
| `.wuwei/days/<date>/report.md` | each checkpoint's report |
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
