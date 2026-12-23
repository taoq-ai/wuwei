# Decision before build

The lead and planner see, when an item is added, that it settles a hard-to-undo choice, and the board says a spike or an ADR is owed before its build starts.

## Acceptance

- given a candidate that picks a vendor, protocol, trust boundary, data format or public interface with no recorded decision, when the lead ranks it, then a spike item comes first and the build item waits on its ADR
- given an owner answer of class one-way:, trust: or infra: that picks between options, when it is recorded, then WUWEI asks for an ADR that names the options compared and keeps what was measured apart from what was read
- given a change that pins such a choice, when the arch gate reads it and no ADR compares the options, then the gate blocks on it and names the choice
- given an item whose choice is cheap to undo or already covered by an ADR, when it is added or gated, then WUWEI asks for no spike and no ADR
