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

- **Lifecycle.** One rule for launcher, worker and sweep, in the
  [reference page](../harness-adapters/podman.md#one-rule-for-the-life-of-a-job). The claim is a lock on one byte of
  `<jobs>/.lock`, chosen by the job's name and owned by the open file. The launcher takes it before the folder exists,
  reads the prepared job under it for a run, and then forks the worker in a session of its own. Both hold the claim and
  nothing is handed over. The worker does the work and is the parent of every child. Its last look at one `poll` set
  is the commit.
- **Signals and client loss.** A signal writes one byte to a pipe and nothing else. The same `poll` call sees that
  pipe, the reader of stdout, the client and the launcher, between any two steps and as the commit. No handler raises.
  The relay's thread starts with the signals blocked, so each one goes to the thread that looks.
- **Children.** One path for every child: git, each engine call and the two tools that remove the folder. A wrapper
  leads the child's process group and holds the claim. It passes SIGTERM on and kills the group five seconds later or
  at the deadline, whichever is first. It never ends by itself: it reports the exit code of its command and waits, and
  its parent kills the whole group. The kernel sends it a SIGTERM when its parent is lost, and then it kills the group
  itself. The folder goes by `find` with one `chmod` for each closed folder and `rm -rf`, not by `chmod -R`.
- **Socket path.** The relay binds through a directory descriptor, so the jobs folder can have any length.
- **Relay.** One request at a time. A request passes `refusal`, then the policy is added. Text-only messages keep the
  box from naming a URL for the provider to fetch. A known set of message keys keeps out OpenRouter's
  per-message effort. Answers go through line by line, and a line with the key ends the answer.
- **Logs.** `--log-driver=none`: Podman's default copies the stream into the host's journal.
- **Qualification.** The candidate runs from a private folder with a link to the key. The live part also reads the
  running box through `podman exec` and looks for the key.

Test B1d with the scripted key endpoint and substitute only the seats for the paired fixture.
Run the real local Git bundle checks and offline probe. Keep the existing live release check.

## Alternatives not taken

- A supervisor service per job: it needs installation as a unit and a second configuration.
- A generic provider policy: no second provider is asked for.
