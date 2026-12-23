# 0003. WUWEI in OpenCode guards against mistakes, not against a hostile session

Date: 2026-12-23
Status: accepted

## Context

OpenCode runs WUWEI as a plugin inside its own process, and the session's shell runs as the same
account. Review rounds on PR 1403 kept finding ways for a session to switch the plugin off. These were
the options:

| Option | Measured on OpenCode 2.6.6 | Cost |
|---|---|---|
| Search every command for ways to reach the plugin | Each round found another way | Refused ordinary commands such as `git add opencode.json` |
| Plugin in the user's folder | A direct edit is refused. Git, a script or start-up code gets past | None |
| Root installs the plugin, its settings and the service | After settings and files were planted, WUWEI still refused the push. OpenCode's own database, a restart or a second OpenCode gets past | Root access, no project skills |
| The same, with OpenCode's database in memory | The database rows were refused too. A restart or a second OpenCode still gets past | Session history is lost at each restart |
| A separate account or machine for the session's shell | Not measured | A second account or machine to run |

## Decision

The owner answered a `trust:` question on 2026-12-23: accept WUWEI in OpenCode as protection against
mistakes, not against a hostile session. Init will use the user's folder and print the root install for
those who want it. The database stays on disk, so sessions survive a restart. The docs name what gets past.

## Consequences

- WUWEI refuses direct edits to settings and plugins by editing tools or shell commands
  that target them. It does not search for ways to switch the plugin off.
- Overturn when OpenCode can run its shell as another account, or when WUWEI has to hold against a
  session that works against it. The separate account or machine is then the option to measure.
