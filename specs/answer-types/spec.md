# Feature Specification: owner answers are read per question type

**Feature branch**: `fix/answer-types`
**Item**: WUWEI-1350-ANSWER-TYPES, tier smart (complex), goal G-15, issue #1350
**Input**: `hook._answers` set one `yes` for every question with
`answer.strip().lower().startswith(('yes', 'approve', 'accept', 'proceed'))`. The goal label plan
pass offers, `Met`, does not start with any of those, so a goal answered Met stayed open and its new
items kept qualifying for auto-approve. A conditional answer such as `Approve only after the
remaining tests pass` starts with `approve`, so it approved the plan, waived an exception gap or
confirmed an owner review at once.

## The promise in my words

The hook reads the whole answer, not its first word. An answer approves only when it is exactly one
offered affirmative label (`Yes`, `Approve`, `Accept`, `Proceed`), case aside, optionally followed by
` (Recommended)` and one end mark (`.` or `!`), the same shape the breaking classification already
accepts. A goal met question also counts `Met` in that shape as met; `Not met` is not. Any other
answer, including an affirmative label with a condition after it, is kept as the answer (the
`prompt` row, the ruling's `answer`, a `plan.change` row) and approves, waives and meets nothing.
Both channels feed `_answers`: the widget passes the answer as typed or selected, GitHub passes the
exact offered label (`_label`) or `Approve` for an approving review.

## Acceptance scenarios

1. Given the offered goal labels, when the owner selects Met (widget or GitHub reply), then the goal
   is in `view.goal_status(root)[1]` and `wuwei plan add` under it with auto-approve leaves the item
   unapproved.
2. Given a plan, exception or owner review question, when the owner answers `Approve only after the
   remaining tests pass`, then the `prompt` row holds that answer, no `plan.approved` row and no
   `X-` follow-up item is written, the ruling (if any) has `approved: false`, and approval stays
   pending.
3. Given `Approve (Recommended)` or `Yes.`, approval works as before.

## How this fails

- A channel sends a label with a suffix the regex does not allow (for example a trailing space
  inside the parentheses), so approvals stall. Both channels are tested with every offered label.
- An owner typing a natural yes (`Yes, proceed`) in free text, or a model offering its own label
  (`Accept the gap`), now waits instead of approving. That is the intended fail-closed side. The
  planner and shepherd charters name the four labels, a `plan:` answer gets the change note, and an
  exception, owner review or breaking Proceed answer that approves nothing gets a note saying so, so
  the session re-asks in new words (the guard refuses the same words as already answered).
- WUWEI-1349 changes the same `plan:` branch next; a merge conflict there could drop the exact
  match. Its tests run on top of these.

## Assumptions

- The breaking `Announced at ... Proceed?` confirmation and the `owner review:` ruling share the
  same `yes`, so they take the exact-label rule too. Why: one shared line, and a condition there is
  the same safety waiver. Overturned if the owner wants a prefix reading kept for breaking.
- `!` is allowed as an end mark beside `.`, mirroring the existing breaking classification regex.
- A goal question still counts `Yes` (and the other affirmatives) as met, since the widget channel
  asks it without fixed labels and tests already answer `Yes`.
