# Digest

The owner can be told what changed, and what is stuck and why, without asking.

## Acceptance

- given two merges and one recorded run since the last digest, when wuwei digest runs, then it prints those three with links and records its time
- given no change since the last digest, when it runs, then it prints nothing and exits 0
- given a PR approved with no gaps and not merged within the set time, when the board or digest is read, then it shows as stalled with that reason
- Given an item with no commit, run or reply past the set time, when the digest runs, then it lists the item with its last event.

An external sender can forward stdout as a single message. It can skip empty output.
