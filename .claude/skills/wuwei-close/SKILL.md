---
name: wuwei-close
description: Checkpoint the WUWEI day with the report and the steward's retro. Use when the owner ends the day, pauses, or wants to see where things stand. Closing never locks anything; a later plan pass reopens the day. Not for starting or re-planning the day (/wuwei-run) or a routine pass over open work (/wuwei-watch).
---

# /wuwei-close

1. Run `wuwei close`. It writes `.wuwei/days/<date>/report.md` for the day so far; a second close
   the same day starts with what changed since the first.
2. Launch the steward (agent type `steward`) with the report path. It writes
   `.wuwei/retro/<date>.md` with at most three proposals: defect vaccines, calibration and yield
   findings, skills and memory lines for a repository, rules and charter lines to retire.
3. Apply each proposal that changes how the process runs to `.wuwei/standards.md` (one dated line
   each). A proposal for a repository's `CLAUDE.md`, `AGENTS.md`, skills or a charter becomes a
   light plan item, built and reviewed like any change. A goal change waits for the owner's next
   plan pass.
4. Housekeeping: advise, and act only on what this session started.
   - Check every worktree this session made for a PR, planned or not.
     For confirmed merges follow the shepherd charter, Merge step 4.
     For parked or dropped items read `git worktree list` against the plan.
     Remove a clean one with `git worktree remove`; name a dirty one and leave it.
   - Background shells and tasks this session started that still run: stop them with the
     harness's own task tools.
   - Scratch folders of seats that finished: remove them.
   - Sizes: report the size of `.wuwei/cache` and of test temp folders.
   - A process this session did not start: name it to the owner once and never kill it.
   - A close never stops a seat or answers an owner question: running seats finish, and open
     questions wait for the owner.
5. Send the owner a short summary where the owner reads it (the session, or a DM through the
   connected tools). Order: what needs the owner first, then done, open gaps, escapes, exceptions,
   andon, decisions taken under Assumptions, housekeeping, the weekly sample PR and the retro's
   proposals.
6. Run `wuwei sync` so the state survives this machine or session (it pushes `.wuwei/` to the
   `wuwei/state` branch; outside a git repository it says the state stays local).
7. Open items carry to the next pass as they are. Do not ask whether to continue tomorrow.
