# Spec: a release-please PR is read as generated (X-1, X-2)

## In my words

The 1.2.1 release PR (taoq-ai/wuwei#1072 at 2fbffd8) bumped a version in three files and held two
gaps: "no test in the diff" and "gates missing: quality". You accepted both as exceptions, and every
release PR would need the same two. After this change evidence reads such a PR the way it reads a
docs PR: no test gap and no gate gap. CI, review threads, owner review and the other safety gaps
still apply.

A PR is a release PR only when all three hold:

1. Its author's login is the workspace owner's login, `github-actions[bot]` or `release-please[bot]`.
2. Its head branch starts with `release-please--`.
3. Every changed file is `.release-please-manifest.json`, `CHANGELOG.md`, or an `extra-files` path
   that `release-please-config.json` names, read from the base branch. In the manifest and each
   extra-file, every added or removed line of the patch, split on `\n` only as git does, is a whole
   version line: `"version": "<semver>"` in an extra-file, `"<path>": "<semver>"` in the manifest, with
   a strict ASCII semver value. CHANGELOG.md may change freely. A missing or empty patch or a renamed
   file does not count.

Anything else keeps every gap. When the config cannot be read or parsed, only the manifest and
CHANGELOG.md count, so `plugin.json` keeps the gaps.

## Acceptance scenarios

1. The 1.2.1 shape (bot author, `release-please--` branch, plugin.json, manifest, CHANGELOG): neither
   "no test in the diff" nor a gates gap is listed.
2. The same files from any other person, or on a branch not starting with `release-please--`, keep both gaps.
3. A bot `release-please--` PR that also changes `cli/wuwei/guards.py`: both gaps.
4. `release-please-config.json` unreadable on the base branch: only the manifest and CHANGELOG count;
   plugin.json keeps both gaps.
5. The runtime size test still passes at 3,000 lines or fewer.
6. (Fix round 1) A bot `release-please--` PR whose plugin.json patch adds a `hooks` entry, or whose patch
   GitHub omitted, or that renames a file into CHANGELOG.md: both gaps.
7. (Fix round 2) A plugin.json line that hides a hooks key behind a bare CR, U+2028 or form feed, or
   a line such as `"hooks": "1.0.0.md"` or `"mcpServers": "1.0.0.json"`: both gaps. #1072's patches still pass.
8. (Fix round 1) A config of `{}`, an extra-files entry with no `path`, a string `extra-files`, or a config
   nested too deep to parse: only the manifest and CHANGELOG count.
9. The same release as in scenario 1 under the workspace owner's login has no test or gate gap.
10. If the owner's login cannot be read, a person's release keeps both gaps. Both bots still qualify.

## Requirements

- FR-1: `evidence.release(root, repo, pr)` is true only when the author, branch and file conditions all hold.
- FR-2: the config is read with `gh.file` at the PR's base branch, never at its head, so a PR cannot
  widen its own allow list.
- FR-3: an `extra-files` path resolves under its package path; a leading `/` means the repository root.
- FR-4: a missing file, invalid JSON, an unexpected shape or any other error while reading it adds no
  paths (fails closed); `release` never raises.
- FR-7: `gh.pr` keeps each file's REST `patch` and whether it has a `previous_filename`.
- FR-5: for a release PR, `gaps` passes no files to `gates_for` and lists no test gap; every other check is unchanged.
- FR-6: evidence.py frees the lines it adds; the runtime stays at 3,000 lines or fewer.

## Assumptions

- The Release Please GitHub App posts as `release-please[bot]`. The action with the default token
  posts as `github-actions[bot]`. A release workflow with a personal token posts as that person.
  If the owner opens a PR by hand with the same branch and diff, WUWEI also reads it as generated.
- A release PR follows the docs rule exactly: when the change failure budget is overrun, every gate is
  required again, as for docs. Overturned if the owner wants release PRs exempt even then.
- Only the root `CHANGELOG.md` counts, as the item says; a monorepo package's own changelog keeps the gaps.
  Top-level `extra-files` defaults in the config are not read. Both fail closed.
- An extra-file counts only when its version key is `"version"`. An extra-file whose jsonpath names
  another key, a generic (non-JSON) extra-file, and a CRLF file all keep the gaps (fail closed).
