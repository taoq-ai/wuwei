# Implementation Plan: a tested reference box for plain Linux

**Branch**: `feat/box-reference` | **Spec**: [spec.md](spec.md)

## Summary

Move the launcher out of the reference page into `examples/box/box`, close what its first run left open and add the
image, the sample profile, the qualification command and the tests.

## Technical context

Python 3.11 standard library, rootless Podman 4.9.3, OpenCode v2.6.6, OpenRouter chat completions. Tests with pytest.
Tests that need a real box are skipped without Podman and `BOX_IMAGE`. The relay, `prepare` and lifetime tests run on
any Linux with openssl. macOS and Windows skip all three files.

## Constitution check

- I. Standard library only: yes, in `examples/` too.
- III. No new door, no config key.
- V. Test first: the box tests ran red against the launcher of the page.
- VI. No runtime line under `cli/`.

## Design

- **Lifecycle.** One rule for launcher, guardian and sweep, in the
  [reference page](../harness-adapters/podman.md#one-rule-for-the-life-of-a-job). The claim is `flock` on the job folder. The guardian takes
  it and sends the descriptor to the launcher over a socket pair. Child processes that can still add something inherit both, so
  the end of file on the socket means they are gone. Git runs in the guardian's process group, which gets a SIGTERM
  before the wait. One byte on the socket is the final step.
- **Client loss.** While git or the box runs, and once more before the final step, the launcher polls its own stdout
  for a gone reader and compares its parent.
- **Socket path.** The relay binds through a directory descriptor, so the jobs folder can have any length.
- **Relay.** One request at a time. A request passes `refusal`, then the policy is added. Text-only messages keep the
  box from naming a URL for the provider to fetch. A known set of message keys keeps out OpenRouter's
  per-message effort. Answers go through line by line, and a line with the key ends the answer.
- **Logs.** `--log-driver=none`: Podman's default copies the stream into the host's journal.
- **Qualification.** The candidate runs from a private folder with a link to the key. The live part also reads the
  running box through `podman exec` and looks for the key.

## Alternatives not taken

- A supervisor service per job: it needs installation as a unit and a second configuration.
- A generic provider policy: no second provider is asked for.
