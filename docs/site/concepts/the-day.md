# The day

```mermaid
flowchart LR
    goals([goals: the direction]) --> pass
    pass --> view{{"plan view: you approve"}}
    pass["plan pass<br/>(any number per day)"]
    view --> work["builders, gates, shepherd"]
    work --> evidence{"evidence<br/>complete?"}
    evidence -- gaps --> work
    evidence -- yes --> merge["merge"]
    merge --> checkpoint["checkpoint<br/>report + retro"]
    checkpoint -- "standards, vaccines, proposals" --> pass
```

Claude Code and Codex can run the full team. In [OpenCode](opencode.md) you
work with the planner and answer on GitHub. Worker reservations stop at admission.

## Goals and the plan view

Your goals live in `.wuwei/goals.md`: outcome, measure, target, date and priority. They set the
direction the lead ranks against. Add an optional `Limit: 2` to a goal block to let
`auto-approve` fill two open approvals by score. A waiting item reserves no place for its dependency. Parked items free a place. The next
`plan add` or `plan view` fills vacancies. Lowering the limit keeps existing approvals.
Zero pauses automatic approvals. The board flags invalid values and holds new approvals
until you enter a whole number. Omit the line for no limit. Your own Approve answer
still approves the items shown, even above the limit.

Each plan pass ends with the plan as a picture: `wuwei plan view` writes `.wuwei/plan.html` (light
and dark, readable on a phone) with the ranking formula, the estimated build hours (one WSJF size
point is one hour), and a card per goal with its items by score. By default you approve or
request changes. See [automatic approvals](../reference.md#allow-options). New items wait on the board as `awaiting plan approval` until you approve; work you already
approved keeps running. The question carries a digest of the items it shows: when another item is
added, or a shown item changes, before you answer, your Approve approves nothing and the planner
shows you the plan again. An approved item whose repository, goal, tier, title, promise or
acceptance changes waits for your approval again.

**Why:** you own the direction and the trade-offs, and you should see them at a glance, not in a
two-kilobyte paragraph. One picture, one answer.

## Plan passes

A plan pass (`/wuwei-run`) adds, drops or re-ranks items in `.wuwei/plan.json`. Run it as often as
the day needs: in the morning, when the queue runs dry, when you add something, when priorities
shift. The plan is a running queue that carries across days, not a daily document.

A session with its own open work continues those items. Otherwise `wuwei close` and a successful
`wuwei idle` list unclaimed items in the lane. They write `.wuwei/handover.md` locally when
there is work to show. The note gives the next step for each item and who is waiting on
whom. Sync leaves the file local. A successful idle check marks the session as stopped
even when it has no items to list. It leaves the day and the report's checkpoint summary
unchanged. Like any ledger entry, it renews the session's 24 hours of activity for watch.
Another planner may therefore stop seeing a notice that an item needs a holder.

Dated owner answers cover the whole lane, so they can refer to work outside the list.
The note shows the last seven days of answers from your session and stopped sessions,
each since its own last pass in the lane. Closing after an idle check keeps those answers.
Other sessions' answers stay private while they work. If you change lanes before the
answer is confirmed, it stays with the lane where the question was asked. The note skips
unreadable timestamps and puts events in time order across time zones. Events at the
same instant keep their ledger order.

A new session sees the handover on its first `wuwei plan pass`. With no work of its own,
the pass includes unclaimed items and work from **all stopped planners in the lane**.
A session stops at close, idle or after more than four hours of silence. Work in any lane
reopens it.

The warning "last session did not close" concerns the most recently active of the other
stopped sessions that held work, ran a pass or received an owner answer in this lane.
A later clean close clears an older interruption. Once you run a pass in the lane,
the same interruption won't appear again. A direct pass without a claim still counts
for this history. On an empty plan it leaves the next session start unchanged.

The first line names the highest scoring item in progress that can move, then falls back to
an approved start. Running builders keep their work. If everything must wait, the note says so.
A pass with a session ID claims **one item**, the one it takes over. A later pass that sees
the claim leaves that item with the working planner. Other items remain available. Two passes
at the same moment can pick the same item before either claim lands. A pass without a session
ID can read the handover but never claims work.

Where seats run, the lead prepares the pass. It reads every source it can reach (issues, red checks,
review threads, follow-ups, regressions), returns only ready candidates (a promise, acceptance
scenarios, the repository and files), and red-teams the plan: it names the riskiest item and the
cheapest way to learn early whether it works, and ranks that learning first.

**Why:** days change. A plan you can only make once goes stale by lunch, and a team that cannot
re-plan either stalls or improvises.

## Ranking

The configured framework ranks the queue, never a hand order.

- **WSJF** (default): value to the goal, time criticality, risk reduction, each on 1, 2, 3, 5, 8,
  13, 20, divided by job size.
- **RICE**: reach times impact times confidence, divided by effort.

Every score carries one line of evidence. **Why:** a ranking you can read the reasons for is a
ranking you can correct.

## Flow

Work already in progress follows Kanban flow policy, not the last event:

1. **Class of service**, most urgent first: `expedite`, `fixed-date`, `standard`, `intangible`. Set it
   with `wuwei plan add --class`. An item is `standard` by default and `fixed-date` when its goal has a
   date. Only one expedite item is open at a time; a second is refused, and so is a restore of one.
2. **Closest to done**, right to left: ready to merge, owner review, gates, fix round, building.
3. **Age**, oldest first.

Each board row shows its class and the hours since its last event. A PR idle 4 hours with no live
seat on its item shows `stale` with its last event, first in its class. A WSJF item's time
criticality rises one Fibonacci step per day its first PR is open.

An item can wait on another: give `wuwei plan add` the option `--after <other>`. While the other is open, the
board shows `waiting on <other>`, the Stop reminder leaves it out, and the other's score adds the
waiting item's cost of delay. A wait that would close a cycle (an item waiting on itself, or on an
item that already waits on it) is refused.

**Why:** attention goes to whatever moved last, so an old draft starves. Finishing what is closest
to done, in class order, keeps work flowing.

## Checkpoints

In Claude Code the planner can run a checkpoint without asking you. An item lands when
WUWEI marks it done, including after a merge. Owed replies never count. Another completion
counts only after the item reopens.

Each of the last seven finished local days is due if it has a landing that its
`.wuwei/retro/<date>.md` file does not cover. The file's modification time covers work
landed up to that time. A manual retro covers work so far. Later landings can make the
same day due after midnight. A plain `wuwei close` writes only the report.

Plain `wuwei watch` lists all due days once per clone per local day, for the first
Claude Code planner to check. It skips a running steward and waits until tomorrow
if the configured `WUWEI_DAY_END` has passed. With no unread work it says nothing about a
checkpoint. The planner starts the steward in the background outside the seat ceiling
and continues the pass. If the launch fails, unread days can appear again tomorrow.

The steward reads snapshot reports, adds the retro to the last named day's file and
points earlier named days to it. Once the steward confirms the write, the planner
handles proposals as in a manual close and syncs. No housekeeping or owner summary runs.

The `wuwei-close` skill writes the report so far and, where seats run, launches the steward for the retro. It locks nothing: the next plan pass reopens the day. A second checkpoint starts with what
changed since the first. A configured `WUWEI_DAY_END` tells the planner when to stop starting seats.

**Why:** you stop when you stop. A checkpoint gives you the picture whenever you want it without
pretending the day has a fixed shape.

## Tiers

Each item has a tier that sets how much evidence it needs:

| Tier | For | Typical gates for code |
| --- | --- | --- |
| light | a trivial, local change | quality |
| smart | the default | [selected from the domain and diff](evidence.md#the-smart-tier) |
| standard | changes needing a fixed ceiling | arch, quality, security |
| full | contracts, schemas, boundaries, auth, secrets, agent tooling, infrastructure | arch, quality, security, goal |

When unsure, the lead goes up. A repository over its [error budget](learning.md#error-budget) raises
light and smart to standard and standard to full. A light item whose code touches a trust path also rises to standard.
