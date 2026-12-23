# Implementation plan

Use one read-only check in cli/wuwei/setup.py. Read TOML with Python 3.11's
tomllib. Check the user file for project trust and the five hook records.
Overlay sandbox fields from the trusted workspace. Keep existing doctor rows
and status handling. No new dependencies, permissions, persistent data or keys.

Codex 0.179.0 selects a separate profile file by command line. A file beside the
base config cannot establish that it was selected. Check only the default files.
Test both callers with isolated paths and a before/after tree snapshot.

Read at most 1 MiB plus one overflow byte from an opened regular file. Match
literal project keys and use the manifest's platform commands for approvals.
Put sandbox edits in the trusted project file and test the printed TOML.
