# Codex setup diagnostics

Help users see which permissions a day of work needs. Leave their settings alone.

## Acceptance

1. Inside Codex, doctor and init --codex give separate fixes for absent hook activity,
   unconfirmed project trust, refused Git writes and a disabled network.
2. With all four available there are no reminders. Outside Codex only init --codex
   mentions them and directs users to run doctor inside Codex.
3. Neither command changes Codex settings. A Git write check leaves no file behind.

## Assumptions

A recent workspace hook is evidence of activity. Only Codex can verify every approval.
Use saved project trust until commands can observe it directly.
