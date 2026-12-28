# Limits for an unattended planner

Owners can bound automatic starts per goal and expect one source to give one item.

1. With two slots and five candidates, approve the two highest scores. Queue the rest without asking. On the next pass after a close, fill the vacancy.
2. Missing limits leave approval unchanged. Name invalid limits on the board and grant no new slots. Zero pauses automatic starts. Keep existing approvals through rescoring or a lower limit.
3. Keep a parked item parked when it is added again or gets run evidence, and refuse a builder for it. Only an explicit restore opens it.
4. Reject a source link used by another ID in any state. Report the ID, state and reason, import other candidates and return failure.
