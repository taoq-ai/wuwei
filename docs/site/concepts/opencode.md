# Running on OpenCode

On Linux, run `wuwei init --opencode` outside the session. Start OpenCode at the
workspace root and run `/wuwei-run`. Look for `OpenCode doors checked for this call`
from `wuwei doctor`.

After an upgrade, rerun `wuwei init --opencode` outside the session. The old
forwarder rejects replies that carry a stamp.

Set `WUWEI_BOX` to the absolute installation folder. Check the separate
`seat box` line in `wuwei doctor`. If missing or stale, check the named part
and rerun `qualify.py` on the host. Briefs may contain up to 1,000,000 bytes.
Put the brief in a private file under `.wuwei/briefs/ID` (mode 600).
Run the start command at the workspace root with a full commit SHA.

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

OpenCode provides planner orientation at start and after compaction. It has
no idle reminder yet. Read reports from the paths that join prints.

Run each WUWEI command alone in the foreground. If the command is missing or
OFF, ask the session to run the installed doctor directly. Check `/plugins`
and rerun `/wuwei-run`. [Design section 8](https://github.com/taoq-ai/wuwei/blob/main/docs/design.md#8-hooks)
explains the checks. Direct shell commands can run unchecked without the
plugin. `wuwei sync` still imports approvals recorded by another clone.

Use `wuwei ask` for every owner decision. Enable `owner-on-github` in `allow`
and set `WUWEI_OWNER`. Keep the owner's login for replies and reviews. Give
the planner a separate GitHub App to post questions and open PRs. If discovery
fails, set `WUWEI_BOT_LOGIN` to the App's actual login. Local replies never count.
