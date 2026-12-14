# Plan: wuwei sync tells a missing state branch from an unreadable origin (#1352)

- `cli/wuwei/sync.py` `_fetch`: on a failed fetch, run `git ls-remote --exit-code origin
  refs/heads/<branch>`; exit 2 returns None, any other exit raises
  `RuntimeError('cannot read <branch> from origin: <fetch error>')`.
- `cli/wuwei/sync.py` `restore`: the fresh-clone branch removes the `.wuwei/` it created in a
  `finally`, so a raised pull leaves no folder.
- `cli/wuwei/sync.py` `push`: the git identity fallback reads `git config user.email` by exit code
  in two lines instead of a five-line try (budget).
- `cmd_sync` and `hook._sync` already turn a RuntimeError into exit 1 and a stderr line; no change.
- Vendored copy `.claude/wuwei/cli/wuwei/sync.py` matches the tree.
- Docs: `docs/site/concepts/cloud.md` names the two outcomes.
- Runtime: 4,400 to 4,399 lines.
