# Spec: wuwei sync tells a missing state branch from an unreadable origin (#1352)

## In my words

`sync._fetch` maps every fetch error to None, which means "no state branch yet". An origin that
cannot be reached (a network fault, a moved remote, refused credentials) looks the same as a first
sync. `pull` then prints `no wuwei/state branch yet`, `push` answers `state already pushed` from its
local digests, and `wuwei sync` exits 0 with nothing read. A host session restores nothing and says
nothing.

After this change a failed fetch asks `git ls-remote --exit-code origin refs/heads/<branch>`. Exit 2
(origin answered, the ref is absent) keeps today's first publication. Any other exit raises
`cannot read <branch> from origin: <git's error>`. `wuwei sync` runs the pull first, so it exits 1
with that message on stderr before the push reads its cache. The SessionStart hook already catches
any sync error, prints it and fails open; the restore of a fresh clone now also removes the
`.wuwei/` folder it created when the read fails.

## Acceptance scenarios

1. Unchanged local state, unreachable origin: `wuwei sync` exits 1, stderr starts
   `wuwei sync: cannot read wuwei/state from origin`, stdout never says `already pushed`.
2. Reachable origin with no state branch: the first sync publishes as today (existing tests:
   fresh clone, configured state branch).
3. `WUWEI_SYNC=1`, unreachable origin: the SessionStart hook exits 0, stderr names the failed read,
   and no `.wuwei/` folder is left in the clone.

## How this fails

- A fetch that fails while the ref exists (ls-remote exit 0) is read as a first sync and publishes
  a parentless commit, which origin then refuses: only exit 2 counts as absent, and a test pins
  exit 0.
- A restore that raises mid-way leaves an empty `.wuwei/` that later reads as a stray folder: the
  restore removes the folder it made unless a `config.toml` landed.
- The Stop hook's push with unchanged state still answers `state already pushed` without a network
  read (see Assumptions).

## Assumptions

- `push` keeps its early return from local digests: the Stop hook stays offline when nothing
  changed. The promise's "raises before the push cache is read" holds through `wuwei sync`, whose
  pull raises first. Overturn if the owner wants every Stop to probe origin.
- An origin with no `origin` remote configured now fails the pull (ls-remote exits 128) where it
  printed `no ... branch yet`; its push already failed. Overturn if a remote-less clone should
  sync silently.
- Line budget: the identity fallback in `push` folds from five lines to two (a test now pins it),
  so the runtime goes from 4,400 to 4,399 lines.
