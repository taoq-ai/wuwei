# Running on OpenCode

On Linux you can plan and work in OpenCode with the doors active. Owner decisions
come through GitHub. A builder or reviewer request records a reservation only.
No worker runs yet.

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

Planning works without a seat box. To try a seat request, install
[the example box](https://github.com/taoq-ai/wuwei/blob/main/examples/box/README.md) in a folder of
its own (it holds `box`, `profile.json` and `qualified.json`) and set `WUWEI_BOX` to that folder's
absolute path. Check the `seat box` line in `wuwei doctor`. If a part is missing or stale, rerun
`qualify.py` on the host. Briefs may contain up to 1,000,000 bytes.
A pending reservation expires after four hours.

Run each WUWEI command alone in the foreground. If the command is missing or
OFF, ask the session to run the installed doctor directly. Check `/plugins`
and rerun `/wuwei-run`. [Design section 8](https://github.com/taoq-ai/wuwei/blob/main/docs/design.md#8-hooks)
explains the checks. Direct shell commands can run unchecked without the
plugin. `wuwei sync` still imports approvals recorded by another clone.
