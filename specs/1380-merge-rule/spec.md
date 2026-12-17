# Merge without the owner when nothing is owed

An owner can add `auto-merge` to the workspace allow list. During a shepherd
pass, an open, ready PR with no blocking evidence gaps can then merge at the
head that was checked. The ledger records the evidence and the result.

- A configured owner path or a change to the rules, verdict shape or attestation
  waits for the owner. The board identifies the path, including a rename source.
- Missing attestations, unresolved findings and incomplete security gates hold
  the merge. A refusal goes to the owner with its reason.
- Above a 15% change failure rate the repository waits. At or below that
  threshold it can merge again. The existing 28-day window and minimum of five
  merges apply.
- Without opt-in, the pass makes no merge requests.
