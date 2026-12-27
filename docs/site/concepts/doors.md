# The doors

The doors are WUWEI's police powers: a short, closed list of refusals for what cannot be taken
back. Everything else passes and is recorded. Adding a door is a design change, not a fix.

Claude Code and Codex use PreToolUse. [OpenCode](opencode.md) checks calls
before execution and uses GitHub for owner decisions.

| Door | Refused | Why |
| --- | --- | --- |
| Merge with gaps | a merge by any route (`gh pr merge`, a REST PUT on `.../pulls/<n>/merge` or `.../ccr/auto_merge` in any spelling, a GitHub MCP merge tool) while the PR has safety gaps (a breaking change without its announcement and your confirmation among them), listing them; arming auto-merge passes when only pending review, running CI (a required check not yet created included), or GitHub's own merge hold remains | the moment code reaches everyone is the moment evidence matters |
| Ungated PR | a PR opened ready for review (`gh pr create`, `gh pr new`, a REST POST on `repos/<owner>/<repo>/pulls` or a GitHub MCP create tool without draft), the flip to ready (`gh pr ready`, a REST POST on `.../pulls/<n>/ccr/ready_for_review`, MCP `update_pull_request` with draft false) or a reviewer request on a draft (`gh pr edit --add-reviewer`, `.../requested_reviewers`, MCP reviewers or `request_copilot_review`) before the gates the diff needs pass at the head, listing them, or the flip and the reviewer request on a draft until each plan item appears at most once and CI is green at the head (a check failing, running or not started, or a required check not run), naming it; a draft opens before them, and an owner exception for the gap at that PR and head opens the flip and the reviewer request | the gates read the draft while CI runs, and review and merge start at a gated head with green CI, so no gate races a merge |
| Admin bypass | `gh pr merge --admin` (or `--admin=true`, `--admin=1`; always refused), a `gh api` write to `repositories/<id>/...` (spell it `repos/<owner>/<repo>/...`), a `gh api graphql` query WUWEI cannot read (stdin, a missing file, a file outside one plain `gh` call), `wuwei init --rulesets` from a seat, `gh api` writes to protection, rulesets, statuses, collaborators, hooks, keys, secrets, environments; `gh repo delete` or a REST DELETE on the repository; a `gh api graphql` mutation that merges, arms auto-merge, opens a PR, marks one ready, requests reviewers, moves a ref, commits to a branch or changes protection or rulesets | only the owner can approve a [settings write](#repository-settings) |
| History | force pushes in every form; pushes to or deletion of the default branch (a destination as git 2.43 reads it: `main`, `heads/main` or `refs/heads/main` after the last colon, or the ref git itself resolves a source alone to; the matching refspec `:`, `--all`, `--branches` and a glob whose destination can match it; a word an option takes is no refspec, and every word after the first `--` or `--end-of-options` is one; a push of a ref named `--`, which git reads per worktree, and a push whose refs git cannot read in 5 s too), including the GitHub MCP `push_files`, `create_or_update_file` and `delete_file` tools on it or with no branch (a force push, push or delete to a git directory in a scratch folder passes in one plain git call); a git command naming `push` after an option before the subcommand that git 2.43 does not take, or after a `-c` or `--config-env` setting `remote.*`, `branch.*`, `url.*` or `push.default`; any git command after a `-c` or `--config-env` setting an alias or an include; `gh api` writes to `merges`, `git/refs/` or `contents/` on any branch | published history does not come back |
| Authorship | trailers or adverts crediting an AI tool, model or vendor in commits, PRs, issues or comments, and any agent sign-off | only a person can certify a contribution and the person who merges answers for it |
| Secrets | a secret pattern or the workspace canary in an MCP call or a network command | a leaked secret cannot be unleaked |
| The record | writes to the ledger (`.wuwei/ledger`, `.wuwei/ledger.jsonl`, or `.wuwei` itself) or to the canary (`.wuwei/canary`, which the leak check reads; removing it is refused too) in the spellings sh expands (`//`, `/./`, `..`, globs such as `.wuwei/*` and `.w*/ledger`, braces such as `{l,}edger`); writes to the cache (`.wuwei/cache`), whose entries feed gate inputs (removing a cache file passes); `find` with `-delete`, `-exec`, `-execdir`, `-ok`, `-okdir`, `-fprint`, `-fprint0`, `-fprintf` or `-fls`, or `rg --pre`, on those paths (the cache included); a path in a `python -c` body (a bare regex like `.*` counts as text in `sed` scripts, or in the code of one Python program given with `-c` or as a here-document, while the rest of the command is only `cd`, `echo`, `timeout`, `git diff`, `git status` and `cat`, `head`, `tail`, `grep`, `ls`, `wc` or `diff`; the sed script has no `e` command or flag and no `-f` file; the Python code names no `subprocess`, `glob` or `fnmatch` and no `system`, `popen`, `exec`, `eval` or `spawn` call; and there is no command substitution, assignment or variable outside quotes); a writer or a redirect after `cd .wuwei`, or in a command whose `-C`, `--chdir` or `-D` value names `.wuwei` (`env -C .wuwei`, `sudo -D .wuwei`); `git clean` with `-x`, `-X` or an exclude that is not a plain word, unless every pathspec and `-C` dir is a plain word lying outside `.wuwei` (dry runs included), and git clean after any git option but `-C` or with `GIT_` in the command; writes under the harness's transcripts (Claude Code's `.claude/projects` or Codex's `.codex/sessions`) in the same spellings, reads passing, and Claude Code's memory (a file directly in `<project>/memory`, by Write, Edit, a redirect, `tee`, `sed -i`, `truncate` or `rm` on its literal path) writable; a hand-made `wuwei hook` call, or a literal `-m wuwei hook` through any interpreter; from a seat, a write to `.wuwei/config.toml`, `.wuwei/plan.json` or `.wuwei/goals.md` by every route above, `wuwei config <key> <value>`, the `wuwei plan` actions that write the plan, `wuwei sync` and a push to `wuwei/state` (your own session keeps them all); from a seat, any command naming `.wuwei`, the config, the plan, the ledger or the canary, read from each folder a `cd` reached, or run in `.wuwei` or the ledger folder, unless its program is a reader (`cat`, `head`, `tail`, `grep`, `rg`, `find`, `du`, `jq`, `wc`, `diff`, `cmp`, `ls`, `stat`, `test`, `shasum`, `cd`), so a seat's `sed -n`, `git log`, `sudo cat` or a `-m` message naming a record is refused too. The doors read the words `eval` runs, behind `command`, `builtin` and `time` too | an audit you can edit is not an audit; a seat that sets its own tier or reviewers grades its own work |
| Your attention | an owner question (AskUserQuestion in Claude Code, or `request_user_input` in Codex) without an owner class | a question the process answers costs you for nothing |
| Infrastructure | terraform, tofu, pulumi, kubectl and helm writes need an owner decision. Claude Code can prompt. With `owner-on-github`, leave the command to the owner | a one-way door you decide |

Eligible default-branch pushes, direct writes and merges defer to GitHub when WUWEI verifies
a PR requirement and rules without bypass. A CLI merge must name the PR by GitHub URL or
specify its repository with `-R` or `--repo` in a plain command.
Bare PR numbers use WUWEI's evidence check. REST writes with a `..` segment are always refused.
Eligible first pushes to an empty repository can carry one root commit.

A door that cannot read its evidence stays shut. Every other hook fails open: if a hook breaks,
the work goes on and `hook.error` is recorded. The one exception: if the PreToolUse hook fails before
it can judge (an import, its arguments, the version read), every PreToolUse call is refused. An account
with no password-database entry is not such a failure: the doors still judge, and owner answers and
seat stops are recorded as unconfirmed.

## Repository settings

To review changes in your own Claude Code session, add `repo-settings` to the `allow = [...]` line in
`.wuwei/config.toml` by hand. Keep the list on one line, or it does not count. It starts off. A restored config leaves out `repo-settings`.
In `default`, `acceptEdits` or `auto`, one plain command such as
`gh api -X PUT repos/o/r/branches/main/protection --input rule.json` asks once. Check the
repository, method, endpoint and full JSON body before saying yes. A PUT can replace a rule.
Check the existing settings separately to see what would change.
In `auto`, Claude Code can still deny a call it independently flags.
Only approve a file you control and leave it unchanged until the command finishes.

Use an unquoted path starting with `repos/owner/repo/` and ending in a ruleset, branch
protection, environment or `environments/<name>/deployment-branch-policies` endpoint. Limiting an
environment to one branch takes two writes, so it asks twice: the environment with custom branch
policies on, then the policy that names the branch. Omit placeholders, hosts, percent escapes and headers.
Omit the body or use `--input file.json` with one UTF-8 JSON object up to 4096 bytes
in a regular file. The prompt shows the parsed object on one line with ASCII escapes.
Duplicate keys, fractions, exponents, detected secrets and the workspace canary stop the request before the prompt.
Field flags (`-f`, `-F` and their long forms), stdin,
compound commands, environment secrets and variables, and GraphQL mutations that change
rules stay refused. Seats, Codex, OpenCode, other modes and `owner-on-github` leave the change to you.

## How strongly a door holds

A hook on your machine is cooperative: it stops honest mistakes and visible workarounds, but
anything running as your user can write any local file. WUWEI is explicit about that with three
levels, which `wuwei doctor` prints per repository:

| Level | Meaning | Example |
| --- | --- | --- |
| wall | the code host or the credentials make it impossible | a ruleset that requires PRs and blocks force pushes |
| refused | a hook refuses it with the reason | the merge door on a repo without a ruleset |
| detected | it can happen, and the audit shows it | a merge done in the browser shows as an exception in the report |

To turn refusals into walls: give the agents their own GitHub identity (an App or machine user
with write access and no admin), protect default branches with rulesets, require code-owner review
on your `owner_paths`, and keep infrastructure and publishing credentials out of the agents'
environment.

## Andon

From the Toyota production line: anyone who sees a problem that breaks the line pulls the cord. A
seat that finds a repository broken for everyone (its base branch red, a leaked secret, a broken
shared dependency) runs `wuwei andon owner/repo --reason "..."`. New builds in that repository wait
until the cord is cleared with `--clear`; other repositories keep flowing.

**Why:** building on a broken base multiplies the damage. Stopping one stream, by the agents'
own judgment, is responsible autonomy; stopping everything is not.

## Authorship

No commit, PR, issue or comment credits an AI tool, model or vendor, even by harness default, and only a person signs off.

Use the configured human or bot identity. Leave out any credit line the harness would add.
WUWEI checks these plain writes before they run.

- `git commit` with `-m`, `--message`, `-F <file>`, `--file` or `--trailer`.
- `gh pr` and `gh issue` with title or body flags, including `-F <file>` and `--body-file <file>`.
- REST writes through `gh api` and GitHub MCP writes with body, title or message fields,
  including commit titles and messages and each review comment body. Queries and file contents pass.
- `wuwei ask` checks the assembled comment.
- `git commit`, `merge`, `cherry-pick`, `revert` and `am` with sign-off enabled.
  Git abbreviations count and the last sign-off setting wins. A message or trailer adding
  `Signed-off-by` is refused too. Where a DCO is required, the person signs before merge.

Use plain quotes or a message file instead of ANSI-C quotes (`$'...'`). The early check
skips stdin, reused messages, curl, GraphQL and abbreviated flags such as `--mess` and
`--trai`. It can miss `git commit -F=body` when the file is named `=body`. Use `-F ./=body`.
A folded trailer with indented prose can escape the matcher. PR evidence checks the
title and body before ready.

Except for pushes that only delete, WUWEI checks `HEAD --not --remotes` whatever the
push names. This covers commits reachable from HEAD that no remote-tracking ref
contains. Other branches, tags and work pushed from another branch are outside this
check. A push that sends nothing can still flag HEAD. When a `cd` may not
move the push, as in a subshell, a pipeline or a condition, WUWEI reads each folder the push may run in.

A narrow fetch can miss a published branch. Fetch every branch with
`git fetch <remote> '+refs/heads/*:refs/remotes/<remote>/*'` and push again.
Only if the fetch succeeds and the same commit is still named is it on no branch
of that remote. Check any other place it may have been published before amending
the tip or rewording an earlier commit.

Human signatures in history pass. So do people named Ai, Claude, Cline, Devin, Gemini, Kiro
or Opus with an ordinary address, unrelated bots, product discussion and fenced examples.
Any other product name, a known tool address, one of those names with a version or product
word, or an advert for a tool or vendor counts.
Describe substantial help and how it was checked without naming products.
