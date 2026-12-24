# 0004. Use descriptor 3 for the shadow review reply

Date: 2026-12-23
Status: accepted for trial

## Context

The caller supplies a snapshot and needs the review method and schema before
it can obtain a reply. WUWEI must judge that reply against the same snapshot.

| Option | Benefit | Cost |
|---|---|---|
| Inherit an open descriptor | A pipe carries a live reply in one call. A file works for replay. | The caller must pass descriptor 3 and close the writer. |
| Take a reply file path | A Windows caller can pass a path. | The caller must manage the file and signal when a live reply is complete. |
| Make separate request and judgment calls | Both calls can use standard input and output on all platforms. | The caller must retain and resubmit the same snapshot for judgment. |

Measured on Linux in `tests/test_review.py`, `test_descriptor_three` approved
a 1 MiB reply and held on closed and write-only descriptors.
Reading `review.shadow` shows that Windows gets a hold before the request.
`test_windows_one_line` simulates that branch. Neither native Windows nor
macOS was tested. The other options are design comparisons only.

## Decision

Keep one process for the trial so it can retain the snapshot and accept a live
reply without a temporary file. After reading the snapshot on stdin, WUWEI
flushes one JSON request line to stdout. The caller sends the reply through
descriptor 3 and closes the writer. WUWEI prints the result on stdout.

## Consequences

The caller owns the deadline. An open writer can leave the command waiting.
Revisit a file argument if Windows callers need to run reviews.
The transport and JSON shapes may change during the trial. A replacement must
still check the reply against the supplied head, explain failures with a hold,
prevent approval on open medium or higher leads and show every gap separately
from the opinion. Only a gap-free approval is eligible. Review stays offline
and cannot vote, merge or change a gate.
