# Plan for [planner trigger input](spec.md)

Keep the proposed file and command. The service chooses when to start a session.
Validate every entry before reading the board. Mask before clipping. Use the existing
pass row and compare the file bytes by digest for the local day so an intervening
pass cannot turn a delivery retry into a new claim.

Fetch the board before taking the plan lock because it can contact the code host.
Refresh the ledger under the lock and hold it through the claim and append.
Print outside the lock. Ordinary passes print the handover before recording. Reuse the handover, candidate scoring and approval
paths. No new dependency, approval, setting, store or hook.

The [file contract](../../docs/design.md#planner-trigger-input) is shared by every
planner. Test the CLI and skill first, then check the full suite and runtime budget.

## Assumptions

A service can write inside the workspace. Reject unknown keys so a misspelled intake
field cannot silently drop work. Use a byte digest so even a corrected entry with an
unchanged reason starts a pass. Revisit the daily window if delivery can span days.

## Constitution check

The runtime grows from 5,600 to 5,660 lines. The new pass replaces the old inline
handover call. The extra lines above the 45-line target cover validation, escaped
output and the locked ledger refresh. The tests exercise those boundaries and
the existing open-goal approval path. No new door or approval rule is needed.
