# Feature Specification: a workspace is a `.wuwei/` that holds `config.toml`

**Feature branch**: `fix/find-needs-config`
**Item**: WUWEI-FIND-CONFIG, tier standard, goal G-15
**Input**: on 2026-12-09 at 14:56 a gate seat whose cwd was a repository checkout below the workspace wrote its
verdict to the relative path `.wuwei/verdicts/...`. That made a `.wuwei/` in the checkout holding only verdicts.
`ws.find` took the first `.wuwei/` upward, so every later plan add, owner answer and SubagentStop attestation from
sessions in that checkout went to the stray folder: a lost plan approval and eight uncounted gates.

## The promise in my words

`ws.find` picks the workspace root for the CLI and every hook. It must answer only with a folder whose `.wuwei/`
holds `config.toml`; a `.wuwei/` without one is never a workspace and the search goes on upward. The gate charter
names the verdict path from that workspace root, so a seat in a repository checkout writes no relative `.wuwei/`.

The acceptance scenarios, restated:

1. A repository checkout below a real workspace holds a stray `.wuwei/verdicts`. `wuwei` run in the checkout, or
   in a linked worktree of it, resolves the real workspace. A real nested workspace (with `config.toml`) still
   wins over the one above it.
2. A gate seat whose cwd is that checkout writes its verdict and hands back. The verdict lands under the
   workspace root's `.wuwei/verdicts/` and its attestation in the workspace ledger, never in the stray folder.

Outside: removing stray folders already on disk, a guard that refuses a Write into a stray `.wuwei/`.

## How this fails

1. A real workspace with no `config.toml` (made by hand, or before `wuwei init` wrote it) stops resolving.
   Held: `wuwei init` writes `config.toml`, and 0.34 workspaces already had one; `wuwei` names `init` when none is
   found.
2. A cloud clone that holds a stray `.wuwei/` no longer resolves, so `sync.restore` makes the folder and raises
   on the existing one. Held: restore sets up into an existing folder and never removes one it did not make.
3. A seat still writes a relative path. Held: the charter and the SubagentStop refusal name the absolute
   workspace path, and a verdict written under any `/.wuwei/verdicts/` is copied into the workspace once `find`
   resolves the real one.
4. A workspace whose `.wuwei/` is at mode 000 stops resolving, so every hook returns at once and its doors open.
   Held: a `.wuwei/` that cannot be searched counts as the workspace, and the door fails closed on the read.

## Requirements

- FR-1: `find` returns the nearest folder at or above the search point whose `.wuwei/config.toml` is a file; the
  linked-worktree redirect looks for the same, and the look-ahead boundary is unchanged. A `.wuwei/` the process
  cannot search (mode 000) still counts, so its hooks fail closed as before.
- FR-2: `sync.restore` sets up a workspace in an existing `.wuwei/` with no `config.toml` and keeps it on failure.
  A state branch with no `config.toml` restores no workspace, so restore and `find` agree.
- FR-3: the gate charter names `<workspace>/.wuwei/verdicts/...` with `<workspace>` the absolute path of the
  folder whose `.wuwei/` holds `config.toml`; the SubagentStop refusal names that absolute folder.
