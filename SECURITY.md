# Security policy

## Supported versions

Only the latest release receives security fixes. Upgrade to it before you report.

## What counts

- A guard bypass reachable through the normal tools, by a cooperating agent or by an
  injected instruction.
- A way to forge a record that a guard, sweep or policy trusts as proof of an owner action.
- A bypass of the signed manifest or the integrity check.
- A credential leaked into a seat environment, an event or a log.

## What does not count

The Bash guards are cooperative mistake prevention. They are never an isolation boundary.
Out of scope is a determined process running as the owner's user with a shell: it can forge
any local file. The hard boundaries sit outside the owner's user account: the code
host's protected refs, required checks and required reviews, and publication credentials
kept out of seat environments.

WUWEI defers default-branch pushes, direct writes and merges when it can verify that GitHub
requires a PR for that branch with no bypass actors. It checks active branch rules and their
ruleset details, with classic branch protection as a fallback. Proof is cached for 30 seconds.
Unreadable proof retains the existing refusal. WUWEI still holds force pushes, protection writes,
outbound secrets, ledger and verdict integrity, and gates before ready or reviewer requests.

`wuwei init --rulesets` can only create a ruleset, and skips repositories that already have one.
An empty repository can take a single non-force root commit to its default branch. The first
push checks emptiness live. Run setup after that push.

OpenCode checks a one-use call stamp at CLI entry. Plugin loss leaves direct shell calls
unchecked. A user who controls the session can forge local stamps or remove host markers
([ADR 0003](docs/adr/0003-opencode-guards-against-mistakes.md)). Only verified GitHub
answers count in OpenCode. Keep the writer separate from the owner.

The Bash guards read a one-line command with `shlex`. They read the body of a loop, an if or a
brace group, a `bash -c` body after combined flags (`-lc`, `-e -c`), the words `eval` runs
(joined, as sh joins them, also behind `command`, `builtin`, `time` and the other wrappers), and the
command after a wrapper's options. A command whose `eval` or `sh -c` bodies nest more than 64 deep
is refused for every session. A run of punctuation that `shlex` hands back as one word (`<(`, `;>`, `&&(`,
`);`) is split into the operators sh reads, so process substitution and glued separators reach
their doors; `|&` is a pipe. Every redirect operator, with or without an fd number (`<x`, `>&2`,
`&>>x`, `<>x`, `<<x`, `<&0`, `2>&1`, `10>x`, `2>/dev/null`), or with a named fd glued before it
(`{fd}>x`, `{a_b}<x`), is read as a redirect, so the program
after it is the command. A redirect whose next token is another operator or nothing (`>&>x`,
`git push origin main >`) is a shape they do not read, and so is a command with `$'...'` or
`$"..."` quoting outside other quotes: either is refused when it names a door program, and its
segments still meet the leak, infrastructure and ledger checks. An input redirect (`<`, `<&`,
`<<`, `<<<`) reads its word, so `cat < .wuwei/ledger/a.jsonl` is not a ledger write.

The records rule matches `.wuwei` itself, `.wuwei/ledger`, `.wuwei/ledger.jsonl`, `.wuwei/canary` and
anything under them in the spellings sh expands (`//`, `/./`, `..`, the globs `*`, `?` and `[...]`, which never
match a leading dot, and brace expansion `{a,b}` and `{a..z}`; a bracket holding a POSIX class,
`[=x=]` or `[.x.]` reads as `*`, and a path whose braces expand to more than 512 words is refused
unexpanded), as a writer argument (`of=` too, and each path inside a `python -c` body), a redirect
target or an edit path. A write to `.wuwei/cache` is refused the same way, because its entries
feed gate inputs; removing a cache file passes. `find` with
`-delete`, `-exec`, `-execdir`, `-fprint`, `-fprintf` or `-fls` and an argument naming the records
is refused. After `cd` or `pushd` into `.wuwei` or below, or in a session whose directory is inside
it, a writer or a redirect to a file is refused. So is any writer or file redirect in a command
where a `-C`, `--chdir` or `-D` value names `.wuwei` (`env -C .wuwei rm -rf ledger`,
`sudo -D .wuwei ...`, `tar -C .wuwei -xf x.tar > log`), or expands past 64 words. `git clean` is read by allowlist. After any git
option other than `-C <dir>`, or with `GIT_` anywhere in the command, it is refused. With `x` or
`X`, or with an exclude (`-e` or any prefix of `--exclude`) whose value is not a plain word, it
passes only when every pathspec and `-C` dir is a plain word (letters, digits, `_ . / -`) and each
pathspec, joined to the `-C` dirs, lies below them and outside `.wuwei`. A dry run gets no
exemption, because a later `--no-dry-run` cancels `-n`. `sed` is a writer with `-i` in any
spelling (`-i`, `-i.bak`, `-Ei`, `--in-place`).

`.wuwei/config.toml`, `.wuwei/plan.json` and `.wuwei/goals.md` are changed only in the owner's own
session. They set which gates a change owes, its tier, who reviews it and, with `auto-approve`,
which items start without a `plan:` question. A seat is a call whose hook payload names an
`agent_type`. From a seat the records rule also covers the three files, by every route above, removal
included. So are `wuwei config <key> [<value>]` and the `wuwei plan` actions that write the plan:
`add`, `park`, `drop`, `done`, `restore`, `run` and `session`; `wuwei sync`; and a push to the
`wuwei/state` branch, which `wuwei sync` reads both files from (a destination git reads as that
ref: `wuwei/state`, `heads/wuwei/state`, `refs/heads/wuwei/state`, a deletion, `--all`). These are
refused when called as `wuwei` on any path, through `python -m wuwei`, or through
`$(cat .wuwei/executable)`, with any word in ANSI-C quotes (`$'plan'`, `$'\x77uwei'`: the escapes
`\xHH`, `\NNN`, `\uHHHH` and `\UHHHHHHHH` are decoded) or spliced (`con$'f'ig`). A seat's unreadable
command naming either file, `wuwei config`, `wuwei plan` or `wuwei sync`, quotes and backslashes
removed, is refused too. A push to `wuwei/state` through a local branch whose upstream is that
ref, with `push.default` set to `upstream` in git config, is not read.
Reads pass: `wuwei plan show`, `wuwei plan view`, `wuwei config` alone, `wuwei status`, `cat` and
the Read tool. The owner's own session (no `agent_type`) keeps every one of these writes.

The canary is on the records rule because the leak check looks for it: a session that rewrites or
removes it turns that check off, so `rm` on it is refused too. From a seat, a command with a word
naming `.wuwei` itself, the config, the plan, the ledger or the canary, run after `cd` or `pushd`
into `.wuwei` or the ledger folder, or naming a record from a folder a `cd`, `pushd`, `-C`,
`--chdir` or `-D` reached (`cd .wuwei/verdicts && install x ../config.toml`; past 64 such folders,
any program), or in a short option's glued value (`-o.wuwei/plan.json`, `-t.wuwei`), is refused unless its program is a reader: `cat`, `head`, `tail`, `grep`,
`rg`, `find`, `du`, `jq`, `wc`, `diff`, `cmp`, `ls`, `stat`, `test`, `[`, `shasum`, `sha256sum`,
`cd` or `pushd`. `rg --pre` and `find` with a write action (`-ok`, `-okdir` and `-fprint0` join
the list above) are writers. So `install`, `rsync`, `perl -pi`, `node -e`, `touch`, `unlink`,
`git checkout` or `git restore` of a path and any other writer are refused, and so is a reader
behind a wrapper (`sudo cat`, `env A=1 cat`, `timeout 5 cat`). The words a wrapper's cut drops
(`env perl -pi -e s/a/b/ .wuwei/config.toml git` reads as `git`) are read as their own segment for
this rule. A title or `-m` message naming a record is refused too. In the owner's own
session the rule is still a list of known writers, and those shapes pass for the canary and the
ledger there. A path built at run time (`python -c` joining the name, a list `xargs rm` reads from
a file) and a symlink to a record are not read. When the canary file cannot be read
as UTF-8, the leak check raises and the hook shuts only the calls it reads as doors or network
programs; that network pattern (hook.py `door`) needs whitespace after the program name, so
`curl>o` and `curl<i` spellings pass then.

git's options before the subcommand are read by allowlist, the options git 2.43 takes (git.c): a
valued option (`-C`, `-c`, `--git-dir`, `--work-tree`, `--namespace`, `--config-env`,
`--attr-source`, `--shallow-file`) takes the next word, so `git --config-env core.abc=Y push origin
main` meets the push door. Any other option before a push is refused, naming it. A `-c` or
`--config-env` that sets `remote.*`, `branch.*`, `url.*` or `push.default` is refused before a push,
because it decides where the push goes. One that sets an alias or an include (`include.path`,
`includeIf.*`) is refused whatever the subcommand and whatever option comes first, because an alias
runs a command the guard never reads. Set either with `git config` before the call.

The push door passes any push, force and delete included, to a git directory in a scratch folder,
so real-git evidence needs no route around it. The command must be one plain git call: `git`, its
options, `push`, then the remote as the first word, with every word plain (letters, digits and
`./=@:+-`) and no `--exec` or `--receive-pack` (or a prefix git reads as one). Each URL git
pushes to (`git remote get-url --push --all` for a remote name, so a `pushurl` or `pushInsteadOf`
counts) must be a path or a `file:///` URL. The shell's directory must lie inside the work tree,
where git reads a relative path from the top; from outside it (`--work-tree`, `core.worktree`)
git reads it from the shell's directory, so the rule refuses. git's own options (`-C`,
`--git-dir`, `--work-tree`) are passed to the guard's git calls. The path must be a git directory
(bare, or a `.git` path) with no `.git` entry inside it. Its common directory, symlinks resolved,
must lie below `tempfile.gettempdir()` or `/tmp`. It must not be the common directory of the
repository git runs in, and neither it nor any folder above it may hold `.wuwei`. Config in any
scope that sends the push elsewhere keeps the door: a `url.<base>.insteadOf` or `pushInsteadOf`
whose value starts a push URL, any `remote.<name>.vcs` or `remote.<name>.receivepack`, and a
`remote.<word>.*` key for a typed word that `git remote get-url` does not name (a remote set in
global or system config). So do a `cd`, `pushd`, wrapper, subshell, env assignment, `~`, `$`,
quote or second command, an option before the remote, a `%` escape or a host in a `file://` URL,
a worktree or non-bare path, and a network URL.

Known shapes they do not read on one line, reported and not yet fixed:

- `eval`, `source` or `.` on `/dev/stdin` or `<(...)`, and a variable as the program name.
- A `-c` body that is a variable or a substitution (`bash -c "$C"`, `xargs -I{} bash -c {}`).
- `env -S 'bash -s'` fed on stdin (the quoted string hides the shell), and shells outside the
  guards' list (`ksh`, `busybox sh`).
- `$(...)` inside double quotes, and quote splicing inside a word (a seat's config and plan
  door decodes `$'..'` splices; the other doors do not).
- A function body (`f() { ...; }`, `function f { ...; }`), `coproc`, and unquoted backticks.
- A wrapper not in the guards' list (`setsid`, `flock`, `ionice`), and a wrapper option whose value
  names a program a door reads (`sudo -u gh gh pr merge 5`, `env -C /x/git git push`).
- A records write through a path the guards do not see: a symlink, a path a program builds at
  run time (`python3 -c "open('.wu' + 'wei/ledger/a.jsonl', 'w')"`), in the owner's session a writer
  not in the guards' list (`install`; a seat's non-reader is refused), `cd` to a variable, `cd -`, or a `cd` that `CDPATH` sends elsewhere, paths fed by a pipe (`find .wuwei | xargs rm`), and
  globs that reach dot files once `shopt -s dotglob` or `GLOBIGNORE` is set (`rm -rf *`). For a
  seat's reader rule, a glob made only of `.`, `*` and `?` that ends the path (`rsync -a x/ .*`,
  `install x .??????`) does not count as `.wuwei`, so a regex `.*` in a sed or jq string passes;
  the writer list still reads it (`rm -rf .*`, `cp x .*`).
- Deleting from an ancestor without naming `.wuwei` (`find . -delete`, `rm -rf ..`): the ledger is
  hash-chained and synced to `wuwei/state`, and the guard is a tripwire, not a sandbox.
- Two steps that un-ignore the ledger: `rm .wuwei/.gitignore` (or `mv`) and then `git clean -fd`.
- A `python -c` body that builds the path (`'.wu' + 'wei'`, `'.wuwei\x2fcache'`), and git config
  set before the call (`git config alias.p push`, `git config remote.origin.push HEAD:main`, then
  `git p` or `git push`), or passed through `GIT_CONFIG_*` environment variables.
- A scratch push that git sends elsewhere through state the guard does not read: a `.git` entry
  another process plants inside the remote between the guard's read and the push (git enters
  `<path>/.git` first), or an exec path or receive hook that runs another push.
- A push whose ref the same command changes first. The push door reads HEAD, and the ref a source
  alone resolves to, when the guard runs: `git checkout main && git push origin HEAD`, or a local
  symbolic ref written and pushed with no colon in one command
  (`git symbolic-ref refs/heads/x refs/heads/main && git push origin x`).
- `git stash --all` (or `-a`, `git stash push --all`) moves the ignored `.wuwei` into a stash and
  removes it from the tree; `git stash pop` brings it back.

An owner answer (a ruling, a plan approval, an exception) and a seat stop (with its attestation)
require evidence in the harness's session transcript. Claude Code records the AskUserQuestion
tool_use and answer row or the seat's meta file and Agent tool_use. For a Codex answer,
one retained_context row of type verified_answer must match the root session, turn, call,
question and answer. The transcript must resolve to a
regular file under `.claude/projects` or `.codex/sessions` in the account's home, read from the password database, so a
hand-made hook call that sets `HOME` or `CLAUDE_CONFIG_DIR` moves nothing. Anything else is recorded
as `answer.unconfirmed` or `seat.unconfirmed` with the reason. The guards refuse writes under
`.claude/projects` or `.codex/sessions` (and to `.claude` or `.codex` itself) in the spellings the records rule reads, and after `cd`,
`pushd`, `-C`, `--chdir` or `-D` into it; reads pass, except a `python` command that names a
transcript path, which the guards cannot tell from a write (read it with `python3 - < <path>`).
Claude Code's own memory stays writable: a regular file directly in `<project>/memory` under the
account's projects folder takes Write, Edit, a redirect, `tee`, `sed -i`, `truncate` or `rm`, when
its path is literal (`~`, `$HOME` or absolute, no glob, brace or `%` once quotes are removed) and
resolves there with links read. `ln`, `mv`, `cp`, `find` and `python` never get that pass, since
they can stage a link in memory that a later write follows, and a working directory in or below
memory still holds every write. What stays open: a process that writes the transcript itself,
through a script file, a writer the guards do not list (`install`, `perl`, `rsync`), a path built
at run time, a symlink or hard link made outside the guards' sight (a hard link from a memory file
to a transcript included), or a command that sets `HOME` before its `~` expands.
Bash quoting the guards do not read writes there too: ANSI-C or locale quoting
(`$'...'`, `$"..."`) of the `.claude` segment. That is a forged
transcript line, and only the sandbox item closes it. A replayed real answer records nothing more,
since each answer id is recorded once. A gate's attestation, at its SubagentHandback (PreToolUse) and
at its SubagentStop, reads the report from the seat's own transcript: the one the payload names, or
for PreToolUse the one beside the session transcript, resolved under the projects folder, beside the
meta file that confirms the launch. A report the payload carries that the transcript does not hold
records `seat.unconfirmed` and no attestation, stop or kept report. A replayed real stop or hand-back
still re-reads the verdict file the seat's own report names, and the guards do not hold
`.wuwei/verdicts`, so two rules bind it. Only the seat's last report counts: a payload carrying an
earlier report from its transcript (one naming a path it later replaced) records `seat.unconfirmed`
as a replay. And a later sha for a path the seat already attested records `verdict.rewritten` and no
attestation, so evidence keeps the first. A resumed seat that writes a new verdict file in a new
last report attests it. A rewrite before the seat attests a path is still attested. `wuwei init` imports
0.34 decision files (`.wuwei/days/<date>/decisions/gate-*.md`) only into a workspace with no ledger
yet, so a decision file a seat writes later is never imported. The guards refuse literal spellings
of a hook call: `wuwei hook`, `wuwei -- hook`, and an interpreter's `-m wuwei hook`, `-m
wuwei.__main__ hook`, `-m cli.wuwei hook` or `-m runpy wuwei hook` (`python3`, `py -3`, `uv run
python`, any path). The transcript check, not this guard, is the boundary: a hook call built at run
time still passes (`${IFS}`, a variable, command substitution, a brace, `xargs`, `env -S`), as does a
script or `-c` body that imports the hook. A harness that keeps
transcripts elsewhere (`CLAUDE_CONFIG_DIR` or a moved `CODEX_HOME`), or an account with no password-database entry,
gets unsupported answers and stops recorded as unconfirmed while the guards keep running. An answer the
planner session never confirms (it ends before another hook call) leaves its `answer.pending` row.

Native Codex stops use the same account lookup and protection, including Windows profile lookup;
`HOME`, `USERPROFILE` and `CODEX_HOME` cannot move the accepted default root. The first metadata row
must identify the child, parent and role. A fork boundary excludes inherited rows.
WUWEI pairs the parent's direct spawn call and result by call ID. V1 returns the child UUID.
V2 returns a canonical path directly under the parent. The stop UUID maps to that
path only after proof. Missing, damaged or oversized records (over 64 MiB each)
leave the stop unconfirmed.

For code mode WUWEI trusts the harness's two spawn hooks, paired by nested
call ID and session. A digest binds the readable opening brief, role, item
and task name. Paginated history must also confirm the child in a completed
spawn or start activity. Legacy v2 must show the start activity. Legacy v1
retains no parent spawn event. A script can print fake calls or results but
these never count as receipts. A same-account process can invoke hooks with
fabricated input or write the underlying files. This is a cooperative check.

A gate needs one recorded launch for its identity and role in this session.
WUWEI checks a readable brief against the child's own input and uses its item,
role and full head. With encrypted v2 messages the child record holds the token.
WUWEI can compare tokens but cannot tell what item, role, head or acceptance
lines the planner wrote inside. A mistake inside the token can go undetected.
The task name must identify one plan item, the harness supplies the role and
the child's latest own report must repeat the item and full head. The verdict
file must agree and quote the acceptance lines. Evidence checks the reviewed
head against the PR.

Persisted identity keeps ordinary task paths unchanged; a credential/canary-bearing path uses a stable SHA256 key at launch and verified stop. Report filenames hash that key, and notification comparison applies the same mapping to the raw canonical author. The last own assistant final_answer supplies the
report; a later available task_complete must agree. The trusted SubagentStop itself supplies
completion when that later row has not been written yet. Child turn_context model/effort is recorded
separately from requested, parent and provider-resolved settings. Only the verified_answer check above confirms a Codex
question. It confirms what the session recorded. It cannot identify who operated the session.
Messages, script output and async receipts provide no such evidence. All process, dynamic-path and unseen-link limits above still apply.

Companion gates also trust the codex-companion plugin's job file under
`~/.claude/plugins/data/codex-openai-codex/state/*/jobs/` and the root Codex rollout under
`~/.codex/sessions/`. Both stores, like Claude transcripts, are writable by processes running
as the same user. The hook checks them against the planner's recorded Bash launch and job id.
For a file brief it compares the file's current Bash argument with both records. A changed
argument prevents attestation. These comparisons cannot detect a same-user writer that
replaces the records consistently.

For a Codex planner running a Claude Code gate, WUWEI trusts the planner's root
rollout under `~/.codex/sessions/` and the Claude run's own transcript under
`~/.claude/projects/*/<session-id>.jsonl`. It matches the recorded command,
agent, session, timing, brief and final verdict path. Shell output alone cannot
supply any of them. As with companion jobs, these files are same-user writable.
A process that replaces the records consistently can forge the proof. The
records establish what ran and what it reported. They cannot establish review
quality or detect a verdict replaced before its first attested read.

Claude gates launched from Codex require a plugin-qualified agent such as `wuwei:sentinel-quality`.
Every user and assistant turn must record the workspace root as its `cwd`,
and any `agent-setting` row must match the launch. This keeps a worktree's
project agent from supplying the gate prompt.
The `wuwei:` prefix only names a plugin, though. A same-user writer can enable a
plugin called `wuwei` from a directory marketplace in `~/.claude/settings.json`,
and Claude Code then resolves `wuwei:sentinel-quality` to that plugin's agent. This
needs the same write to `~/.claude` as the other same-user routes above.

Any root Codex session, including a companion builder, can launch a genuine
sentinel with its own brief and earn credit. As in #1371, the brief can omit
the review entirely. The hook records `plan.session` for any Bash output
starting with `plan pass recorded`, so `planner()` is weak evidence of who
launched the gate.

A multi-line command, or one the reader cannot parse, that names a door program is refused
whatever its shape. The text of an unreadable `sh -c` body inside a readable command meets only
that door-word rule; the leak scan does not read it. A shell (`sh`, `bash`, `zsh`, `dash`) with no
readable `-c` body reads text the guards never see: input piped or fed to it (`| sh`, a
here-string, `-s`, `< file`), a script path, or a `-c` after an option they do not read
(`bash -o pipefail -c`, `+e -c`, `-O extglob -c`, `--rcfile f -c`, `bash --command`). Such a
command is refused when its text names a door program; the fed text still meets no leak or
infrastructure check.

When a guard raises on a call, the hook refuses the call if it could pass a door: an edit (the tools
in `guards.DOORS`, or a Codex `apply_patch`), a Codex question to the owner, any MCP tool, or a Bash command naming a door program
or a network program (`gh`, `curl`, `wget`, `nc`, `ssh`, `scp`, `http`, `https`, the names in
`guards.NETWORK` read as a program, not inside a URL), with its quotes and backslashes removed. Any other call fails open and the error is recorded.

The name counts only when it is spelled out on the `allow = [...]` line of the file.
`wuwei config allow` does not add it and the hook refuses an edit that leaves such a line.
A program running as the owner can set the key. Each settings write still stops at the
owner's prompt or is refused. The key records a preference to be asked.

WUWEI sends [Claude Code](https://code.claude.com/docs/en/hooks#pretooluse-decision-control)
an `ask` for one REST settings write in `default`, `acceptEdits` or `auto`. The host must
require an explicit yes and deny unanswered prompts. In `auto`, it can also deny a flagged call.
WUWEI refuses in `plan`, `dontAsk`, `bypassPermissions`, absent or unknown modes,
seats, and with `owner-on-github`. [Codex](https://developers.openai.com/codex/hooks/) can
continue after an unsupported `ask`, so WUWEI refuses in every Codex mode.
Before asking, the hook refuses duplicate JSON keys, detected secrets and the workspace canary.
The prompt shows the whole parsed object in file order with ASCII escapes, or indicates an empty request.
Because `gh` reopens the file after approval, a writer can change the body between preview and transmission.

The Bash guards read a `gh api` call the way gh's flag parser does: the method in every spelling
(`-X PUT`, `-XPUT`, `--method=put`, and POST when a field or `--input` is given; an empty attached
value such as `-X=` or `--jq=` is a value, as in gh), the endpoint without a scheme and host in any
case, a leading `/` or a query and with gh's `{owner}/{repo}` filled from the origin remote, and
the fields, reading `-F key=@file` and the `--input` file. A REST pull request create meets the
create door and a REST merge or auto-merge meets the merge door. A REST write to `merges`,
`git/refs` or `contents/` is refused unless the write identifies the verified default branch
and GitHub can enforce its PR rule. Repository deletes and `gh api graphql` mutations that merge, open
a pull request, moves a ref, commits to a branch or changes protection are refused. A `gh api graphql`
query WUWEI cannot read is refused: `--input -`, `-F query=@-`, a missing or empty file, or an
`--input` or `-F query=@` file outside one plain `gh` call; an `--input` file WUWEI reads has its
whole text, JSON escapes decoded, checked for those mutations. Any REST write on
`repositories/<id>/...` is refused with the `repos/<owner>/<repo>` spelling to use. `gh pr merge`
reads `--admin` and `--auto` the way pflag does. WUWEI always refuses `--admin`. A CLI merge can defer only when a plain command names the PR by GitHub URL or names the repository with `-R` or `--repo`. The last
`--auto` wins, and `--auto` read as another flag's value (`-t --auto`) does not count. The GitHub MCP
tools `push_files`, `create_or_update_file` and `delete_file` are refused on the default branch or
with no branch, unless WUWEI can defer to GitHub. A draft pull request create passes before its gates (`--draft`, a JSON `draft: true`
from `-F`, or from an `--input` file read only when gh is the whole command, with no wrapper and
every word plain: letters, digits and `./=@:-`; the same plain-call rule now covers the graphql
`--input` file and the `-F query=@` file); the ready door holds the flip to ready and reviewer requests on a
draft until the gates pass at its head, reading the PR and `--repo` as gh's flag parser does. An
endpoint is read with percent-escapes decoded, empty and `.` segments dropped and a PR number from its
leading digits (`7abc`, ` 7`, `7.0` are PR 7, as GitHub reads them); a write through a
`..` segment is refused. Not read: a `GH_REPO` that fills gh's placeholders with another repository than the
origin remote, `--hostname`, and a gh alias.

The doors and what they leave to the code host are in section 6 of the
[design](docs/design.md); `bin/wuwei doctor` prints how strongly each door holds per repository.

## What a reviewer asks first

- Hooks: SessionStart, PreToolUse, PostToolUse, SubagentStop and Stop run `bin/wuwei hook`.
  PreToolUse answers with the harness's own deny or ask decision. They act only inside a
  `.wuwei/` workspace that holds `config.toml`; elsewhere they return at once, and a `.wuwei/`
  with no `config.toml` (a verdict a seat wrote relative to its cwd) is skipped on the way up. A
  `.wuwei/` they cannot search (mode 000) still counts, so its doors stay shut. From a linked git worktree they act in the
  workspace of its main checkout, never in a `.wuwei/` inside the worktree; when that checkout
  has none, in the workspace above the worktree. Only a `.git` file redirects, never one above
  the nearest repository or at or above a set-up workspace (one with `config.toml`). A door that cannot
  read its evidence stays shut; every other hook fails open and records why.
- Runtime: Python 3.11+ standard library only, at most 6,200 lines including one JavaScript forwarder.
- Integrity: a release ships `MANIFEST.sha256` signed with the key in `keys/`.
- Network: the plugin uses `gh` for code host reads and explicitly requested setup writes.
  Telemetry is local traces only.
- Credentials: the plugin stores none, and traces redact secret shapes.

## How to report

Use GitHub private vulnerability reporting: open the repository's Security tab and choose
"Report a vulnerability". Do not open a public issue, pull request or discussion.

Include the WUWEI version, your OS and Python version, the guard or command, the exact tool
input, the expected and actual exit code, and whether the bypass needs a cooperating agent,
an injected instruction or neither.

## What to expect

You get an acknowledgement and an assessment against the scope above. A confirmed issue is
fixed in a release with a published advisory, and the advisory credits you if you want it.
The project has one maintainer, so there is no fixed response time.
