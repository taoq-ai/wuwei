# Item lanes

Sessions sharing a plan can queue work for one another. A new item belongs to the
session's lane unless the planner names a destination. Updating the same id keeps
the lane unless the planner supplies a new one. The plan and board show all lanes.

## Plan and checks

Read `WUWEI_LANE` in the hook and CLI. Use `default` for an unset or empty
variable and for old items with no lane. Reading the plan needs no migration.
Check lane ownership at a builder's Item line and under the plan lock when
registering a job or session. Builders need a plain `Item: <id>` line matching
the full planned ID. Refuse missing, malformed, unknown or conflicting items.
Gates also accept the full ID after an inline `Item:` if there is no item line.
Gates and runs that only record evidence can use any lane.

- Add an item from a to b. Check the board and register a job in b.
- Refuse a builder and a job from another lane. Name the owning lane and leave
  the item unchanged.
- Read a legacy plan and register a job from an unnamed session. Keep open and
  completed items and their statuses.
