# A checkpoint for finished days

A Claude Code planner sends unread landed work to one background steward without
asking the owner. The steward writes the retro and returns proposals for the usual review.

1. With no manual close, the first plain watch of a planner offers all finished local days
   in the last week with an unread item. The last named day holds the retro.
2. While it runs, builders, gates and watch continue with their full capacity.
3. No landing means no offer. Replies and duplicate completions add no work.
4. A manual close keeps its current behavior. Its retro covers earlier landings that day.
   Work landed later gets another reading after midnight.

How this fails: two planners launch before either can see a running steward. A live board
read takes the plan lock. A file refreshed by sync hides a later landing.

Assumptions: a local day matches the report key. Revisit if work needs faster feedback.
One offer per clone per day bounds failed launches. Revisit if a missed day costs too much.
Use file modification time so manual and automatic retros share one record. Revisit if
sync hides work. Offer only where the planner can finish background work.
