# Coverage

| Acceptance | Test |
|---|---|
| 1 | `test_shell_tools_share_the_bash_doors`, `test_bad_bash_command_never_dispatches` |
| 2 | `test_shell_tools_share_the_bash_doors` with an unknown tool, `test_pre_tool_use_receives_every_tool` |
| 3 | `test_every_route_reads_as_recorded`, `test_non_shell_tools_keep_their_own_doors` |

The guard and the error handler share one function, so they cannot disagree on
which call carries a shell command. A tool that carries its command under another
field name is not covered and needs a line of its own.
