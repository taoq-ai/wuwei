# Running on OpenCode

On Linux, run `wuwei init --opencode` outside the session. Start OpenCode at the
workspace root and run `/wuwei-run`. Look for `OpenCode doors checked for this call`
from `wuwei doctor`.

Run each WUWEI command alone in the foreground. Each check lasts five seconds
for entry and queued answers. If you see `WUWEI doors are OFF`, reads and
planning still work. Init, auto-approval, answer intake and shepherd merges
stop. Check `/plugins` and rerun `/wuwei-run`. Direct shell commands can run
unchecked while the plugin is missing.

Use `wuwei ask` for every owner decision. Enable `owner-on-github` in `allow`
and set `WUWEI_OWNER`. Keep the owner's login for replies and reviews. Give
the planner a separate GitHub App to post questions and open PRs. If discovery
fails, set `WUWEI_BOT_LOGIN` to the App's actual login. Local replies never count.
