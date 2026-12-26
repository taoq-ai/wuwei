# Plan

Two rules instead of a list of settings.

1. A door reads the checkout with Git plumbing, and no read may reach a remote. The history check moves from `log` to `rev-list`, and history git cannot read gives one fixed reason, whatever the cause. `_git` in `guards.py` turns off lazy fetches and allows no transport. Git reads a bundle address without asking which transports are allowed, so the first is needed; a Git that does not know it still has the second.
2. The automatic sync runs in a bare repository that the hook makes for that one step and then removes. It holds origin's fetch and push addresses and nothing else from the checkout. The addresses are copied as Git prints them, and only a relative folder gets the checkout's folder in front. Git keeps working in the hook's own repository, because a relative program path in the user's settings would otherwise be looked up in the checkout. Its own settings refuse folders and `ext::`, and Git treats every address as not typed by the user, so the user's protocol policy stays in force. It stands in `~/.wuwei-sync/`, a folder of WUWEI's own in the account's home, because a sandboxed job may write in the temp folder. It fetches one commit of the state branch, since each run starts empty.

Assumptions:

- Settings kept only in a checkout (a deploy key, a credential helper, an identity) do not reach the automatic sync. They belong in the user's global settings. A report of a setup that cannot move them there would overturn this.
- The account's home folder is outside what a sandboxed job can write. A harness that opens it would overturn this.
- An address the checkout names is still followed. Which addresses a host may sync with is a separate decision.
