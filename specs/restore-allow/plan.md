# Plan

Read the branch TOML before applying any workspace defaults. Remove all copies of repo-settings from the top-level allow list. Edit only that list in place, so comments and every other setting keep their text, and check the entire edited value before writing. WUWEI counts the entry only when an allow line spells it out. When the file is too large to check or no edit passes, spell the word repo_settings on those lines, and it counts for no reader. Keep the fetched digest for the existing push comparison.

Assumptions: Unreadable TOML stays byte for byte for the existing diagnostic. A config that is too deep for this reader may still open for another one, so it is never kept as it is when an allow line holds the entry. Revisit if restore gains its own repair policy.
