# Owner answers in Codex count

Only Codex's own record can confirm a session answer. When the session cannot ask a
verifiable question, the planner asks on GitHub.

1. An answer matching the session, call, turn and question reaches the same ruling as in Claude Code.
2. Missing, ambiguous or different evidence leaves that question undecided and tells the planner why.
3. Without the question tool the planner posts the plan on GitHub and starts already approved items.

## How this fails:

- A script prints a convincing copy of an answer.
- A child inherits an approval from the parent thread.
- An unanswered plan stalls items the owner already approved.

## Clarifications

A verified answer may repeat the selected option and its description after the question.
Each question counts separately. An async receipt carries no owner decision.
