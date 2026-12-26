# Hook reads

Promise: installing the hooks gives a sandboxed session no more reach than it had without them.

A hook runs with the user's rights and reads a checkout the session can write. It takes that checkout's Git settings and workspace files as data.

- When a session starts, calls a tool or stops, no program named by the checkout's settings starts.
- The user's own global Git settings still apply to the automatic sync: credentials, SSH command, identity, hooks and protocol policy. Settings under an `includeIf "gitdir:..."` that matches the checkout do not.
- The automatic sync talks to origin over HTTPS, HTTP, SSH or the git protocol, where the user's policy allows it. A user who keeps origin in a folder sets `GIT_ALLOW_PROTOCOL` for the hook, which also lets that folder's own receive hooks run. An address means the same as in the checkout. One that cannot be carried over exactly, such as an address with a newline, stops the sync with a message.
- `wuwei sync`, run by hand, works in the checkout with the checkout's settings.
- Every door gives the same decision and the same reason, with one exception. A push whose history git cannot read, history missing on this machine included, is refused with one fixed reason that also says to fetch missing commits first.
