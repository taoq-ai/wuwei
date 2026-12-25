# Running on OpenCode

On Linux, run `wuwei init --opencode` outside the session. Start OpenCode at the
workspace root and run `/wuwei-run`. Look for `OpenCode doors checked for this call`
from `wuwei doctor`.

After an upgrade, rerun `wuwei init --opencode` outside the session. The old
forwarder rejects replies that carry a stamp.

Set `WUWEI_BOX` to the absolute installation folder. Check the separate
`seat box` line in `wuwei doctor`. If missing or stale, check the named part
and rerun `qualify.py` on the host. Briefs may contain up to 1,000,000 bytes.
This version records admission only.
A pending reservation expires after four hours. No worker runs yet.

Run each WUWEI command alone in the foreground. If the command is missing or
OFF, ask the session to run the installed doctor directly. Check `/plugins`
and rerun `/wuwei-run`. [Design section 8](https://github.com/taoq-ai/wuwei/blob/main/docs/design.md#8-hooks)
explains the checks. Direct shell commands can run unchecked without the
plugin. `wuwei sync` still imports approvals recorded by another clone.

Use `wuwei ask` for every owner decision. Enable `owner-on-github` in `allow`
and set `WUWEI_OWNER`. Keep the owner's login for replies and reviews. Give
the planner a separate GitHub App to post questions and open PRs. If discovery
fails, set `WUWEI_BOT_LOGIN` to the App's actual login. Local replies never count.
