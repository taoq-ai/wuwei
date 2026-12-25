# Plan

Two rules instead of a list of settings.

1. A door reads the checkout with Git plumbing, and no read may reach a remote. The history check moves from `log` to `rev-list`. `_git` in `guards.py` allows no transport, so a lazy fetch in a partial clone stops too.
2. The automatic sync runs in a bare repository that the hook makes for that one step and then removes. It holds origin's fetch and push addresses and nothing else from the checkout. It stands in the account's home folder, because a sandboxed job may write in the temp folder. It fetches one commit of the state branch, since each run starts empty.

Assumptions:

- Settings kept only in a checkout (a deploy key, a credential helper, an identity) do not reach the automatic sync. They belong in the user's global settings. A report of a setup that cannot move them there would overturn this.
- The account's home folder is outside what a sandboxed job can write. A harness that opens it would overturn this.
- An address the checkout names is still followed. Which addresses a host may sync with is a separate decision.
