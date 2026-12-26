# Gate report lines

## Promise in my words

Charter-compliant gate reports count. A malformed verdict line receives a clear correction.

## Acceptance

1. A quoted physical line remains entirely quoted across unusual line breaks.
2. A fence marker followed by words leaves the code fence open.
3. A refused fenced verdict asks for its line outside code fences.
4. Native planner guidance names the task suffix and required report fields.

## Requirements

- FR-001 Skip quoted physical lines before splitting unusual line breaks.
- FR-002 Close a fence only when its matching marker has blanks after it.
- FR-003 Include the outside-code-fences requirement in the verdict diagnostic.
- FR-004 Point native builder and gate launches to the existing Codex guide.
- FR-005 Preserve plain verdict lines, valid fence closures and rejection of indented verdict lines.

## Clarifications

The approved item supplies the acceptance criteria. No owner clarification was requested.
The existing guide defines the native task suffix and report fields.
The verdict path must be a plain unindented line outside code fences.

## Assumptions

This repairs the existing report contract. Changing that contract would require revisiting this scope.
The full-tier auditor requires spec artifacts even though the constitution describes a bug fix as tests and a fix.
These artifacts were recorded after implementation when that evidence requirement was checked.

## How this fails

- Quote handling could discard a legitimate field on the next physical line.
- Fence handling could accept a marker with trailing words as a closing fence.
- Planner guidance could drift from the native report fields.
