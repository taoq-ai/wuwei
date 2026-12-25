# Hook reads

Promise: installing the hooks gives a sandboxed session no more reach than it had without them.

A hook runs with the user's rights and reads a checkout the session can write. It takes that checkout's Git settings and workspace files as data.

- When a session starts, calls a tool or stops, no program named by the checkout's settings starts.
- The user's own global Git settings still apply to the automatic sync: credentials, SSH command, identity and hooks.
- The automatic sync talks to origin over HTTPS, SSH or the git protocol. A user who keeps origin in a folder sets `GIT_ALLOW_PROTOCOL` for the hook.
- `wuwei sync`, run by hand, works in the checkout with the checkout's settings.
- Every door gives the same decision and the same reason.
