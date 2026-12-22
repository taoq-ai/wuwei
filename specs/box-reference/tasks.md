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

The live qualification run is not a task of this change: it needs the owner's key. It stays open in the
[release checks](../harness-adapters/tasks.md#live-provider-and-full-item).
