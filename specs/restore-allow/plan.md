# Plan

Read the branch TOML before applying any workspace defaults. Remove all copies of repo-settings from the top-level allow list. Check the entire edited value before writing. If a plain deletion fails that check, try writing each key as TOML and report the loss of comments. Keep the fetched digest for the existing push comparison.

Assumptions: Unreadable TOML stays byte for byte for the existing diagnostic. The writer covers every TOML value, dates and infinities included, so the rewrite is expected to match. If it ever does not, the restore stops and leaves the branch config alone. Revisit if restore gains its own repair policy.
