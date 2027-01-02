# WUWEI 1.0: design

- Status: PROPOSED for the owner's approval (#1020)
- Date: 2026-10-15
- Supersedes: the 0.x design (`docs/specs/2026-09-24-wuwei-design.md` at tag v0.34.0)

无为 (wuwei) means effortless action. WUWEI 1.0 gives agent teams responsible autonomy: a Claude Code
plugin that audits the work by its evidence, teaches the way at the moment it matters, and holds
the few doors that do not reopen. It does not prescribe steps, wrap git or gh, or stop the work to
prevent bad behaviour: the work goes on, and nothing it does goes unrecorded. The concepts, each
with its reason, are explained in `docs/site/concepts/`.

## 1. Why 1.0

0.x prescribed every step and tracked the journey as state rebuilt from a session it did not
control. Each path the model took that the protocol did not model broke that state, and each fix
modelled one more path (186 fixes, 33k lines in 20 days). 1.0 reads outcomes: it does not care how
the work was done, only whether its evidence exists.

## 2. Principles

1. Outcomes, not steps: the process says what evidence must exist when an item is done.
2. The artifacts are the truth: git, the code host, spec and verdict files. The ledger holds only
   what they cannot: plan changes, attestations, rulings, exceptions, refusals, andon, checkpoints.
3. An auditor with narrow police powers: a closed list of doors; everything else passes and is
   recorded.
4. [Principle IV](../.specify/memory/constitution.md#iv-the-owner-decides-only-what-matters)
   sets the limits of autonomy by kind of work. A process step never reaches the owner.
5. No wrappers: the model uses git, gh and the repository's tools; WUWEI reads and records. The first
   exception is `wuwei ask`, available in Codex or with `allow = ["owner-on-github"]`. It posts an
   owner question as a GitHub comment (creating one pinned workspace issue when needed) and parks
   the item. The second is `wuwei watch --shepherd`
   in the planner session with `auto-merge` in `allow`. It requests a normal squash merge only
   for an open, ready board PR at the exact head with no gaps from `wuwei evidence`. That read
   includes owner-only paths and rename sources, strict attestations, all check pages, current
   requirements and the full deployment window. Exceptions and admin privileges cannot clear
   these holds. A refusal stays with the owner at that head. Only confirmation records a checked
   merge, including process notes for the retro.
6. The harness owns permissions; WUWEI adds deny and ask rules and checks what a static rule
   cannot: content, evidence and completion.
7. Be water: read each repository's own process and fill only the gaps.
8. Configuration holds facts, not behaviour: seven keys.

## 3. The team

Planner (the owner's session), lead, builder, four sentinels (arch, quality, security, goal),
shepherd, steward. `charters/` is the one source; `wuwei agents build` generates the agents with
their reviewed tool grants. Each seat's model and effort come from the table in the planner charter
(`docs/site/concepts/models.md`); at least one gate per head runs on a different model than the
builder. `wuwei agents build` writes each role's default model and effort into its agent file;
the hook notes a launch that departs from the table and records what ran, and never refuses one.
Seats cannot ask the owner. In the first brief to each seat, the planner quotes in full
the lines under that role's heading in `.wuwei/standards.md`. Naming the file is not enough.

## 4. The day

- Goals in `.wuwei/goals.md` set the direction. Each plan pass ends with the plan as a view
  (`wuwei plan view`, #990) and one `plan:` question, Approve or Change; new items wait for it.
  With `allow = ["auto-approve"]` in the owner's config (#1291), `wuwei plan view` and
  `wuwei plan add` approve each open item on an open goal (a `goals.md` heading not ruled met) instead, record a `plan.approved` row
  with `auto: true` and the view line (the report lists them), and print no `Ask:` line once
  nothing waits. Any other goal label still waits for the owner; every other class still asks.
- A plan pass offers each goal past its date with no ruling as `goal: G-n met? <evidence>`.
  Met, Yes, Approve, Accept or Proceed marks the goal as met (the report lists it, and it gets no
  new items). Surrounding whitespace disqualifies Met. For any other answer, the planner waits until
  the date moves. A ruling holds while the goal keeps the Outcome it answered, so a goal rewritten in
  place is asked again. `goals.md` changes only by the owner.
- A plan pass (`/wuwei-run`, `wuwei plan pass`) adds, drops or re-ranks items in a running queue.
  Any number per day. The lead returns only ready candidates (promise, acceptance scenarios,
  repository, files) and red-teams the plan (the riskiest item and the cheapest early test of it).
- Ranking: WSJF (default) or RICE, each score with evidence.
- Flow: work in progress follows Kanban flow policy, so an old draft never starves behind the last
  event. Each item has a class of service: `expedite`, `fixed-date`, `standard` or `intangible`
  (`wuwei plan add --class`; default `standard`, `fixed-date` when its goal has a date). At most one
  expedite item is open: a second is refused, whether added, re-added or restored. The board and the Stop reminder list work by class,
  then right to left (ready to merge, owner review, gates, fix round, building), then age, oldest
  first. The stage reads the row's own gaps, before any waiting or stale text. Each board row shows its class and the hours since its last event (a PR update, or a
  ledger row naming the item or its PR). A WSJF item's time criticality rises one Fibonacci step
  per day its first PR is open. An item may wait on others (`--after <id>`; a wait on itself, or on an item that already
  waits on it, is refused, so waits never form a cycle): while one is open the
  board shows `waiting on <id>`, the Stop leaves it out, and the item it waits on adds its cost of
  delay (value + time + risk, or reach x impact x confidence) to its own score; a closed waiter adds
  nothing. A score is derived, so a rescore never stamps an item `changed` for the sync merge. A PR idle 4 hours
  with no live seat on its item in any session shows `stale` with its last event, first in its class.
  Finish before starting: an open item is in progress while it has an open PR, a live builder seat
  (no stop, started within 4 hours, in any session) or a Codex job reading running. Free slots under
  the WIP limit (4, or the last `WIP limit: <n>` line in `.wuwei/standards.md`) go to the highest
  scores; every other approved item with no PR shows `queued` as waiting, so the Stop leaves it out.
  A live seat holds across lanes for six hours. Otherwise the latest planner to work on the item in
  its lane holds it. After 24 hours of silence a planner watch in that lane names each unheld ID once.
  A new event naming the item lets watch report it again if it is still open and unheld.
  Planners report only their own work. Replies stay shared in the lane. Status JSON stays global.
  The team row names work over the WIP limit, and a session running more seats than the seat
  ceiling (8, or the last `Seat ceiling: <n>` line).
- `wuwei digest [--since <time>]` prints new merges, run results, stale work and owner questions.
  Only work started by a PR, builder, job or run, including merged code awaiting its run, can go stale in the digest, and queued, dependent, unapproved, paused or parked work stays out of that group.
  After four hours without an event, an approved, gap-free open PR shows `stalled: approved, no gaps, not merged`.
  Drafts and waits for owner review or merge stay out of that count.
- Close and successful idle checks write a local `.wuwei/handover.md` for visible open work.
  Every successful idle records `day.idle` even when there is nothing to list. It stops
  the session for handover. The day stays open if it was open, and the report skips
  `day.idle` in its checkpoint summary. Like any ledger entry, it renews the session's
  24-hour activity window in `ws.active`. Another planner's watch can therefore stop
  flagging that session's items as unheld, even in a different lane.
  Sync leaves the note local. A plan pass rebuilds the note from the plan, board and ledger before
  recording itself. A planner start previews just the heading. With no visible work there is
  no handover. A new session sees its first handover on the pass. A direct pass only
  registers a planner if it claims an item. An empty pass leaves startup unchanged.
- A session with open claims in its lane sees those items. Otherwise a checkpoint includes
  unclaimed items, and a pass or preview also includes items from every stopped holder in the
  lane. A shell without a session ID follows the latter rules and never claims work.
  A holder stops at close or idle, or after more than four hours of silence. Later work of any kind,
  even in another lane, ends the stop. Stop reminders, day-end notices and the steward's
  retro do not count as work.
- For the missing-close warning, consider other stopped sessions that held an item, ran
  a pass or received an owner answer in this lane. Use the one with the latest activity.
  Warn only if it stopped without a checkpoint and the caller has yet to pass in this
  lane since that activity. Even a pass without a claim counts here.
- The note lists gaps and waits. Dated answers cover the whole lane, including decisions
  about finished or unlisted work. Include answers from the caller and stopped sessions
  in the last seven days, each since that session's last pass in the lane.
  A pending answer keeps the lane of its question through confirmation at Stop. Older
  pending records use the confirmation lane. The handover skips rows without a usable
  timestamp and orders the rest by the instant they represent across time zones.
  Equal instants keep ledger order. Each answer shows its recorded calendar date.
  The note escapes nonprintable characters, keeps full IDs and marks cuts
  after 120 title characters or 2,000 characters in a reason, question or answer.
  Prefer the highest scoring actionable work in progress, then approved starts. Skip running
  builders. A named pass taking over records one `claim` on `plan.pass`. Holder selection
  and planner registration read it. Board freshness and WIP stay unchanged. A waiting
  pass claims nothing. Each pass, except a repeat of the day's input file, reads the ledger
  again, chooses work and records the pass under the plan lock. Overlapping sessions see earlier claims even when both read
  the board before either claimed work. The pass releases the lock before printing.
  If output fails, a repeat pass with `--reason` shows the session's work again but
  skips answers already included in the recorded pass. Those stay in the ledger.
- `wuwei close` writes the report so far. A later pass reopens the day and the next close
  reports what changed. `/wuwei-close` also runs the steward for today's retro.
- Once per clone and local day, plain `wuwei watch` offers a Claude Code planner the
  [finished days due for a checkpoint](site/concepts/the-day.md#checkpoints). The steward
  reads snapshot reports in the background outside the seat ceiling. Only the retro files
  settle the days. A failed launch leaves them eligible tomorrow within the seven-day window.
- `wuwei idle` exits 0 when no seat runs, no item moves (a seat, a Codex job or CI on it; parked
  and owner-waiting items do not count) and no owner message (a transcript row the harness marks
  human, never a loop wake-up or a task notification) reached a planner session for 20 minutes. With
  nothing else moving and no planner transcript readable, it exits 2 (unknown), so a host falls back
  to its own quiet minutes. A
  watch pass that started nothing and finds it idle ends its loop and checkpoints (`wuwei close`,
  `wuwei sync`); the first idle past the day end with no retro written today runs `/wuwei-close`
  with the retro instead. At day end, watch and idle let the automatic steward keep reading
  finished days in the background. A manual steward still counts as busy. The day end is `WUWEI_DAY_END=HH:MM` (host setup, local time), else 17:00.
  Only with `WUWEI_DAY_END` set: in the last 30 minutes `wuwei watch` posts one `scope:` notice
  through `wuwei ask` (Close at HH:MM, Extend 1h, Extend 3h; no answer closes on time); the owner's
  Extend answer, or `wuwei watch --extend 1h|3h --source` for a keep going in the session, moves the
  end once a day (`day.extended` with its source); past the end `wuwei watch` says to start no new
  seats, and the planner's next Stop, after its own seats finish, says once to run `/wuwei-close`
  and nudges no new work after it. The day is the local calendar day, and each close's report
  folder and the retro file use that date. Only the owner's session runs
  `wuwei watch`: a seat is refused it, as it is `wuwei ask`. A close never stops a seat or answers an
  owner question.

### Planner trigger input

An outside service starts a session with `/wuwei-run <file>`. The planner runs
`wuwei plan pass --input FILE`. Free text still uses `--reason`. Combining the two
options fails. The file must resolve to a regular file inside the workspace, at most
65,536 bytes of UTF-8 JSON. For example,

```json
{
  "reason": "Search issue received",
  "source": "support feed",
  "intake": [{"link": "https://example.org/issues/1", "text": "Search loses the last filter"}]
}
```

Only `reason` is required. It and the optional `source` are printable single lines
of at most 200 characters each. Optional `intake` is an array of objects, each with
both a `link` (a printable reference of up to 500 characters) and `text`. All fields
except the array are nonblank strings. Unknown or duplicate keys and invalid files
give one error line and exit 2 before any claim or reopening.

The pass stores the reason as its note, the source if supplied, all links and the
SHA-256 of the original bytes. It never stores entry text in the pass row.
Recognized secrets and the workspace canary are masked before display or storage.
After the handover the planner sees at most ten labeled entries, with the first
400 characters of each masked text. JSON escapes protect controls, line breaks
and markup. A final line counts omitted entries and characters cut from shown entries.
Identical bytes in the workspace on the same local day give `already read` and exit 0,
even after another pass or close. Only the first reader claims work and reopens the day.
A file pass records its claim before printing. If the session dies between those steps,
`already read` confirms only the claim. Intake delivery is unconfirmed. To send it
again, the service changes a byte, for example by adding a trailing space.

Intake is external evidence. It cannot approve work, answer a question, raise a tier
or change settings. The planner scores relevant candidates against open goals and
adds or updates them with `plan add --from`. Existing auto-approval applies.
An unattended pass resolves process questions itself. Only with `owner-on-github`
does it send owner decisions through `wuwei ask`. Otherwise it leaves them waiting
on the owner in the plan. Other work continues in either case.

## 5. Decisions

| | Sure | Unsure |
|---|---|---|
| Undone cheaply | act | act, record the assumption |
| Hard to undo | act, with `Rollback:` | ask the owner |

Owner questions start with their class: `one-way:`, `scope:`, `goal:`, `trust:`, `infra:`,
`owner review: owner/repo#n at <sha7>`, `exception: owner/repo#n at <sha7>: <gap>`, `plan:`,
`breaking: owner/repo#n at <sha7>: <what changes>. Treat as breaking?` (a classification) and
`breaking: owner/repo#n at <sha7>: <what breaks>. Announced at <link>. Proceed?`. Any other
question is refused back to the model. An answer approves only as one offered label, case aside, with
an optional ` (Recommended)` and end mark: Yes, Approve, Accept or Proceed, and for a goal met question
also Met. Added text, such as a condition, is recorded as the answer and approves, waives and meets
nothing (#1350). A `one-way:` answer becomes an ADR in the repository. An
accepted exception drops that gap at that head and adds a follow-up item that closes it. The
accepted gap must equal the printed gap text (case, spacing, end marks and a printed `[waiting]`
aside), or equal the gates a gate gap names (`security` for `gates missing at head <sha7>:
security`); a part of either waives nothing. `wuwei evidence`, the merge door and the ready door read
exceptions alike, and the `verdict ... not counted` lines under an accepted gate gap go with it.
The question door sends back an `exception:` that names a template, size or age gap (process fit);
one that names a spec engine gap reaches the owner, since at full tier that gap is safety. When the
gap holds a finding row (a `: |` before the gap's first `. ` or `?`), the hook reads it to the row's
end (its last `|` before a `. `, `?` or the end), so the row keeps its sentences; any other gap ends
at its first `. ` or `?`, whatever `|` the question's own words hold. Each open finding row and each
checklist with an unchecked box is its own gap, so a yes waives only the gap the owner saw. A long
row prints to its last cell edge within 100 characters, unless that cut matches another spec gap of
the PR, in any file, cut or whole, the way an exception matches (case, spacing, end marks and a
printed `[waiting]` aside); then the row prints whole. Gaps whose whole texts still match that way
(rows that differ only in case, or files and feature folders whose names do) carry their place
after the feature folder, as in `specs/7-rate-limits/(2 of 2) checklists/a.md has 1 unchecked
item`, so each takes its own yes. A row whose feature folder name holds a `. ` or `?` cannot be
waived, since the hook ends its gap there.

## 6. The evidence contract

`wuwei review --shadow` gives an offline opinion on one supplied PR head so
owners can compare it with their own judgment. It shows every evidence gap
even on approval. It can neither vote nor merge and changes no gate.
[ADR 0004](adr/0004-shadow-review-exchange.md) explains the trial exchange.

| Evidence | Applies |
|---|---|
| One WUWEI footer per item, without a separate item line. The old line alone still links. | every PR |
| The repository's PR template sections | when it has a template |
| A test in the diff, or `No test: <reason>` (docs-only exempt) | every PR |
| At most 400 changed lines (generated files aside), or `Size: <reason>` | every PR |
| `Rollback: <how>` | full tier, or `owner_paths` touched |
| The spec engine's steps by their artifacts at the head (spec-kit: spec, plan, tasks all checked; full adds clarifications, a clean analysis, checked checklists; OpenSpec: proposal, a capability spec, tasks all checked) | standard, full and smart complex (where they hold the merge), when the repo has `.specify/` or `openspec/` |
| The gates the diff needs passed at the head before the PR turned ready (it opens as a draft, and the gates read it while CI runs), each at an ancestor of the head; a later delta re-read by the one gate it needs, unless it is docs or at most 20 lines off risky paths. The delta is what moved in the PR's own diff against its base, so a base merge that leaves the PR's own patches alone (line numbers aside) carries the passes, as do files a dated `Generated` standards line names off risky, owner and contract paths | the tier is the ceiling: docs none; code quality; standard adds security for risky or owner paths and arch for a wide change (over 200 lines that are not prose, or 10 code files; prose as CI not started reads it below, and specs count); a contract file or a spec contract (under a spec's `contracts/` folder) takes arch at any tier; full takes all four; smart, the default, starts from standard and adds by the item's Cynefin domain (complicated: arch on a trust path; complex: security and arch, on a contract or over 20 non-prose lines) and by measured signals (a function's McCabe complexity rising over 10: security; a patch naming what a guard waives or refuses: arch), with goal on that complex diff, on owner or risky paths and on a promise in doubt |
| CI green (every check the base branch requires ran), threads answered, a reviewer requested | every PR |
| Owner review, or an `owner review:` ruling, at that head (a `breaking:` or `exception:` ruling is not one) | `owner_paths` touched and the latest arch verdict for the PR says `Breaking: yes`, its latest security verdict says `Trust: widened`, either is missing, or the entry starts `always:`; and any change to the owner-review rule or a verdict shape (`cli/wuwei/verdict.py`, an `evidence.py` or `ws.py` patch naming the owner rule). Otherwise the passed gates carry it, and the day report lists the merge with its gates |
| Open under three days | every PR |

Safety and process: only safety gaps (a repeated plan item, a test, gates at the head, CI, threads, owner review,
approval of the exact head when `require-approval` is enabled, readable evidence, breaking changes,
the spec engine's steps at full) hold a merge or show on the board. Process fit (plan link, PR template, size,
`Rollback:`, the spec engine's steps below full, a reviewer, staleness) never blocks and is shown to nobody
while the work flows; the merge records it, the report lists it, the steward learns from it. Only a
safety gap can be an owner `exception:`.

Release PRs: a PR opened by the workspace owner, `github-actions[bot]` or `release-please[bot]`
on a `release-please--` branch
is read as generated, like docs: it needs no test and no gate. Every changed file must be `CHANGELOG.md`,
`.release-please-manifest.json` or an `extra-files` path from `release-please-config.json` on the base
branch, and every added or removed line in the manifest and extra-files patches must be a version line.
A missing patch, a rename or an unreadable config keeps every gap. CI, threads and owner review still apply.

Review statuses: a commit status whose `target_url` names a run of a workflow the repository runs on
`pull_request_review` is review evidence, not CI. Pending reads `waiting on review: <context>`, failure
reads `change request outstanding: <context>`; both are actionable safety gaps. The review-triggered
workflows come from the host (its last 100 `pull_request_review` runs, cached for a day), read only
when the head has an unsettled status. An unreadable review classifier leaves an explicit unreadable-evidence gap.
Pending review permits arming auto-merge, alongside permitted CI waits; direct merge still waits for review.
Failed review and unreadable classification hold both merge routes.

CI not started: a head with no checks whose diff, read by both names of a renamed file, is empty or
holds more than prose (`.md`, `.rst`, `.adoc`), `LICENSE`, `NOTICE`, `specs/` and `openspec/` (a
`.txt`, code under `docs/` and the files seats load, such as charters, agents, skills and
`AGENTS.md`, are not prose), in a repository that ran a `pull_request` or `pull_request_target` workflow (Actions reads cached a
day), reads `CI not started at <sha7>`; a path-filtered workflow holds a code PR it skips until an
exception. An unreadable Actions host shows the gap with `(Actions host unreadable: <error>)`.

Required checks: the checks the base branch requires, by branch protection (the branch read) and by
the rulesets for the branch, cached 15 minutes per repository and branch. A required check with no
check run and no status of that name on the head, once CI has settled, reads `required check not run
at <sha7>: <names>`, an actionable safety gap, with or without auto-merge (a push with the workflow
token starts no workflow, #1156). While CI runs it reads `required check not run yet`, waiting, and
arming auto-merge passes (GitHub creates a job's check run only once it is queued). A release PR's
gap points at the way through: a `RELEASE_PAT` secret for release-please (contents and
pull-requests write), meanwhile a close and reopen or an owner exception. A failed or malformed
read shows `required checks unreadable on <branch>: <error>`, waiting, and is not cached. A PR
GitHub reports `mergeable_state` blocked with no other safety gap reads `GitHub reports the merge
blocked for a reason WUWEI cannot name`, waiting; it holds a direct merge, and arming auto-merge
passes (with `allow = ["admin-merge"]` in the config the gap is not raised: the owner takes the bypass), since GitHub's auto-merge waits on that hold.

Breaking changes: a breaking change is a SemVer 2.0.0 major, an incompatible change to the
declared public API. The public API and
the classification are declared once, in
[the evidence contract](site/concepts/evidence.md#breaking-changes). A break (declared with `!` or
`BREAKING CHANGE:`, or found by the arch gate's required `Breaking:` line; a contract file or a
spec contract takes the arch gate at any tier) needs an `Announcement: <url>` line and then the owner's `breaking:`
confirmation at the head. Both are safety gaps. The line holds one http(s) URL alone, without
brackets, of a communication that already exists: a PR or issue comment, or a published release
note or migration guide. A changelog entry written at release does not count.

Error budget: when a repository's 28-day change failure rate (change failures over merges, at most 1,
with at least five merges) is over 15 percent, every tier there rises one step and takes its full gate
set, untrimmed by the diff. A change failure is a merged PR whose title starts with the word revert
(any case), or a run of failed production deployments up to the next successful deployment of the
same environment. A deployment is production when GitHub flags its environment as production, or
when the environment name holds prod or production as a word not led by pre or non. Outside the opt-in check, only the newest
100 production deployments in the window are read, one status read each. When the deployments cannot
be read, the reverts alone count. Time to restore runs from the first failed deployment of a run to
the green one.

Each gate brief quotes the item's acceptance lines and the verdict repeats the quotes under
`## Probes` (section 7). Verdicts count only when attested at the sentinel's hand-back or stop, or on the
planner's verified Codex companion, Claude Code gate or stamped seat join (shape linted, hash, gate, item, head, confidence,
agent recorded). A seat
attests a path once: a later version of a file it attested records `verdict.rewritten`, no
attestation, and is sent back to write a new file. A gate's
verdicts are read oldest first, and only at an ancestor of the PR head. A pass counts only for this
PR, for its repository alone, or when it names no PR (an imported 0.34 verdict). The merge door and
`wuwei evidence` read the PR; the create and ready doors read none, so there a pass for any PR of
the item in that repository counts. A finding holds from any PR of the item in this repository and displaces a pass.
A later pass at an older head never clears a finding. At the same head it clears a FIX only by
naming that file on a `Supersedes:` line; otherwise only a pass from a strict descendant does. An arch `Breaking: no` clears a yes
only from a strict descendant of that yes's head, and only for this PR or its repository alone;
`Supersedes:` does not apply to it. Gaps are
actionable, waiting or the owner's; an unreadable code host is a waiting gap, never a pass. A PR read
after it merged lists what it lacked as `post-merge:` gaps, and the report counts a finding attested
after the merge as an escape.

Operations items: an item done by a run, not a change (a backfill, a re-drive, an operator step),
records its run evidence (`wuwei plan run <id> --reason`); the board shows that evidence, not a
missing PR, and `wuwei plan done` closes it with the final evidence. On Linux and macOS a Codex planner registers
a fresh job with `wuwei background job.json --item <id>` before requesting approval for
`wuwei background job.json < brief.md` outside its sandbox. A refused launch leaves the
initial failure visible. The CLI waits up to two seconds for the exclusive job lock.
A timeout reports the lock on stderr and leaves the record unchanged. After acquiring
the lock, the launcher checks the prepared record before starting a builder.
If the supervisor catches an exception, it tries to record the failure and
kills its process group even if that write fails. On the normal path it leaves
descendants alone. It assumes only the builder writes to stdout. A descendant
can add to the answer during the drain or lose later output.
The supervisor drains stdout and stderr separately
and waits for the builder, then up to one second per reader. One encoder writes
each 50,000-byte record. Keep the last 8 KiB of stdout on success, even when
empty, or stderr on failure with stdout as fallback. Drop a partial first word.
For a marked job, a held lock means running. With the lock free, running means the
supervisor stopped without recording a result. The builder may still finish.
Unrecognized states are unreadable. The board masks the error before showing
its last 200 characters and takes a handoff path from the whole retained answer. A Claude planner registers a companion job with
`wuwei plan run <id> --job <job file>`. The board reads that one file, never another
plugin's folders, and shows the job running, queued, completed (with the `HANDOFF.md` path it
names), failed, cancelled or asked a question (its last answer ends in a question). A file it
cannot read shows `job state unreadable`, never done. When the repository cannot be read,
the board still shows the registered job, including a companion job.

Builder host: an item added with `--host session` (the default is `agent`) has its builder started
with `create_session` from the default branch (the item's branch once it exists), pushing to the
item's branch, with the builder's model and the builder charter as its brief; the planner records
it with `wuwei plan session <id> <session id>`, refused for a closed item or a different lane. That builder fires no
subagent hook, so the board counts it as a live seat from the record while the item is open and
names its session; with no PR and no event for four hours its row shows stale. The planner reads
`get_session` then, answers a blocked session with `send_message`, replaces a failed one, sends
fix rounds with `send_message`, and archives the session once the item closes. The planner runs gates in its own session
as native seats, Codex companion jobs or Claude Code print sessions. Section 8 describes the proof for each. Every builder commits and pushes
after each green step, so a restart loses at most one step.

## 7. The doors

Check the plan on an Agent builder launch with an `Item:` line or an encrypted Codex task name and before recording
`wuwei background <file> --item <id>` or `wuwei plan run <id> --job <file>`. If the item lacks a nonblank promise or a nonblank
acceptance line, refuse with the item and repair command on one line. Record no job.
Bash text never triggers this check. Refuse native Codex gates unless the fork setting starts
a fresh history (v2 requires `fork_turns: "none"`, v1 defaults to `fork_context: false`).
Refuse a readable Agent gate brief missing any plan acceptance
line quoted verbatim with `> `. For encrypted Codex launches check the quotes at the verdict only. An unreadable plan or a hook error while checking a launch
closes the door. A verdict needs the same quotes under `## Probes`. An unreadable plan,
missing verdict quotes or missing quotes in a verified external brief prevent attestation.

Unlike other `allow` options, `require-approval` asks for more. WUWEI checks merge
evidence even under verified GitHub rules, including for releases and when arming
auto-merge. A GitHub `User` account with verified write access must approve the
full head SHA in its latest review. WUWEI excludes the author and `WUWEI_BOT_LOGIN`.
Automation using another ordinary account counts. Set `WUWEI_BOT_LOGIN` to that
login or withhold write access. If a permission read fails, WUWEI skips that
account and looks for another verified approval.

GitHub handles a default-branch push, direct write or merge when WUWEI can verify that the
branch requires a pull request with no bypass. With `require-approval`, only pushes and
direct writes defer. The refusals below apply when that proof is missing. Force pushes,
protection writes, and the requirements before ready or reviewer requests remain WUWEI
doors. A CLI merge can defer only when a plain command names the PR by
GitHub URL or names the repository with `-R` or `--repo`. In the owner's session,
`wuwei init --rulesets` creates a ruleset where a configured repository has none, after the first
commit in an empty repository.

No commit, PR, issue or comment credits an AI tool, model or vendor, even by harness default, and only a person signs off.
The [authorship door](site/concepts/doors.md#authorship) checks unpublished messages at push,
the PR title and body in evidence and a closed list of plain commands as they run.

Refused: a merge with safety gaps by any route (`gh pr merge`, a REST PUT on `pulls/<n>/merge` or
`ccr/auto_merge` in any spelling of method, path, host or `{owner}/{repo}`, a GitHub MCP merge
tool; arming auto-merge passes while only pending review, permitted CI waits or GitHub's own merge hold remains); a PR
opened ready for review (`gh pr create`, `gh pr new`, a REST POST on `repos/<r>/pulls`, a GitHub MCP create tool) before the gates its diff
needs pass at the branch head, while a draft (`--draft`, `-F draft=true`, MCP `draft` true) opens so
CI runs; the flip to ready (`gh pr ready`, a REST POST on `pulls/<n>/ccr/ready_for_review`, MCP
`update_pull_request` with `draft` false) and a reviewer request on a draft (`gh pr edit
--add-reviewer`, a REST POST on `pulls/<n>/requested_reviewers`, MCP `reviewers` or
`request_copilot_review`) before the gates pass at the PR head, so review starts at a gated head
(#1050, #1074), unless the owner accepted the gate gap for that PR at that head (#1168); the same
flip and reviewer request on a draft until each item appears at most once in the body (the one an MCP update
submits; `gh pr edit` changes the body in its own call first) and CI is green at the PR head, naming each CI gap (`CI
failing`, `CI running`, `CI not started`, a required check not run) unless the owner accepted that
exact gap there; a review-triggered status is review evidence, never CI, and a ready PR's reviewer
request is not read: gates start at push, in parallel with CI, and a red check found after they
pass goes back to the builder, its fix a new head under the delta rule (#1221);
`--admin` (and `--admin=true` in any spelling pflag reads as true; `--auto` counts only where pflag
reads it as the flag), in every repository; a `gh api` write to an endpoint under `repositories/<id>` (spell it
`repos/<owner>/<repo>`); a `gh api graphql` query WUWEI cannot read (`--input -`, `-F query=@-`, a
missing file, or a file outside one plain one-line `gh` call); `gh api` writes to protection, rulesets, statuses,
collaborators, hooks, keys, secrets and environments; `gh api` writes to `merges`, `git/refs/` or
`contents/` on any branch; `gh repo delete` and a REST DELETE on the repository; a `gh api graphql`
mutation that merges, arms auto-merge, opens a PR, marks one ready, requests reviewers, moves a ref, commits to a branch or changes
branch protection or rulesets (among them `mergeBranch` and `enqueuePullRequest`); force pushes in
every form; pushes to or deletion of the default branch (a destination as git 2.43 reads it: `main`,
`heads/main` or `refs/heads/main` after the last colon, or the ref git itself resolves a source alone
to; the matching refspec `:`, `--all`, `--branches` and a glob whose destination can match it; a word
an option takes is no refspec, and every word after the first `--` or `--end-of-options` is one; a
push of a ref named `--`, which git reads per worktree, and a push whose refs git cannot read in 5 s
or whose HEAD history it cannot read, where the reason also says to fetch missing commits first),
including the GitHub MCP `push_files`, `create_or_update_file` and `delete_file` tools on the default branch or with no branch (a force
push, push or delete to a git directory in a scratch folder passes in one plain git call, as
SECURITY.md reads it); a git
command naming `push` after an option before the subcommand that git 2.43 does not take, or after a
`-c` or `--config-env` that sets `remote.*`, `branch.*`, `url.*` or `push.default`; a git command
after a `-c` or `--config-env` that sets an alias or an include, whatever the subcommand; a secret
or the canary in an MCP call or network command; writes to the ledger, the canary (`.wuwei/canary`, which
the leak check reads; `rm` included) or the cache in the spellings
sh expands (`//`, `/./`, `..`, globs, braces; on every OS also in any case, with a backslash read as a
separator as well as a name character, and as Windows reads a name: no drive-relative `X:`, no `:stream`
or trailing dots and spaces, an 8.3 short name such as `WUWEI~1`; a program named in any case or with
`.exe`; `find` with `-delete`, `-exec`, `-execdir`, `-ok`, `-okdir`, `-fprint`, `-fprint0`,
`-fprintf` or `-fls` on them, and `rg --pre`; a path in a `python -c` body; a writer or redirect after `cd .wuwei` or with a `-C`, `--chdir` or `-D` value naming it;
from a working directory below `.wuwei` in a folder holding no record (a day folder), only a writer word or redirect
holding `..`, `$` or a backtick, or a command after a `cd`, `pushd` or `popd` (#1257);
`git clean -x` or an exclude unless every pathspec is a plain word outside `.wuwei`, and git clean
after any git option but `-C` or with `GIT_` in the command), while
removing a cache file passes; writes under the harness's transcripts (`.claude/projects`, `.codex/sessions`, or their parent configuration folders) in the
same spellings and after the same `cd`, `pushd`, `-C`, `--chdir` and `-D` (reads pass); a hand-made `wuwei hook` call, or
a literal `-m wuwei hook` through any interpreter; from a seat (a hook payload that names an
`agent_type`), a write to `.wuwei/config.toml`, `.wuwei/plan.json` or `.wuwei/goals.md` by every route the ledger rule
reads, `wuwei config <key> [<value>]`, the `wuwei plan` actions that write the plan, `wuwei sync`,
and a push to `wuwei/state` or any `wuwei/state-<name>`, while the owner's own session keeps them all and seats keep the reads
(`wuwei plan show`, `wuwei plan view`, `wuwei config`, `cat`); from a seat, any command with a word
naming `.wuwei` itself, the config, the plan, the ledger or the canary (read from each folder a
`cd`, `pushd`, `-C`, `--chdir` or `-D` reached, past 64 such folders any non-reader, and in a
short option's glued value such as `-o.wuwei/plan.json`), or run in `.wuwei` or the ledger folder, unless its program is a reader (`cat`, `head`, `tail`, `grep`, `rg` without `--pre`,
`find` without its write actions, `du`, `jq`, `wc`, `diff`, `cmp`, `ls`, `stat`, `test`, `[`,
`shasum`, `sha256sum`, `cd`, `pushd`), the words a wrapper's cut drops included, so a seat's
`sed -n`, `git log`, `git ls-files`, a reader behind a wrapper (`sudo cat`) and a title or `-m`
message naming a record are refused too; a command whose `eval` or `sh -c`
bodies nest more than 64 deep; an owner question without a class. WUWEI also refuses
a Codex batch that repeats a question ID or that it cannot read in full, and an owner question sent through
`request_user_input_async`. Use `wuwei ask` for the latter.
An unreadable Bash command whose raw text names a door program (git and push; gh with
pr, api or repo; wuwei followed by hook; `.wuwei/ledger`, `.wuwei/canary` or `.wuwei` itself; and from a seat,
`.wuwei/config.toml`, `.wuwei/plan.json`, `.wuwei/goals.md`, or wuwei followed by config, plan or sync, also read with
its quotes and backslashes removed and its `$'..'` escapes decoded), with a hint to run the door command in its own
one-line call (#1068). The refusal names the door words it found (`found: gh pr`), says a door name anywhere in the text
counts, a heredoc body or quoted prose included, and says to write such text to a file with the Write tool (#1117).
An assignment the guard cannot place makes the whole command unreadable: an array or an element (`A[0]=x`), an append
(`A+=x`) with a command right after it, or a value it cannot read to its end. That text is searched with its quotes and
backslashes removed too, and there git with `alias.`, `include.` or `--config-env` also counts as a door name. A
readable multi-line command is read command by command, as sh runs it (#1257): a comment (a `#` that starts a word: not
after an escape, inside `${ }`, or after the `)` of a `(` glued to a word: `$( )`, `<( )`, `x=( )`, `@( )`) is dropped, and a here-document outside
quotes, `( )` and backticks is its program's stdin, never commands, unless its delimiter is unquoted and its body holds
`$( )` or a backtick, or its delimiter line never comes. Its body starts after the first newline outside `( )` and
backticks; after a `case` or `[[`, a `)` closes nothing for this reading. A here-document or here-string feeding a reader, `tee`,
`git` or `gh` is data; feeding python it is read as `python -c` code, unread when a string in it holds git push or gh pr,
api or repo, or it names wuwei hook; feeding any other program it is unread. Unread too: xargs running git, gh, wuwei,
eval, a shell or python; `source` and `.`; a carriage return; `BASH_ENV`; a program word that is a variable (`$x`,
`"$@"`, also after a wrapper, and the word after git or gh) or a `$( )` or backtick substitution (but
`$(cat .wuwei/executable)`, the seat's wuwei); an alias; and a file the command writes (a redirect, tee, dd or python)
and then names to any program but git or a reader. `trap`'s action is read as commands, as
eval's words are. `$( )`
inside double quotes and backticks are read as the commands sh runs. A note or
an ask from one command waits for a refusal from a later one. `$'...'` and `$"..."` quoting
makes a command unreadable, and so does a shell with no `-c` body (fed by a pipe, a here-string, `-s` or
`< file`, or given a script path), while its segments still meet the other doors; a run of punctuation such
as `<(` or `;>` is split into the operators sh reads, and every redirect (`<x`, `>&2`, `2>&1`, `{fd}>x`, `<<x`) is
read as one, so process substitution, glued separators and redirects reach their doors. The doors read a command
inside a loop, an if or a brace group, a shell's `-c` body after combined flags (`bash -lc`), the
words `eval` runs (joined, as sh joins them), and, after a wrapper (env, command, builtin, time,
timeout, nice, sudo, xargs), the first program a door reads, `eval` included.

For a release tag, ask the owner through AskUserQuestion with
`infra: Create tag <tag> in <owner/repo> at <sha>?`. Use the exact name and all
40 lowercase hex digits. Names such as `pkg@1.2.3`, `@scope/pkg@1.2.3` and
`v1.2.3+build.7` must match in full.
Only a verified interactive answer can approve a tag. An issue or PR comment
cannot grant this permission. After approval, run one plain command
in the same clone, replacing the placeholders with those same values.

```sh
gh api repos/<owner>/<repo>/git/refs -f ref=refs/tags/<tag> -f sha=<sha>
```

WUWEI reads the default branch and its tip from GitHub and checks that the
commit is the tip or an ancestor. If either read or the comparison fails, the
ruling stays unused. The guard spends the ruling under the ledger lock before
the command runs, even if GitHub later rejects it. This permission covers tag
creation through `git/refs`. It cannot move or delete a tag through that endpoint.

The guard directs `git push origin <tag>` to the REST command above. For
`git push --follow-tags origin <branch>`, the guard counts reachable annotated
tags missing at the destination. A branch-only push needs no tag approval.
One outgoing tag needs its own approval. Two or more are refused without
spending any approval. Other tag push forms, including unqualified deletions
and pushes driven by Git configuration, retain their behavior from main.
Some can still write tags without a ruling.

The owner can opt into one exception by adding `repo-settings` to `allow` by hand
in `.wuwei/config.toml`, spelled out on that line. Any other spelling TOML would accept is ignored,
so the edit guard has one form to recognise, and `wuwei config` refuses to add it. One plain REST write to `rulesets[/<id>]`, `branches/<branch>/protection` or
`environments[/<name>[/deployment-branch-policies[/<id>]]]` under a literal repository asks through the harness for that command.
Only the owner's Claude Code session in `default`, `acceptEdits` or `auto` mode without `owner-on-github`
can ask. Omit the body or pass one JSON object with `--input file.json`.
The prompt shows the method, endpoint and complete JSON body with ASCII escapes.
Unreadable or oversize bodies, duplicate keys, numbers that are not whole and detected leaks stay refused.
A restored config leaves out `repo-settings`. If this Python cannot read or parse the config, or it is over 16 KB, an underscore replaces the word wherever it stands. No answer is reused.

Infrastructure writes to terraform, tofu, pulumi, kubectl and helm also ask through the harness.

Builder briefs must contain a plain `Item: <id>` line. Ignore surrounding whitespace and
match the whole ID against the plan, including spaces and punctuation in the ID. Repeated
identical lines are fine. Refuse missing, malformed, conflicting or unknown items in one line.
For a gate with no item line, use the first inline `Item:` and match the rest of that line
against the full plan ID. Refuse a builder from another lane
and name the owning lane even when another session holds the item. Gates skip the lane
check. If the plan becomes unreadable after launch, record the started seat with the
ID from its brief so that another session cannot start a duplicate after recovery.
New items inherit `WUWEI_LANE` unless given a destination. An unset or empty variable
and older items without a lane use
`default`. Check the lane before starting an external builder. Both job and session registration
check it again while holding the plan lock. A run with only a reason records evidence in any lane.

A door that cannot read its evidence stays shut: an error while PreToolUse judges a door call (a builder or gate launch,
including an unreadable plan, a Codex question to the owner, an edit tool in `guards.DOORS` or a Codex apply_patch, any MCP tool, or a shell command that names a door program
or a network program in `guards.NETWORK`, or from a seat the config and plan door words, read with
its quotes and backslashes removed) refuses
it, names the error and records `hook.error`. Every other hook fails open and records `hook.error`.
The launcher is the one exception: when the PreToolUse hook fails before it can judge (an import, its
arguments, input it cannot parse, the version read), `bin/wuwei` exits 2 and refuses every PreToolUse call, not only door calls.
`bin/wuwei` (sh) and `bin/wuwei.cmd` (cmd.exe, Codex on Windows) run the first Python 3.11 or later among
`WUWEI_PYTHON`, python3.15 down to python3.11, python3, `py -3` and python (the `.cmd`: `WUWEI_PYTHON`,
`py -3`, python). With none, they exit 2 with one line naming each interpreter tried and its version.
An account with no password-database entry is not such a failure: the hook loads, its doors judge, and
answers and seat stops record as unconfirmed (section 8).
`wuwei doctor` reports each door's strength per repository: wall (code host or credentials), refused
(hook), detected (audit).

Andon: `wuwei andon owner/repo --reason` holds new builds in one repository until cleared; others
flow.

## 8. Hooks

OpenCode stamps one permitted, direct WUWEI command at the workspace root.
Only a seat start may run in the background. Its stamp binds the private brief.
Admission checks native launch rules and the remote target, then reserves the item
and role under the plan lock. Builders also need approval and a clear andon.
For a gate the head repository must match the assignment. Briefs stop at
1,000,000 bytes. Admission and doctor check the installed box and profile
against the host's qualification. The internal runner checks again before
prepare and launch, verifies staged inputs and waits for this job's READY
before recording the start and sending the brief. Preparation and execution
share 30 minutes and 16 MiB of output. A failed run records an unconfirmed
seat. Start prints the admitted job ID and leaves the worker in its own session.
A stamped `wuwei seat join JOB` reports running or checks the target and
sealed result. Only the join that exclusively creates the job's `claim`
file can release the checked bytes. Check the full clock immediately before
and after creation. GitHub failure before the claim allows retry. The file
consumes the job even if the process dies before recording `seat.claimed`. The join prints the job ID and path. Exit zero never means
PASS. Release is independent of the harness callback. The planner gets context on start and after compaction.
The verdict is the review report. A builder join appends the masked report
path after the bundle path. Both files come from the checked bytes in memory. OpenCode has no idle reminder yet.
The CLI consumes the stamp once for that session, call and argv within five seconds.
Without it, the CLI warns on stderr and withholds seat starts and joins, init, auto-approval, GitHub answer
intake and shepherd merges. Reads and ordinary planning continue. Only queued answer
writes recheck expiry. Use `wuwei ask` for every owner decision.

| Hook | Role |
|---|---|
| SessionStart | under Claude Code's 10,000-character cap: the CLI path, the way of working, `_common.md` Decisions and Done, where the planner charter, goals and standards are, answers received here or in sessions silent for 24 hours, from the last 7 days (the latest 12, those not recorded first, with their reason), the board with how many items it left out; at every source, compaction included. After a compaction (`source: compact`) the planner-charter line becomes a re-orientation: re-read the planner charter and the running skill's SKILL.md, re-arm `/wuwei-watch`, read `wuwei plan` and `wuwei status`, and keep `Item: <id>`, `wuwei plan run` and the ADR rule. Only a planner session (one that ran `wuwei plan pass` or launched a seat for an item) gets the board; every session gets andons. Other sessions get no open count. |
| PreToolUse | the doors, including the builder item and lane checks; an owner question answered in the last 7 days (same class and text, case and spacing aside) sent back with its answer and date, unless it is `plan:` and the plan has an unapproved item; the PR standard with a ready body once per session; a gate's verdict lint and attestation at its hand-back, the file masked for `guards.SECRETS` and the canary first, and the refused row masked too; outside auto mode a hand-back, which the harness refuses, is answered with the plain-text report rule so the seat ends instead of retrying; a note, never a refusal, on a launch that takes this session's live seats over the seat ceiling |
| PostToolUse | traces; a `plan.session` row with the session id when a Bash command runs `<path>/wuwei plan pass` or its output has the CLI's `plan pass recorded` reply first or after a handover (the CLI cannot see the session id); what a new PR lacks; prompts, rulings, exceptions, ADR notes, recorded only once the session transcript shows the answer (below). A Claude planner's Bash `status` or `result` read of a completed Codex companion gate checks the launch, job and rollout and attests the verdict or returns a masked reason. A Codex planner can attest a Claude gate on its Bash launch or a later transcript check |
| SubagentStop | seat stops with tokens and confidence; verdict lint and attestation of the file masked for `guards.SECRETS` and the canary, or a masked `verdict.missing` when a block can no longer reach the seat; all only when the session transcript shows the seat's launch, else `seat.unconfirmed`; outside auto mode a seat's report is kept for the planner, with `guards.SECRETS` and the canary masked, once per text, and given once on its next call or stop; one the seat's own task notification enqueued after it was kept gave (or its hand-back), and no cleared queue dropped, is a pointer on a call and never blocks a Stop |
| Stop | in a planner session only, a reminder only when actionable work is new since the last one, naming only what changed, in board order for this session (queued and dependent work stays out); once, to arm the watch when only waiting work is left and no watch pass ran in the last hour; once a day past `WUWEI_DAY_END` with no retro written, to start no new seats and close, and no other reminder past that end; never a loop |

An owner answer and a seat stop count only when the harness wrote them (#962). The harness keeps
each session's transcript under the projects folder (`.claude/projects` in the account's home,
read from the password database on POSIX and from the logon profile in the registry on Windows,
never from `HOME` or `USERPROFILE`). A Claude Code answer counts when that transcript holds the
AskUserQuestion tool_use with the payload's `tool_use_id` and, in the last `user` row holding a
tool_result for it (never the `api-request-blob` copy Claude Code writes after it), the same answer
to that question; each question in a batch counts on its own. Only the row's
`toolUseResult.answers` counts, never its text: model-written questions and labels and WUWEI's own deny
reasons fill that text, so a pair in it proves nothing. Claude Code
writes that row after PostToolUse returns, so PostToolUse records `answer.pending` and keeps the first
answer for its ids, and the planner's next hook call records it before any door reads the ledger. An
error in that step records `hook.error` and the doors still judge the call. A Stop rereads for up to
1.5 s for a row (not once the answer is 10 minutes old) and records an entry it can record whole; any other
entry waits for the next call, so it never blocks the Stop (#1231). `answer.unconfirmed` records what is not recorded, with the check that failed: a
transcript path outside the projects folder, no AskUserQuestion tool_use with the id, no
`toolUseResult` answers in the row, a question whose answer differs (both values
named, cut to 60 characters), or no tool_result row after 10 minutes. An `answer.pending` row (a session
that ended before another hook call) reads as unconfirmed until a `prompt` row settles its answers or a later
`answer.unconfirmed` row names them. A `prompt` row settles every answer with its id from its own host and
session, and from anyone the same answer to the same question: a session records each answer id once, and a
replay from any host or session records nothing more. A seat stop counts when the meta file beside the seat's transcript names its
type and Agent tool_use and the session transcript holds that tool_use, and a gate's report, at its
hand-back and its stop, counts only as that seat transcript holds it: the payload's text when it is the
transcript's last report (an earlier one is a replay), else the transcript's last report (a PreToolUse payload names no seat transcript,
so the hook reads the one beside the session's). Else `seat.unconfirmed`, with no attestation. Native Codex stops can count from account-derived
`.codex/sessions`. Match the first child metadata to the stop's parent, role and UUID.
Exclude inherited rows. For a direct call, pair the parent's spawn and result by
call ID using the v1 child ID or the v2 canonical task path.

Code mode gives a nested spawn its own `exec-` UUID. Require exactly one admitted
PreToolUse followed by one PostToolUse for that ID in this session. The two
`spawn.hook` rows bind the fork choice and a digest of role, task name, item and
brief. The second names the returned child. Check the child's opening input
against the digest. For paginated history also require the parent's completed
collaboration item (v1) or start activity (v2) for that ID and child. Legacy
history keeps the v2 start activity and drops the v1 spawn event. Only legacy v1
relies on hooks alone on the parent side. The script can choose the instructions
and print an invented result. Neither its text nor its output supplies a hook,
a child record or a start event. As with other hooks, a process with the owner's
access can forge local files or invoke the hook program itself.

A gate needs one matching start in that session. For readable briefs
use the item, role and full head there. For encrypted v2 launches, resolve the
task name suffix after `__` to one plan ID (lowercase, punctuation becomes
underscores). Use it for the same seat checks and advice as a readable item.
Compare the encrypted token and require the latest own report to repeat the
item and full head. Check acceptance quotes in the verdict for these gates.
The file's item, head and gate must agree before attestation. The real
SubagentStop supplies completion; any later available task_complete must agree. Child recorded
model/effort comes from its own turn_context and does not claim provider resolution. Reports reuse
the existing store and exact native notification proof.

A Claude planner's companion gate has no SubagentStop. The planner transcript must pair its
background task with the Bash result naming the job. The completed job must name that session
and a root Codex thread. The brief has one `Role: sentinel-<gate>` line and an item. The launch
text, job request and first task in the rollout must agree. For `"$(cat /absolute/path)"`, the
hook reads the current file with Bash's trailing newlines removed. The last final answer must
end with a verdict path for that gate and item. A verified read keeps the report and records
`source` as `companion`. Failed proof records `seat.unconfirmed` with the masked reason.
A running status poll waits silently.

A Codex planner can launch a Claude gate from the workspace root with
`claude -p --agent wuwei:sentinel-quality` (for quality) and an explicit
`--session-id`. The root rollout must show the exact command, either in the matching
`exec_command` call or, on a later transcript check, in one successful Bash execution.
The launch must precede the Claude brief. For a completed execution the final answer
must also fall within the run. One main Claude transcript under the account's projects
folder must identify that session and the workspace root on every user and assistant
turn. Any `agent-setting` row must name the launched plugin agent. The first user turn
supplies the brief, with one column-one sentinel role matching the agent and an item.
The final assistant text ends with the verdict path. Both directions use the same gate,
item, head, hash, rewrite and report checks. This direction records `source` as `claude`
and returns the same masked note on failed proof.

For `request_user_input`, Codex must record one `retained_context` row of type `verified_answer`
for the call in the same root session and turn under the account's `.codex/sessions`.
Each answer must match its question exactly, allowing the selected label and description
on the next line. The question ID and selected label must each be unique in their
respective batch and option list. A note stays with the pick and grants no approval.

Moved transcript roots and an account with no password-database entry remain unconfirmed. A process that writes the
transcript itself stays open (SECURITY.md).

## 9. Learning

At an automatic checkpoint or a manual `/wuwei-close`, the steward writes up to three proposals in the retro, including defect vaccines (a
regression test item and a gate standard per escaped defect), calibration and gate yield findings,
skills and memory lines for a repository (landed through a PR there), and rules to retire (a rule
that caught nothing in 30 days; a new rule is a note for its first five days). Charters shrink the
same way: a line nothing cited in 30 days, or one that names one repository's files, is proposed
for deletion or for a standards line, and a test holds each generated agent under a word ceiling.
When the owner always accepts a recommendation, the steward may propose a rule under [principle IV](../.specify/memory/constitution.md#iv-the-owner-decides-only-what-matters).

## 10. Records, report, DORA

`.wuwei/`: `config.toml`, `plan.json`, `goals.md`, `standards.md`, `verdicts/`, `ledger/<clone>.jsonl`
(hash-chained, versioned rows, one file per clone, `wuwei verify`), `traces.jsonl`, `days/<date>/report.md`,
`retro/<date>.md`, `canary`, `cache/`. The state travels on the `wuwei/state` branch, or the `wuwei/state-<name>` that `WUWEI_STATE_BRANCH` names (any other name is
refused with the reason), created from an empty tree on its first push (`wuwei
sync`; pulled at a cloud session's start, pushed at its stops, and the same on a host that sets `WUWEI_SYNC=1`,
where the vendored copy still waits for a cloud session; a hook syncs through a bare repository it makes for that step in `~/.wuwei-sync/`,
a folder of WUWEI's own where it also removes what a killed hook left a day ago, with origin's addresses from the checkout (one it cannot carry over exactly stops the sync with a message) and every other setting from the user's own Git configuration, `protocol.*` policy
included, though not settings under an `includeIf "gitdir:..."` that matches the checkout; an origin in a folder or behind an `ext::` address syncs there only when `GIT_ALLOW_PROTOCOL` allows it, and allowing `file` also
runs that folder's own receive hooks, so allow it where sessions cannot choose origin; each push address gets the state, and one that lacks the
branch's history needs `wuwei sync` by hand first); a verdict file is pushed masked for `guards.SECRETS` and the canary, whether or not a stop read it,
and any other file holding either stays here and the push names it, and a push never follows a link; on a pull, `goals.md` and `standards.md`
changed on the branch take the branch copy, named in the pull, even when also changed here, and a push leaves them for that pull;
a `config.toml` from the branch never replaces a local one (the pull names it), so a writer to the state branch cannot widen a host's doors,
and a push leaves a branch copy changed since the last sync, so neither side overwrites the other (a host's config comes from its setup); `wuwei init --cloud` copies the
plugin into a repository's `.claude/` for cloud sessions, where repository plugins do not load.

The report: plan passes and checkpoints with the diff since the last, the board, merges through the
check, under GitHub's rules or as exceptions, the doors, owner prompts, seats and verdicts, learning (escapes traced to
gates with confidence, change failure rate and raised tiers, unplanned PRs, gate yield, tokens by
role, each seat by model and effort, open exceptions, the weekly sample), telemetry, ledger integrity. DORA comes from the code
host alone. Day keys: the report and its folder (`wuwei report`, `wuwei close`), the retro, the ledger and
trace day filters, the closed day (`hook.closed`), the day end, `day.extended` and `day.ended` use the
local calendar day; DORA windows, an item's `added` date and goal dates use the UTC date. Replay cases (`wuwei evidence --record`) hold every future version to past answers.

## 11. Configuration and budgets

Seven keys: `repos`, `owner_paths`, `prioritisation`, `tracker`, `telemetry`, `models`, `allow`. Runtime at
most 7,000 lines combined across stdlib Python and exactly one JavaScript forwarder
under `hooks/`. A test enforces the cap. A change that breaks a budget deletes something
first.

Codex: the same plugin loads in Codex (it reads `.claude-plugin/`, `skills/` and
`hooks/hooks.json`, with the same hook events and outputs). The hook entry maps Codex's tool shapes
(`apply_patch`, `spawn_agent`, `request_user_input`) onto the ones the guards read; `wuwei init
--codex` writes the role agents to `.codex/agents/` and the doors to `.codex/rules/wuwei.rules`.

OpenCode: the forwarder is one file in the user's own OpenCode folder
(`~/.config/opencode/plugins/wuwei.js`), outside every working tree. The hook passes a call made where no
workspace is found and judges the rest. The forwarder remembers each session and folder it saw judged and
refuses their calls once the workspace is gone, until it is restored or OpenCode restarts. Under OpenCode the
write tools and the shell writers refuse `.config/opencode` and the `.config` above it, a project's
`.opencode`, and any `opencode.json` or `opencode.jsonc`.

That refusal catches a direct edit. Git, a script, or code that a project loads at start can still switch the
forwarder off, and WUWEI does not search commands for ways to do it. Where that matters, root installs the
forwarder, with a managed settings file and a service whose programs, start folder and settings only root can
change ([the four parts](../specs/harness-host/plan.md#installation)). There, the settings and files planted in the
project and the user's folder did not switch it off ([measurements](../specs/harness-host/research.md#b8)).
The root install does not contain a hostile session. The session's shell runs as the service's own account, so it
can still write OpenCode's own database, or replace, restart or bypass that service, for example by starting a
second OpenCode. Containing that needs a separate account or machine
([ADR 0003](adr/0003-opencode-guards-against-mistakes.md)). The root install also drops the project's OpenCode skills and `AGENTS.md`.

## 12. Deferred

- Walls: an agent identity on the code host, rulesets, CODEOWNERS, a required `wuwei/evidence`
  status posted by CI (#918).
- A shared standards repository for teams; auditing human PRs as first-class items.

## 13. From 0.x

`wuwei init` upgrades a 0.34 workspace in place: it reads the old config shape and rewrites it
(keeping `.wuwei/config.0x.toml`), names each retired key, carries the goals forward, imports the
open items with their PR links and the latest proposal, and imports the gate verdicts as
attestations so in-flight PRs need one delta gate, not a full set. Verdicts import only into a
workspace with no ledger yet, so a decision file written after the upgrade never counts. DORA reads the code host, so
no history is lost. The 0.x line stays on its tag (v0.34.0).
