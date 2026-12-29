# Running on OpenCode

On Linux you can plan and work in OpenCode with the doors active. Owner decisions
come through GitHub. Builders and reviewers run in a seat box on the same host.

## Install

1. Keep a full WUWEI checkout or unpack the full release in a stable location.
2. Outside OpenCode, run `/path/to/wuwei/bin/wuwei init --opencode` at the workspace root.
   It installs the forwarder in the OpenCode config folder, the project command in
   `.opencode/commands/` and skills in `.agents/skills/`.
3. Add `owner-on-github` to `allow` in `.wuwei/config.toml`. Set `WUWEI_OWNER` to
   your GitHub login. Keep that login for replies and reviews. Give the planner
   a separate GitHub App to post questions and open PRs. If discovery fails,
   set `WUWEI_BOT_LOGIN` to the App's actual login.
4. Start OpenCode at the workspace root and run `/wuwei-run`. Look for
   `OpenCode doors checked for this call` from `wuwei doctor`. Stop the pass
   if the hooks line is missing, failed or OFF.
5. Use `wuwei ask` for every owner decision. Local replies never count.

## Setup notes

After an upgrade, rerun `wuwei init --opencode` outside the session. The old
forwarder rejects replies that carry a stamp.

Planning works without a seat box. For builders and reviewers, install
[the example box](https://github.com/taoq-ai/wuwei/blob/main/examples/box/README.md) in a folder of
its own (it holds `box`, `profile.json` and `qualified.json`) and set `WUWEI_BOX` to that folder's
absolute path. Check the `seat box` line in `wuwei doctor`. If a part is missing or stale, rerun
`qualify.py` on the host.

## Run a builder or reviewer

Put the brief in a private file under `.wuwei/briefs/ID` (mode 600). It may contain up to
1,000,000 bytes. Run the start command at the workspace root with a full commit SHA.

```text
wuwei seat opencode --role R --item I --repo O/N --ref BRANCH --head SHA --model M --effort E --brief ID
wuwei seat join JOB
```

Start prints the job ID and returns. The worker has 30 minutes and keeps
running if the shell goes away. Recover a lost ID from `data.agent` on
`seat.admitted` in the workspace ledger.

Run join separately in the foreground in the same root session. A running
job exits nonzero and can be polled again. Retry a GitHub outage or busy
plan lock with the same ID. Join checks the target, assignment and staged
bytes before creating the job's `claim` file. Only the call that creates
that file can release the result. If it stops before recording the claim,
the file still consumes the job. A busy ledger delays the release.
Check the ledger before starting fresh if the output was lost.

Success prints one line with workspace-relative paths. For a reviewer it is
`JOB VERDICT`. The verdict is the report. For a builder it is
`JOB BUNDLE REPORT`. Open the last path to read the masked report.
Join copies the checked report beside the bundle in `released/`.
Exit zero means released and never means PASS. Read the verdict. For a
builder, use the bundle path and the SHA-256 from `seat.released` with
[the importer](https://github.com/taoq-ai/wuwei/blob/main/examples/box/import_bundle.py).
Neither release depends on the shell completion callback.

OpenCode provides planner orientation at start and after compaction.
A successful `wuwei plan pass` identifies the planner by its own ledger
entry, even if you redirect the output. When a root planner goes idle,
WUWEI reminds it once about its open work. A reminder repeats only when
the work changes. A running job, a child session, an interrupted or
uncertain idle, or a missing workspace produces no message and no record
of a send. Read reports from the paths that join prints.

Two live forwarders for one session can each send once. Two planners
that reach day end together can each get the notice. A crash between
sending and recording can cause one repeat. If sending throws, that
forwarder skips the same reminder for the rest of the day. After seven
quiet days, the same work can prompt one more reminder.

Run each WUWEI command alone in the foreground. If the command is missing or
OFF, ask the session to run the installed doctor directly. Check `/plugins`
and rerun `/wuwei-run`. [Design section 8](https://github.com/taoq-ai/wuwei/blob/main/docs/design.md#8-hooks)
explains the checks. Direct shell commands can run unchecked without the
plugin. `wuwei sync` still imports approvals recorded by another clone.
