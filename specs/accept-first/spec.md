# Acceptance before code

WUWEI-ACCEPT-FIRST · Goal G-15 · Standard

The planner sets the promise and measurable acceptance lines before the builder starts.
The plan supplies the same lines to every reviewer.

- Given an approved item with a blank promise or no nonblank acceptance line, the plan
  flags each missing field. An Agent builder prompt with an `Item:` line naming it
  gets a one-line refusal naming the item and the repair command.
- Given the same item, `wuwei plan run <id> --job <file>` returns the same refusal
  without changing the item or recording a run.
- Given a promise and a nonblank acceptance line, both checks pass.
- A Bash command reading or grepping launch text passes this check.
- Given two acceptance lines, a gate brief or verdict missing either gets the missing
  text back to quote. The reviewer records the result for each under Probes.

The hook checks presence and verbatim text. The planner and reviewer judge whether the
criteria are measurable. The plan stores no author identity for individual fields.
