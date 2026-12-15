# Implementation Plan: count hybrid gates

**Spec**: `specs/hybrid-gates/spec.md` | **Item**: WUWEI-HYBRID-GATES | **Tier**: full

## Technical context and design

1. Reuse the native spawn, Claude launch and companion fixtures. Add a Codex
   rollout and Claude print transcript for the missing direction.
2. In cli/wuwei/hook.py use native_rows to check root metadata and ordering.
   Bind the planner's Bash call by ID or read the completed shell event by
   session UUID. Check command, timing, transcript identity and final text.
3. Share the role, item, verdict, masking and report path with companion
   jobs. Leave the native stop protocols and evidence decisions intact.
4. Mirror the plugin, document both launch records, run the suite and compare
   all guard routes against main, including full reasons.

## Constitution check

Test first. Keep the 4,400-line stdlib budget by moving the plan page and
starter goals to template files and removing redundant documentation.
No new door, command, dependency or config key. PostToolUse can report
incomplete evidence without blocking work.
