# Harness permissions

Your harness decides which tools can run. WUWEI checks calls through hooks.
[Codex](codex.md) reads exec rules in `.codex/rules/wuwei.rules` after
`wuwei init --codex`. [OpenCode](opencode.md) uses a forwarder installed
by `wuwei init --opencode`.

## Claude Code

Claude Code reads `.claude/settings.json`. WUWEI keeps no second allow list.

`wuwei init` merges three sets of rules into the project settings and leaves your own untouched:

| Rules | Contents | Why |
| --- | --- | --- |
| allow | `git`, `gh`, reading, writing and searching files | everyday work should not prompt you |
| deny | force pushes, admin merges (`--admin` is always refused), repository deletion, edits to the ledger | the doors, held by the harness as well as the hook |
| ask | terraform, tofu, pulumi, kubectl and helm writes | infrastructure is your decision |

Eligible default-branch pushes, direct writes and merges defer to GitHub when WUWEI verifies
a PR requirement and rules without bypass. A CLI merge must name the PR by GitHub URL or
specify its repository with `-R` or `--repo` in a plain command.

Deny rules and WUWEI's hook refusals take precedence over allow rules. An allowed tool still
passes the doors on each call that Claude Code sends to the hooks.

### Allowing a tool

To let the team post to Slack or update Linear, allow the tool the way you always would: answer
"Yes, don't ask again" on the prompt, or add `mcp__slack` (a whole server) or
`mcp__linear__save_issue` (one tool) to `permissions.allow`. WUWEI still scans every outward call
for secrets and the workspace canary, whatever the rules allow.

### Fewer prompts

If you still see prompts you always approve, Claude Code's `/fewer-permission-prompts` skill reads
your transcripts and proposes allow rules for them.

**Why:** a permission system you maintain twice drifts, and a plugin that re-asks what the harness
already allows is friction for nothing.
