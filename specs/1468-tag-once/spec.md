# One approved tag

An owner can authorize one tag on a commit already in the default branch history.
The first matching REST creation passes. Missing approval or a different repository,
case-sensitive name or commit gets a tag refusal with the owner question.
Branch writes keep their existing checks. Tag moves, deletions and tag pushes
stay closed. The recorded routes keep their decisions and reasons.

## Clarifications

Use a verified infra question for a release action. Spend approval when the
hook permits the call, even if the command later fails. Only the answering
clone can spend it, since independent clones cannot lock a shared ledger.

## How this fails

Concurrent calls might both read an unused ruling. A branch and tag with
the same name could give the wrong history. Duplicate fields could change
the request after the guard reads it.
