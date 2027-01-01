# Sweep seat jobs from the workspace

A timer runs `box sweep` at the workspace root and needs no knowledge of where seat jobs are kept.

- An old lost seat job goes, box first. The saved results beside it stay.
- Young jobs, held jobs, linked folders and other names stay.
- A folder that cannot be cleaned does not stop the others. The command still ends with an error.
- Outside a workspace, and for jobs in the current folder, nothing changes.
