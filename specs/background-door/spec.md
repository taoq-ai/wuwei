# Feature Specification: shared shell doors

**Feature branch**: `fix/shell-tool-doors`
**Item**: WUWEI-BACKGROUND-DOOR, tier full, goal G-22

## Promise

Every tool carrying a shell command meets the same Bash doors.

## Clarifications

- Which tools count? The shell tools each host is known to have, and any other tool whose input has
  a `command` field. Edit, agent, question and MCP tools keep their own doors.
- What about a known shell tool without a readable command? It gets the refusal Bash gives. `Monitor`
  can watch a WebSocket instead of running a command, so a call without a `command` field passes.
- Do the checks on a finished shell call change? No. They read the planner's own foreground result.

## Acceptance

1. Each shell tool gets the same refusal and reason as Bash and passes the allowed control.
2. The hook reads a new tool's string command by default.
3. Existing tools keep their recorded verdicts.
