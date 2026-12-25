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
job exits nonzero and can be polled again. Success prints the ID and a
SHA-256 digest. The hook checks that one receipt against the saved call
and current assignment. Look for `attest` for a gate or `seat.released`
for a builder. Only then pass `.wuwei/cache/seat-JOB/released/work.bundle`
and the digest to [the importer](https://github.com/taoq-ai/wuwei/blob/main/examples/box/import_bundle.py).
A failed job, lost completion callback or expired four-hour reservation
requires a fresh start. A receipt alone grants no credit.

OpenCode restores planner context after compaction. A root planner can
receive one idle continuation per session, including across resumes.

Run each WUWEI command alone in the foreground. If the command is missing or
OFF, ask the session to run the installed doctor directly. Check `/plugins`
and rerun `/wuwei-run`. [Design section 8](https://github.com/taoq-ai/wuwei/blob/main/docs/design.md#8-hooks)
explains the checks. Direct shell commands can run unchecked without the
plugin. `wuwei sync` still imports approvals recorded by another clone.

Use `wuwei ask` for every owner decision. Enable `owner-on-github` in `allow`
and set `WUWEI_OWNER`. Keep the owner's login for replies and reviews. Give
the planner a separate GitHub App to post questions and open PRs. If discovery
fails, set `WUWEI_BOT_LOGIN` to the App's actual login. Local replies never count.
