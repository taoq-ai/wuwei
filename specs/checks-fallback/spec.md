# Spec: read CI from the Actions jobs when check-runs answers 403 (wuwei-checks-fallback)

## In my words

A fine-grained personal access token cannot hold the Checks permission; only GitHub Apps can. On
the A.Team host (owner_token identity), `GET repos/<repo>/commits/<sha>/check-runs` answers 403, so
`wuwei evidence` cannot read CI and the ready and merge doors hold, although `gh run list` works.
After this change, a 403 from check-runs, and only a 403, makes `gh.pr` read the head's workflow
runs and their jobs from the Actions API into the same rollup. Any other failure still fails closed.

## Acceptance scenarios

1. check-runs answers 403 and every job of the head's workflow runs succeeded: CI reads green, and a
   required check named like a job counts as passed.
2. check-runs answers 403 and a job failed: CI reads failing. A job still running: CI reads running.
   An older failed attempt of a job beaten by a newer green one reads green (#1210).
3. check-runs fails with anything other than 403 (404, 500), or the Actions read also fails: evidence
   reads "evidence unreadable", as today.

## Requirements

- FR-1: `gh.check_runs(repo, head)` returns the check runs at head; on a `GhError` whose text holds
  `HTTP 403` it returns the jobs of every workflow run at head instead.
- FR-2: any other error, and any error of the Actions reads, raises, so evidence fails closed.
- FR-3: the jobs feed the same `statusCheckRollup` entries (name, status and conclusion upper-cased),
  the newest of each name by id deciding.
- FR-4 (security fix round): a non-required check from another App (CodeQL, Codecov) is not among
  the jobs. When CI was read through the jobs, every job has completed and GitHub reports the PR's
  mergeable_state as `unstable`, a failing entry "a check outside Actions (check runs unreadable,
  GitHub reports the PR unstable)" holds the PR.

## Assumptions

- The HTTP status is read from the `GhError` text, which carries gh's last stderr line ending in
  `(HTTP 403)`. Overturned if gh changes that format; the fallback would then not run (fails closed).
- Actions job names equal the check run names GitHub creates for them. A check from another GitHub
  App is absent from the jobs and reads as a required check not run (fails closed).
- GitHub may report mergeable_state `unknown` while it computes it; that read does not hold, as
  on a classic token before CI is read. Overturned if a PR merged with a failing App check.
- One page of 100 runs and of 100 jobs per run is enough, as one page of check runs was before.
