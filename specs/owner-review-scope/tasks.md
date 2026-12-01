# Tasks: owner-review-scope

## Phase 1: Tests first

- [x] T001 [US1] [US2] [US3] tests/test_owner_review.py: carried, widened, Breaking yes, unmeasured (no arch, no security, no or unreadable Trust line), owner approval, latest verdict per PR, always-review, rule change on any path, parser and strict Trust
- [x] T002 [US1] Day report: a carried merge is its own line; other process gaps stay
- [x] T003 Run red: 18 failed, 8 passed

## Phase 2: Implementation

- [x] T004 `verdict.parse` reads `Trust:`; strict asks a security verdict for it; `FORMAT` shows it
- [x] T005 `evidence.owned` strips `always:`; `evidence.owner_due`; the owner gap and the carried process line in `gaps`
- [x] T006 `report.day` lists a carried merge with its gates
- [x] T007 charters/sentinel-security.md; docs/design.md and the site pages (the shared charters stay: sentinel-arch is at its word ceiling)
- [x] T008 `bin/wuwei agents build`, `setup.vendor('.')`
- [x] T009 The admin-merge owner case in tests/test_evidence.py uses an always-review entry, since clean gates now carry a plain owner path

## Phase 3: Guard standards

- [x] T010 Route differential on main and the head (specs/owner-review-scope/route_diff.py), corpus sha256 recorded, every moved route listed in the PR
- [x] T011 Mutants on both copies, one at a time: 16 applied, 16 killed
- [x] T012 Full suite green; runtime within 4,400 lines
