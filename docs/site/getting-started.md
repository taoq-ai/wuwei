# Getting started

## Requirements

Use a GitHub repository, Git, an authenticated GitHub CLI (`gh`) and Python 3.11 or newer.
The Python code uses only the standard library. Claude Code and Codex run on Linux,
macOS and Windows. OpenCode needs Linux and a JavaScript forwarder included with WUWEI.

CI runs the suite on all three with Python 3.11, 3.12 and 3.13. The shell launcher looks for Python 3.11 or newer in this order:
`WUWEI_PYTHON`, then `python3.15` down to `python3.11`, `python3`, `py -3` (the Windows launcher)
and `python`. The first one at 3.11 or later runs WUWEI. A harness can give hooks a shorter PATH
than your shell, so an older `python3` may come first there, for example macOS's
`/usr/bin/python3` 3.9. When no interpreter fits, this launcher refuses the call with one line that
names each interpreter tried and its version. Set `WUWEI_PYTHON` to the full path of a 3.11 or
later interpreter to choose one. On Windows the Codex launcher tries
`WUWEI_PYTHON`, `py -3` and `python`. `wuwei doctor` names its interpreter.
In Claude Code and Codex it also reports the interpreter from a recent hook.

On Windows, Claude Code runs hooks through Git Bash, so install
[Git for Windows](https://git-scm.com/downloads/win) and Python from python.org (it brings `py`).

The doors read every command as bash. A command run through PowerShell, cmd, wsl or zsh
(`powershell -Command ...`, `cmd /c ...`) is not unwrapped yet, so Codex on Windows, which runs
PowerShell, and zsh on macOS get weaker doors than bash.

## Install

Choose one setup below. Run commands from the workspace root. Substitute the full path
to the installed `bin/wuwei` for `wuwei` (`bin\wuwei.cmd` in Windows Command Prompt).

### Claude Code

In Claude Code:

```text
/plugin marketplace add taoq-ai/wuwei
/plugin install wuwei@wuwei
```

For a verified install, use the signed `wuwei.tar.gz` release asset: it carries
`MANIFEST.sha256` and its signature.

Restart Claude Code.

The `wuwei` CLI is not on your PATH; it lives inside the installed plugin. From the directory that
will own the workspace (usually your main repository), call it by its full path:

```sh
WUWEI=$(find ~/.claude/plugins -type f -path '*/bin/wuwei' | sort | tail -n 1)
"$WUWEI" init
"$WUWEI" doctor
```

In Claude Code and Codex, each session's start prints the path as `WUWEI CLI: <path>`, so the
agents call it without help.

`init` creates `.wuwei/` and merges WUWEI's rules into `.claude/settings.json`: an allow list for
everyday work, deny rules for the doors, ask rules for infrastructure. Your own rules stay as they
are. `doctor` checks the install and prints, per repository, how strongly each door holds.

For Claude Code on the web, add `--cloud` to `init` and commit `.claude/`.
See [cloud sessions](concepts/cloud.md).

### Codex

```sh
codex plugin marketplace add taoq-ai/wuwei
codex plugin add wuwei@wuwei
wuwei init --codex
```

Start Codex in the workspace. Review project trust and the hooks in `/hooks`.
Run `wuwei doctor` inside Codex. See [running on Codex](concepts/codex.md)
for native builders, reviewers and detached jobs.

### OpenCode

Run `/path/to/wuwei/bin/wuwei init --opencode` outside the session.
Follow [running on OpenCode](concepts/opencode.md) to set up GitHub answers
and check the doors. You can plan and work here. Seats only record reservations.

## More repositories

Ask the planner to add a repository, or run `wuwei config repos owner/a,owner/b`. The command
replaces the whole list, so name every repository you want to keep.

## Your first day

1. Open your harness at the workspace root. Check `wuwei doctor` in the session.
2. Start the `wuwei-run` skill (`/wuwei-run` in Claude Code and OpenCode).
   With no goals yet, it proposes up to three. Review the ranked plan in
   `.wuwei/plan.html` and approve it or request changes.
3. Work as usual. Check the [owner question classes](concepts/decisions.md#asking-the-owner)
   for decisions that need you.
4. Use the `wuwei-close` skill when you stop. It writes the report and, where seats run, starts the retro. Claude Code planners also [checkpoint finished days](concepts/the-day.md#checkpoints) automatically. Planning again reopens the day.

## Give agents their own identity

The strongest doors live on the code host, not on your machine. Give the agents a GitHub App or
a machine user with write access and no admin rights, require approving reviews on default branches with a no-bypass
ruleset, and keep infrastructure credentials out of the agents' environment. GitHub then enforces review. See [the doors](concepts/doors.md).
