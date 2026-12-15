# Spec: an owner's plan answer approves only the items its question showed (WUWEI-1349-APPROVAL-DIGEST)

## In my words

The planner shows the plan and asks `plan: approve this plan? <line>`. Today an Approve marks every
open item approved, read when the answer lands. If another session adds an item between the view
and the answer, the owner approves work they never saw (2026-12-14: ZP-LICENCE-KEY was approved
this way). After this change the view's line carries a digest of the items an Approve would
approve: each open, not yet approved item's id, title, goal, repository, tier, promise and
acceptance. An answer through either channel (the question widget or a GitHub reply) approves only
when the digest in its question still matches the plan, checked under the plan lock. On a
mismatch, or a question with no digest, nothing is approved and the planner is told to show the
view and ask again. The same field list clears an approved item's approval when a re-add changes
one of them, so an approved item moved to another repository or goal waits for the owner again
(with auto-approve on, `plan add` re-approves it on an open goal, as before).

## Acceptance scenarios

1. Given a pending plan question, when an item is added or a shown item changes before the answer,
   then the answer approves nothing and the note asks for a fresh view (widget and GitHub).
2. Given the same digest at the answer, when the owner approves, then the shown items are approved.
3. Given an approved item, when its repository or goal changes with auto-approve off, then it
   waits for approval again.

## How this fails

- A planner paraphrases the question and drops the digest: approvals stall. The note names the fix
  (view and ask its Ask line), and the run skill says to ask with the printed line.
- Churn that is not an approval change (an owed reply added, a done item) moves the digest and
  forces re-asks: the digest covers only open, unapproved items, so replies (approved at birth)
  and closed items leave it alone.
- An approval in flight across this upgrade (asked with the old line) approves nothing once:
  the owner re-answers a fresh view.

## Requirements

- FR-1: `plan.SHOWN` names the fields an owner approves; `plan.digest(rows)` hashes them with the
  id for open, unapproved rows, 12 hex characters, order independent.
- FR-2: `view.render` ends its line with `the plan is shown above, digest <12 hex>.`
- FR-3: `plan.approve(..., shown=...)` returns None and writes nothing when `shown` is not the
  digest read under the plan lock; `shown=None` (auto-approve and direct callers) is unchanged.
- FR-4: `hook._answers` passes the question's digest (or an empty string) for a `plan:` answer and
  notes `nothing approved` on a mismatch. `wuwei watch` reaches it with the posted question text.
- FR-5: `plan.add` clears `approved` when a re-add changes any field in `plan.SHOWN`.

## Assumptions

- The item is missing from the workspace plan (the ledger shows `item.added` at 2026-12-14
  15:40:29 but no state snapshot holds it, a lost write from before the plan lock). The promise and
  acceptance here come from taoq-ai/wuwei#1349 and the lead's brief. Overturned if the item, once
  re-added, says otherwise.
- A question with no digest approves nothing (fail closed). Overturned if the owner wants old-form
  questions to keep approving everything.
- Title and tier changes also clear approval, since the view shows them and the issue asks to reuse
  one field list. Overturned if re-tiering approved work proves to cost re-asks the owner does not
  want; then drop `tier` and `title` from the clearing check only.

## Out of scope

Approval of single items by id in the answer (the exact-label rule refuses added text, #1350).
