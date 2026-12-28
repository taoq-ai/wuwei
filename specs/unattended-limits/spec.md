# Limits for an unattended planner

Owners can bound automatic starts per goal and expect a declined change to stay closed.

1. With two slots and five candidates, approve the two highest scores. Queue the rest without asking. On the next pass after a close, fill the vacancy.
2. Missing limits leave approval unchanged. Name invalid limits on the board and grant no new slots. Zero pauses automatic starts. Keep existing approvals through rescoring or a lower limit.
3. Park an item when someone else closes its only PR, even a draft. Record the PR and closer, exclude it from starts and allow explicit restore.
4. Keep self-closures and work with another open PR active. A merge still completes the item. Unknown closers leave a visible gap.
5. Reject a source link used by another ID in any state. Report the ID, state and reason, import other candidates and return failure.
