<p align="center"><picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/site/assets/hero-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/site/assets/hero-light.svg">
    <img src="docs/site/assets/hero-light.svg" alt="Plan passes fill a ranked queue against your goals, an agent team works three parallel lanes, the gates review each item at its head, the shepherd follows the pull requests, and each merges when its evidence has no gaps. Only a one-way question reaches you." width="100%">
</picture></p>

<h1 align="center">WUWEI 无为</h1>

<p align="center"><strong>Responsible autonomy for agent teams.</strong></p>

<p align="center">Your agents plan, build, review and ship. WUWEI audits the evidence, holds the few
doors that do not reopen, and asks you only what is yours.</p>

<p align="center">
<a href="https://github.com/taoq-ai/wuwei/actions/workflows/tests.yml"><img alt="Tests" src="https://github.com/taoq-ai/wuwei/actions/workflows/tests.yml/badge.svg"></a>
<a href="https://github.com/taoq-ai/wuwei/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/taoq-ai/wuwei"></a>
<a href="LICENSE"><img alt="Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-blue"></a>
<img alt="Stdlib Python" src="https://img.shields.io/badge/runtime-stdlib%20Python%203.11%2B-informational">
</p>

<p align="center"><a href="https://taoq-ai.github.io/wuwei/">Documentation</a> · <a href="https://taoq-ai.github.io/wuwei/concepts/">Concepts</a> · <a href="docs/design.md">Design</a></p>

无为 (wuwei, said woo-way) means "effortless action": work gets done without forcing it.
## What it is

A plugin for coding agents that turns your session into a team. You set goals and approve the
plan. A lead ranks the work, builders write code test first, reviewers check each change and a
shepherd takes pull requests to merge. WUWEI checks the evidence on each pull request, refuses
force pushes and guards against sending secrets.

WUWEI works with GitHub repositories only.

| Harness | Plan and work in a session | Builders | Reviewers | Systems |
| --- | --- | --- | --- | --- |
| Claude Code | Yes | Yes | Yes | Linux, macOS, Windows |
| Codex | Yes | Yes | Yes | Linux, macOS, Windows |
| OpenCode | Yes, with doors | Early, in a seat box | Early, in a seat box | Linux only |

Codex background jobs need Linux or macOS. On Windows, Codex builders run as native agents
in the session.

## Quickstart

Needs Python 3.11+, Git, and the [GitHub CLI](https://cli.github.com/) signed in (`gh auth login`),
in a project hosted on GitHub.

Choose your harness. Run setup from the project root. Use the full path to the
installed `bin/wuwei` wherever the examples say `wuwei`.

**Claude Code**. Install and restart.

```text
/plugin marketplace add taoq-ai/wuwei
/plugin install wuwei@wuwei
```

```sh
cd your-project
WUWEI=$(find ~/.claude/plugins -type f -path '*/bin/wuwei' | sort | tail -n 1)
"$WUWEI" init
```

**Codex**. Run `codex plugin marketplace add taoq-ai/wuwei`, then
`codex plugin add wuwei@wuwei`. Run `wuwei init --codex` and review the
[hook and project settings](https://taoq-ai.github.io/wuwei/concepts/codex/#check-setup).

**OpenCode**. From a shell outside the session, use a full WUWEI checkout to run
`/path/to/wuwei/bin/wuwei init --opencode`. Set up
[GitHub answers](https://taoq-ai.github.io/wuwei/concepts/opencode/) before planning.

**Then work.** Open the project in your harness, run `wuwei doctor` there and check the hooks line.

```text
/wuwei-run      # proposes goals and ranked work; you approve or change it
/wuwei-close    # when you stop: the report, and a retro where seats ran
```

In Codex, start the skills of the same name. In Claude Code, `/loop 20m /wuwei-watch` checks open
work while you are away.

## What changes for you

- **Fewer questions.** Only [decisions that are yours](https://taoq-ai.github.io/wuwei/concepts/decisions/#asking-the-owner) reach you: scope, goals, the plan, trust, infrastructure and
  what is hard to undo. Each is tagged with its kind (`one-way:`, `scope:` ...).
- **Changes go through a PR.** WUWEI defers to verified GitHub branch rules and guards the default branch when it cannot verify them. Force pushes are refused.
- **A refusal is not an error.** It lists what is missing, and the team closes the gap.

Run `wuwei init --rulesets` to create a no-bypass PR ruleset on the default branch of each
configured GitHub repository that has no rulesets. Setup includes the branch's existing
required checks. For an empty repository, push a single root commit to its default branch
first, then run setup. Setup uses the active `gh` token and reports when the token cannot
write a ruleset.

## For agents installing WUWEI

1. Check for Python 3.11+ (`python3 --version`; `WUWEI_PYTHON` names another), `gh auth status`, and a GitHub `origin`.
2. Follow the quickstart for the active harness. Ask the user to run any install command you cannot run.
3. Use the installed CLI path. Claude Code and Codex show `WUWEI CLI: <path>` at session start. OpenCode writes it into `.opencode/commands/wuwei-run.md`.
4. Run the matching `init` command, then `doctor` in the session (exit 0 ok, 1 warnings, 2 fail). A `note` row never changes the exit code.
5. Never edit `.wuwei/plan.json` or `.wuwei/ledger/` by hand. The `wuwei-rules` skill explains the rules.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `wuwei: command not found` | Use the full path from the quickstart. |
| `no .wuwei/config.toml here or above` | Run `init` from the project root. |
| `fail gh` in `doctor` | `gh auth login` |
| Claude Code warns about hooks or cannot find `/wuwei-run` | Check `/plugin` and restart. In the cloud, open a session with just this repository. |
| Codex warns about hooks | Review `/hooks` and project trust, then run `wuwei doctor` again. |
| OpenCode says OFF or lacks `/wuwei-run` | Stop the pass. Check `/plugins`, rerun setup outside the session and restart. |
| A repository warning in `doctor` | Check that GitHub rules are readable and require a PR without bypass. |

See [getting started](https://taoq-ai.github.io/wuwei/getting-started/) for cloud sessions and multiple repositories.

## Commands

| Command | What it does |
| --- | --- |
| `wuwei doctor` | Check setup and branch rules |
| `wuwei plan` | Read the ranked plan |
| `wuwei status` | See your board. Add `--all` for all sessions and process gaps |
| `wuwei evidence owner/repo#42` | Find gaps in one PR |
| `wuwei digest` | See new merges, results and waits |
| `wuwei report` | Read the day report |

[All commands, flags and configuration](https://taoq-ai.github.io/wuwei/reference/)

## Learn more

[Concepts](https://taoq-ai.github.io/wuwei/concepts/) (every idea and why it is there),
[design](docs/design.md), [constitution](.specify/memory/constitution.md), [security](SECURITY.md).

## Development

```sh
python3 -m pytest -q
```

WUWEI audits its own changes: every PR ends with one WUWEI footer naming its issue and passes its gates.
