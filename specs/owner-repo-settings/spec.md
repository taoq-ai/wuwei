# Owner review of repository settings

WUWEI-OWNER-REPO-SETTINGS · G-22 · full · minor

> given allow holds repo-settings, when the owner's own session sends a gh api write to a ruleset, branch protection or environment, then the harness asks the owner with the repository, method, endpoint and the full body shown, and the write runs only on their yes
> given the key is absent, or the call comes from a seat, or owner-on-github is set, when the same write is sent, then it is refused, and the reason names the key or the owner-run step
> given the key is on, when a call writes statuses, secrets, keys, hooks or collaborators, merges with --admin, force-pushes, or carries a body WUWEI cannot read or a second command, then it is refused as before
> given an agent session, when it adds the key with the CLI or an edit tool, then it is refused; given the key was set any other way, when a settings write is sent, then it still runs only on the owner's yes

## Clarifications

A host without a supported prompt refuses the write. Only literal REST targets qualify.
Of an environment's children only its deployment branch policies qualify, since limiting an
environment to one branch needs one. Secrets, variables and protection rules stay closed. A request file holds one JSON object of at most 4096 UTF-8 bytes,
with whole numbers only, so the preview never rounds.
The key counts only when the `allow = [...]` line of the config spells it out. The CLI never
adds it, however it is called. The hook refuses an edit that leaves such a line, and one whose
old text is not in the file, because its result is unknown. A shell command that writes the file
is not judged. The owner's prompt on each write stays the protection.
The preview preserves key order and escapes non-ASCII characters.
