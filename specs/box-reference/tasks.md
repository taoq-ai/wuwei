# Tasks: a tested reference box for plain Linux

- [x] T001 [B1a] Tests for `prepare`: two repositories with one head, refusals, no trace of the host (tests/test_box.py)
- [x] T002 [B1a] Containerfile with pinned base and harness digests, sample profile, `prepare`
- [x] T003 [B1b] Record a client request through the relay (tests/fixtures/box/request.json)
- [x] T004 [B1b] Tests for the relay: recorded request, refusals, key, redirects, digest, route (tests/test_relay.py)
- [x] T005 [B1b] The relay with message checks, key check and route record
- [x] T006 [B1c] Isolation tests with controls in a real box (tests/test_box.py)
- [x] T007 [B1c] Lifetime tests in every phase on a stand-in engine and on Podman (tests/test_box.py)
- [x] T008 [B1c] Guardian, client watch, `sweep`, no container log
- [x] T009 [B1d] Qualification command and its tests against the scripted provider (tests/test_provider.py)
- [x] T010 [B1d] Provider policy checked against the OpenRouter documentation, pages linked in the README
- [x] T011 The reference page links the files and drops its copy of the code
- [x] T012 [B1c] One lifecycle rule: claim by lock, one final step, removal of any tree, sweep through the same claim
- [x] T013 [B1b] No digest for an answer with several choices, one route line per answer
- [x] T014 [B1d] Qualification: a suite that nothing inherited can narrow, complete scans, a route per answer
- [x] T015 [B1c] One process shape for that rule, in place of the guardian: a claim by name, a worker that does the work, one look as the commit, deadlines on children, removal by a walk of its own
- [x] T016 [B1c] One bounded path for every child, the prepared job read under the claim, the folder removed by find and rm, the documented last chunk of a stream
- [x] T017 [B1d] Check both spend amounts and match the full gate answer in tests/test_provider.py and qualify.py.

The live qualification run is not a task of this change: it needs the owner's key. It stays open in the
[release checks](../harness-adapters/tasks.md#live-provider-and-full-item).
