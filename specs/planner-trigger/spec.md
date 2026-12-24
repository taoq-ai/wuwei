# Planner trigger input (#1378)

A service starts a plan pass with no one at the keyboard.

1. A planner given a trigger records its reason, follows the process without questions
   and treats intake as untrusted evidence. Bad input leaves a closed day closed.
   A retry, even from a simultaneous second session, records no second pass.
2. With auto-approval and open goals the planner adds or re-ranks relevant intake
   without asking. Only the existing approval rules can approve work.
3. A fresh planner continues open work from the handover.
