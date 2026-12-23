# Plan

Read the branch TOML before applying any workspace defaults. Remove all copies of repo-settings from the top-level allow list. Check the entire edited value before writing. If a plain deletion fails that check, try writing each key as TOML and report the loss of comments. Keep the fetched digest for the existing push comparison.

Assumptions: Unreadable TOML stays byte for byte for the existing diagnostic. If neither edit preserves the other values, leave the branch config alone and mark the workspace locally so the doors can still judge calls. Retry at the next restore. Revisit if restore gains its own repair policy.
