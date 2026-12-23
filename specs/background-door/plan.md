# Implementation plan: shared shell doors

**Spec**: [background-door](spec.md)

## Technical context

Use one rule for shell commands in guard dispatch and hook error handling.
Keep dedicated edit, agent, question and MCP routes. Known shell tools use Bash
validation even when the command is missing.

## Verification

Check plugin and cloud registration. Compare the recorded routes with main
for both hosts in owner and seat sessions.
