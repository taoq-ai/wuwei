# Codex setup diagnostics

Both setup and doctor should tell the owner which permissions a workspace still needs
and how to grant each one. The owner keeps control of every setting.

## User scenarios and acceptance

1. With an empty configuration, a Codex user sees four fixes for hook approval,
   project trust, Git metadata writes and network access. Each can appear alone.
2. With all four recorded, neither command prints these reminders. Without Codex,
   doctor skips the configuration check.
3. After either command, the Codex home has the same entries, contents and modification
   times. An unreadable or unfamiliar configuration gets a single actionable warning.

Apply the printed fixes in order to the user and trusted project files. Doctor
should then be quiet. Explain the Windows sandbox prerequisite when missing.
For named permissions, identify the selecting file and leave access undetermined.

## Assumptions

The workspace root is the project being checked. Report saved settings because a
session can override them. Revisit this if Codex exposes session policy to the CLI.
