# Feature Specification: a tested reference box for plain Linux

**Feature branch**: `feat/box-reference`
**Item**: OC-BOX-REFERENCE, tier full, goal G-22
**Input**: rows B1a to B1d of the [harness adapter tasks](../harness-adapters/tasks.md#host-installation) and the
[host command contract](../harness-adapters/contracts/harness-adapter.md#host-command).

## The promise in my words

`examples/box/` holds a launcher that a host can copy at a pinned revision: it prepares a job, runs one seat in a
rootless Podman box, relays its model calls to one OpenRouter route and removes everything afterwards. Its tests live
in `tests/`. A qualification command runs those tests and then one real builder and one real gate, and writes
`qualified.json` only when all of that passes. None of it is WUWEI runtime.

The acceptance scenarios, restated:

1. Two repositories hold the same head commit. Starting from an empty jobs folder, both jobs are prepared and both
   boxes run at the same time. Each one reads only its own source, base, brief, config and data.
2. From inside a running box, the network, host files, credentials, the neighbouring job and any model route but the
   pinned one are out of reach. For each there is a control that shows the same probe works where it should.
3. The launcher gets SIGTERM, SIGHUP or SIGKILL, or its client disappears, while it prepares, creates, waits, runs or
   finishes. No box, relay process, socket or job folder is left. When the launcher and its worker are lost together,
   `box sweep` removes the rest on the first hourly turn that finds the folder untouched for an hour, so after up to
   about two hours.
4. With a spend-capped OpenRouter key the qualification command completes one builder and one gate, finds the key in
   no output and no file of the box, and writes the file. This one waits for the owner's key.

## How this fails

1. The launcher is killed while Podman still creates the container, so the container appears after the cleanup. The
   worker ends the engine call and kills its whole process group, and the folder goes last.
2. The model provider changes its request or answer format, and every call gets 403 or the final digest is missing.
   Both end the run without a verdict. The recorded client request in `tests/fixtures/box/` shows which side moved.
3. The account's own settings weaken the policy: Safety Retention, default plugins, logging. The relay cannot see
   them. The README lists them, and qualification checks what the public endpoint list shows.

## Clarifications

### B1d qualification evidence

A malformed limit can look like a cap, an exhausted key can pass a truth check, and a failing gate
can quote the requested PASS line. Require positive finite numbers for both amounts and the exact
two-line gate answer, allowing a final newline.

| Search in examples/box/qualify.py | Place | Next action |
|---|---|---|
| `limit_remaining` | route | Check both amounts before any model request |
| `Verdict: PASS` | GATE and live | Compare the whole answer with the requested verdict and computed probe |
| `qualified.json` | main | Remove stale evidence first and publish only after live returns |

### Session 2026-12-22

- Q: What stays after a clean end? A: the job folder, because the planner collects `final` and the bundle from it.
  After any other end nothing stays.
- Q: Which provider? A: OpenRouter only. The policy check and the qualification use its fields and routes.
- Q: What if the launcher and its worker die together? A: `box sweep` removes what is left once nothing has touched the
  folder for an hour. It runs from an hourly timer and at boot.
- Q: May a scripted run qualify a host? A: never. The endpoint must be openrouter.ai, with the system certificates.

## Requirements

- FR-001 `prepare` stages one private job from explicit arguments and refuses reused IDs, links, special files, other
  configs, a source without the head and a base outside its history.
- FR-002 A box gets no network, no host file beyond its own job, no credential and no added mount, and runs without
  capabilities on a read-only root within fixed limits.
- FR-003 The relay sends only requests that match the pinned model, effort, fields, tools and text messages, adds the
  policy last, keeps the key and records the digest of the last complete answer for the host.
- FR-004 A process removes only a job it claimed. A claimed job is removed with its box and relay unless it reaches
  its commit, and only then does the launcher exit 0. The full rule is in the
  [reference page](../harness-adapters/podman.md#one-rule-for-the-life-of-a-job).
- FR-005 The profile pins the image by digest and one provider without fallback, retention or training.
- FR-006 `qualify.py` writes `qualified.json` only after all tests ran and passed, the route checks, one live builder
  and one live gate pass.

## Assumptions

- `examples/` is not runtime and does not count toward the line cap, since WUWEI only calls it through `WUWEI_BOX`.
  The arch gate can overturn this.
- The tests sit in `tests/`, where the tasks name them. A host therefore qualifies from a checkout, not from a copied
  folder. Overturn if a host cannot keep a checkout.
- The sample names two current open models on one provider. The owner picks the real ones at qualification.

Rollback: revert the commit. No installation uses it before a host qualifies.
