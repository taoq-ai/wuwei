# Free runtime lines

Baseline e17432d has 5,594 lines and a longest line of 334 characters.
The ceiling is 5,504, at least 90 lines fewer. The first estimate of 350 lines (5,244) did not hold up:
the reductions below are what can go without changing a decision.
Keep each reduction only if the original suite passes and the reason for each check remains clear.

1. Share duplicate JSON key rejection and the existing result validator across readers. Estimate 15 lines.
   Keep the error arguments and numeric policies of each decoder. Check offline review, API and result tests.
2. Use standard exception suppression for handlers that already do nothing. Estimate 16 lines.
   Preserve exception classes and try boundaries. Check the suite, routes and malformed payloads.
3. Reuse validation for transcript and command inputs. Estimate 30 lines.
   Keep comparisons in order, short circuiting and messages intact. Compare recorded and altered payloads and CLI tests.
4. Look for repeated ledger selection and report construction. Estimate 15 lines.
   Keep read timing, ordering and missing-field behavior. Check the board and ledger tests and compare rows and output.

Do not combine shell scans with different stopping rules or substitute one host's proof for another.
Compare full guard responses on seeded commands and recorded routes. Measure hook latency on both trees,
including long repeated inputs and a 20,000-row ledger. Count runtime files again after refreshing the plugin.

# Implementation Plan: the manifest signing code moves out of the runtime into the release script

**Branch**: `claude/free-lines` | **Spec**: `specs/free-lines/spec.md`

## Summary

Move the body of `cli/wuwei/integrity.py` into `scripts/build-release.py`, delete the module,
re-vendor `.claude/`, and add `tests/test_release.py` that builds and signs a release.

## Technical Context

Python 3.11 stdlib, pytest, `ssh-keygen` for signing. The runtime is at 2,999 of 3,000 lines.

## Constitution Check

- I. Stdlib only: yes; the script imports only the standard library.
- II. Evidence over steps: the test verifies the signed archive itself.
- III. An auditor: no new door.
- V. Test first: the new tests ran red (the module still existed; the script had no `inventory`).
- VI. Budgets: runtime falls from 2,999 to 2,939; no config key.

## Design

- `scripts/build-release.py`: the constants `KEY`, `MANIFEST`, `EXCLUDED`, `NAMESPACE` and the four
  functions, copied verbatim, then `build()` calling them directly. The `sys.path` insert and the
  `from wuwei import integrity` line go. `measure(plugin)` takes the stage explicitly.
- `tests/test_release.py`: loads the script with `importlib`. A fixture copies the shipped tree to
  a temporary root with a throwaway public key in `keys/`, sets the script's `ROOT`, and builds.
  Tests: verify the archive's manifest with `ssh-keygen -Y verify` and compare it with the shipped
  files; tamper `README.md` and expect `changed: README.md`; a symlink raises; no runtime module is
  or imports integrity.
- `.claude/`: rewritten by `setup.vendor('.')`.

## Rollback

Revert the commit. The workflow reads only `scripts/build-release.py`, and the old script imports
the restored module.
