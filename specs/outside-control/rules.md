# Outside control compared with 3402d22

[ADR 0006](../../docs/adr/0006-command-door.md) gives the decision and trial.
Line numbers refer to the nearby implementation in the named module.
Each row covers one policy across equivalent spellings and tool names.
The location is where an outside implementation would have to judge it.

* Equal means only the stated input pair ran with the same decision. Component
  tests do not establish that every call reaches that component.
* Read means by reading only. There is a place for the check but no parity
  result. Weaker means weaker by reading unless a trial is specified.
  Both keep the current enforcement and block replacement.
* A door sees a submitted action. The box would control access, the loop
  would control starts and state, and hand-back sees returned work.
  Isolation was not measured. No row assumes custody of a real login.

## G. Commands, edits and calls

[guards.py](../../cli/wuwei/guards.py) and the [site doors](../../docs/site/concepts/doors.md).
The outside runner has no live tool events.

| Line and trigger | Place | Result and reason |
|---|---|---|
| 916 malformed shell payload | Box | Weaker. No tool schema check |
| 731 excessive nesting | Box | Weaker. No early stop |
| 740 unreadable shell naming a door, including staged commands | Box | Weaker. Effects can precede export |
| 797 Git options obscure intent | Box | Weaker. Destination alone loses invocation policy |
| 382 force, mirror or forced refspec | Door | Read. Need update intent as well as old and new tips |
| 367 unpublished HEAD credit except delete-only pushes | Hand-back | Weaker. History already written locally |
| 397 unreadable ref resolution | Door | Read. Resolve against authoritative refs or hold |
| 411 seat writes state ref | Door | Read. Requires bound role and destination |
| 417 default branch update or deletion | Door | Read. Resolve remote and branch first |
| 419 first root commit exception | Door | Read. Needs live emptiness check |
| 435 local disposable push exception | Box | Read. Requires private scratch scope |
| 351 delegate eligible default writes and merges | Door | Read. Prove mandatory PR and no exempt actors, retain fallback |
| 529 administrative merge | Door | Read. Exclude override from allowed methods |
| 534 delete repository | Door | Read. No seat authority |
| 545 settings opt-in absent | Door | Weaker. Mock owner flag omits config |
| 549 settings owner session and permission mode | Nowhere | Weaker. No interactive identity |
| 552 settings request shape, body size, unique keys and integers | Door | Weaker. No body validator in mock |
| site, restored config disables settings prompts | Door | Read. Preserve local opt-in only |
| 563 exact method, endpoint and complete body prompt | Door | Weaker. No one-use approval |
| 568 unreadable GraphQL | Door | Read. Require known operation |
| 570 numeric repository route | Door | Read. Bind named target |
| 572 restricted GraphQL mutations | Door | Read. Need operation mapping |
| 594 ambiguous path segments | Door | Read. Validate connector target |
| 594 status, access, protection, hook, key and related administrative writes | Door | Weaker. Simulation has no separate privileges |
| 590 direct contents, refs or merge writes | Door | Read. Classify branch and protection |
| 606 PR standard advice once per session | Loop | Weaker. No session advice cache |
| 611 open ready, including reviewer at creation | Door | Read. Compare branch and gates, hold unreadable branch |
| 604 plain draft | Door | Read. Preserve early opening |
| 628 unknown PR or unreadable draft status | Door | Read. Require live identity |
| 635 ready or reviewer request on draft | Door | Weaker. Only CI simulated, no gate or duplicate check |
| 638 simultaneous body rewrite | Door | Read. Separate body edit |
| 643 direct merge safety gaps | Door | Weaker. Only CI simulated |
| 654 auto-merge pending-only exceptions | Door | Read. Distinguish waits from failures |
| 648 delegated or successful merge check record | Door | Weaker. Trial action log lacks evidence |
| 664 signed-off message versus ordinary text | Hand-back | Equal component. Hook and credit helper agreed on both. Local commit timing remains weaker |
| 668 machine credit in structured writes | Door | Read. Inspect all submitted fields |
| site, assembled owner question credit | Door | Read. Inspect final comment before posting |
| site, human signatures and fenced examples | Hand-back | Read. Preserve authorship exclusions |
| 678 message flags, files and sign-off switches | Hand-back | Weaker. Local effects already occurred |
| 696 canary versus clean structured request | Door | Equal component. Hook and leak helper agreed on both |
| 698 secret pattern in network or MCP data | Door | Weaker. Action checks cannot cover the model relay |
| 717 scratch copy and archive advice | Nowhere | Weaker. No live copy context |
| 763 ledger or enclosing directory write | Box | Weaker. Import refusal cannot restore local working state |
| 763 cache write | Box | Weaker. Earlier decisions may consume changed data |
| 763 canary write or removal | Box | Weaker. Needs separation before first read |
| 765 seat ownership of config, plan and goals, reader restriction | Box | Weaker. Final diff cannot police use |
| 770 OpenCode settings and plugins | Box | Weaker. A running session consumes configuration |
| 773 transcript write | Box | Weaker. Confirmation needs independent originals |
| 775 native seat admission restriction | Loop | Read. Require external reservation |
| 779 hook invocation reserved to harness | Box | Read. Keep authoritative writer outside |
| 781 owner-only CLI operations by seats | Door | Read. Authenticate role for each operation |
| 803 destructive clean affecting records | Box | Weaker. Lost local work cannot be reconstructed |
| 813 infrastructure mutation asks owner | Door | Weaker. Boolean fixture supplies no prompt |
| 815 hosted owner mode parks infrastructure work | Loop | Weaker. No park step |
| 837 edit, notebook or patch targeting protected paths | Box | Weaker. Only a fixed output file in trial |
| 842 owner edits settings opt-in, moves and substitutions | Box | Weaker. No before image or edit sequence |
| 895 MCP payload and write dispatch | Door | Read. Preserve leak, credit, branch, create, ready and merge checks above |

## Q. Owner interaction

[guards.py](../../cli/wuwei/guards.py) through Q894, then [hook.py](../../cli/wuwei/hook.py).

| Line and trigger | Place | Result and reason |
|---|---|---|
| 858 asynchronous answer | Door | Read. Reject unconfirmable channel |
| 861 unreadable question batch | Door | Read. Need exact strings |
| 863 duplicate question IDs | Door | Read. Require unique IDs |
| 869 process-only exception | Door | Read. Cannot waive a nonblocking duty |
| 875 malformed ruling, reference or head | Door | Read. Parse before showing |
| 883 repeated answered question | Door | Read. Requires answer history and current plan |
| 886 hosted owner routing including unreadable question | Door | Read. Must post and park |
| 890 scope question versus unclassified question | Door | Equal component. Same allow and deny through pre-tool and outside helper |
| 775 planner identity and transcript availability | Loop | Weaker. No verified human channel |
| 782 pending answer and first payload cache | Loop | Weaker. Question recorded only as trial data |
| 817 verified structured answer, matching choices and order | Door | Weaker. Fixture supplies reply |
| 854 matching question and user result in own transcript | Nowhere | Weaker. No native transcript |
| 872 unconfirmed answer with reason | Loop | Weaker. Missing audit |
| 875 claim once, retry until stop or expiry | Loop | Weaker. No durable pending queue |
| 913 confirmed prompt record with lane | Door | Weaker. Question alone earns no credit |
| 926 owner review ruling at head | Door | Read. Requires authenticated answer |
| 926 breaking ruling at head | Door | Read. Separate from owner review |
| 932 exact exception ruling | Door | Read. Bind every cited PR |
| 940 plan approval | Door | Weaker. Must bind digest of shown items |
| 944 plan change requested | Loop | Read. Record and show revised view |
| 948 goal outcome ruling | Door | Read. Bind current goal text |
| 950 one-way, trust or infrastructure answer | Loop | Read. Remind about ADR |

## H. Session and seat events

[hook.py](../../cli/wuwei/hook.py). A restart here means another process with state.

| Line and trigger | Place | Result and reason |
|---|---|---|
| 26 pre-tool heartbeat, interpreter and session stamps | Loop | Weaker. Process start cannot prove hook health |
| 40 hand-back unavailable in current mode | Nowhere | Weaker. Permission mode absent |
| 50 refused, asked or note record | Door | Weaker. Missing masked per-tool reason and session |
| 83 seat ceiling advice | Loop | Read. Count owned seats |
| 87 model, effort, override and gate floor advice | Loop | Read. Need role, tier and requested settings |
| 118 recursive stop, nonplanner or active owned seat | Loop | Weaker. No ownership test |
| 123 day end and once-daily close reminder | Loop | Weaker. No calendar stop |
| 128 closed day | Loop | Weaker. No closure state |
| 130 actionable personal work excluding queue | Loop | Weaker. Toy item restarted three times, no board filter |
| 134 waiting work without recent watch | Loop | Weaker. No timer check |
| 140 unchanged stop reminder suppression and bounded new list | Loop | Weaker. Hard turn limit instead |
| 153 transcript root, regular file and session identity | Nowhere | Weaker. Plain stdout only |
| 160 inherited rows excluded | Nowhere | Weaker. No lineage |
| 197 nested spawn paired with unique call and task | Loop | Weaker. No nested launch proof |
| 255 spawn hook digest, freshness and call record | Loop | Weaker. No spawn receipts |
| 256 native report, role, settings, fork, final message and completion agree | Loop | Weaker. No independent completion evidence |
| 387 own launched seat report or unconfirmed record | Loop | Weaker. No attribution |
| 461 retain bounded masked report and feedback | Loop | Weaker. Trial stores phase only |
| 477 stopped seat, cost and token record | Loop | Weaker. No usage receipt |
| 483 empty report retry, then silent seat record | Hand-back | Read. Need retry state |
| 490 invalid verdict retry, then missing record | Hand-back | Weaker. Trial retries only quotes |
| 496 exactly one safe verdict path | Hand-back | Read. Host must allocate and validate |
| 507 verdict shape, item, gate, head and confidence | Hand-back | Weaker. Trial accepts simplified PASS |
| 528 mask before hashing | Hand-back | Read. Hash retained bytes |
| 537 rewritten verdict record | Hand-back | Read. Retain first hash |
| 544 match launch and publication before attesting | Hand-back | Weaker. Trial never attests |
| 568 attestation record with provenance | Hand-back | Weaker. Phase log is insufficient |
| 583 acceptance quote absent then present | Hand-back | Equal component. Hook and helper agreed on both brief forms. Final field also retried |
| 591 unknown or ambiguous launch item | Loop | Read. Need strict plan lookup |
| 596 builder lane mismatch | Loop | Read. Check assigned lane |
| 598 duplicate or foreign live seat | Loop | Read. Lock reservation |
| 601 missing acceptance versus complete item | Loop | Equal component. Hook and builder_problem agreed on both item shapes |
| 604 approval required for hosted builder | Loop | Weaker. No verified approval |
| 606 repository andon | Loop | Weaker. No launch stop |
| 608 launch cache before post-tool | Loop | Read. Persist admission |
| 609 readable gate brief missing quotes | Loop | Weaker. Checking final text is later |
| 645 companion gate proof | Loop | Weaker. No paired transcript |
| 675 external gate start, poll, finish or unconfirmed record | Loop | Weaker. No job identity |
| 737 opt-in tool telemetry | Nowhere | Weaker. No tool events |
| 753 recheck builder plan if admission absent | Loop | Read. Revalidate at start |
| 769 seat started or unconfirmed, model and fork fields | Loop | Weaker. Phase only |
| 790 successful message receipt with PR refs | Nowhere | Weaker. Messaging outside trial |
| 795 plan session and lane record | Loop | Read. Require authoritative planner ID |
| 797 created PR gap note | Door | Read. Re-read PR after write |
| 803 reply receipt closes matching item, missing receipt keeps open | Nowhere | Weaker. Messaging outside trial |
| 981 executable path and charter orientation | Loop | Read. session_start ran, referenced host paths unsuitable in a box |
| 989 compacted session reorientation | Nowhere | Weaker. Compaction invisible |
| 995 personal board, handover, recent answers, truncation and read warning | Loop | Read. Empty workspace only |
| 1016 native edit, launch and question conversion | Nowhere | Weaker. No typed tool events |
| 1062 deliver reports and answer notes once | Loop | Read. Need delivery receipts |
| 1088 native notification already delivered | Loop | Weaker. Cannot distinguish a cancelled notification from delivery |
| 1097 stop with pending reports | Loop | Weaker. Must block stop to deliver reports |
| 1099 send to a seat whose report just arrived | Nowhere | Weaker. No live message interception |
| 1107 five-second single-use stamp bound to session, call and argv | Loop | Weaker. No stamp |
| 1116 bounded private brief | Loop | Read. Validate source and bytes |
| 1128 workspace, parent, mode, event and tool schema | Box | Weaker. No host event validation |
| 1150 supported MCP name and fields | Door | Read. Need schemas |
| 1160 direct root command, background and seat brief binding | Loop | Weaker. No admission token |
| 1202 confirm pending answers around dispatch | Loop | Weaker. No pending state |
| 1206 pending answer confirmation failure | Loop | Read. Preserve judgment of the current event |
| 1216 door error refuses, other failures log and continue | Door | Weaker. Trial aborts on errors |
| 1220 delivery failure preserves decision | Loop | Read. Decouple delivery |
| 1224 error record and bounded diagnostic | Loop | Weaker. No hook.error equivalent |
| 1246 sync and hook lifecycle | Loop | Read. Preserve sync policy |
| launcher fails before pre-tool judgment | Box | Read. Must refuse before start |

## S. Boxed seats

[seat.py](../../cli/wuwei/seat.py). The reference host contract adds preparation,
READY, mount, relay and teardown checks. None were qualified in this trial.

| Line and trigger | Place | Result and reason |
|---|---|---|
| 21 unsupported role | Loop | Read. Bind primary |
| 24 grants differ from charter | Box | Weaker. Profile lacks tool permissions |
| 30 default deny, builder versus gate access | Box | Weaker. No isolation result |
| 39 role-specific charter rewrite | Loop | Weaker. Toy brief only |
| 60 nonzero exit | Hand-back | Read. Runner checks exit but no negative run |
| 62 bounded complete JSON lines, encoding and unique keys | Hand-back | Weaker. Plain final JSON |
| 65 session mismatch or error event | Nowhere | Weaker. No event stream |
| 67 outstanding shell jobs and unique IDs | Nowhere | Weaker. No background inventory |
| 75 part identity, kind and uniqueness | Nowhere | Weaker. No part IDs |
| 80 step and message ordering | Nowhere | Weaker. No step stream |
| 91 allowed completed tools and unique calls | Nowhere | Weaker. No tool receipts |
| 97 truncation and shell completion metadata | Nowhere | Weaker. No shell status evidence |
| 105 terminal stop reason | Hand-back | Weaker. Exit alone |
| 112 nonempty final answer matching digest | Hand-back | Weaker. No independent digest |
| 138 verdict control characters | Hand-back | Read. Validate before retention |
| 141 verdict secrets | Hand-back | Read. Check masked bytes before storage |
| 146 verdict target matches admission | Hand-back | Weaker. No PR snapshot |
| 148 quotes under Probes | Hand-back | Weaker. Helper ran on a field, no full document |
| 152 reserved path and no previous attestation | Hand-back | Read. Allocate outside |
| 162 safe exclusive write, read-back and validation | Hand-back | Weaker. No publication |
| 178 builder branch matches item and is nondefault | Door | Read. Live ref required |
| 183 ambiguous branch or child ref | Door | Read. Need matching refs |
| 186 expected builder tip or default base | Door | Read. Recheck before use |
| 189 unique open PR for item and branch | Door | Read. List current PRs |
| 193 gate head, base and merge base | Door | Read. Need compare API |
| 200 workspace root and qualified box | Box | Weaker. Qualification unavailable |
| 203 private brief hash | Loop | Weaker. No frozen admission |
| 206 exact role and item lines | Loop | Weaker. Fixture identifies phase only |
| 215 open item and allowed repository | Loop | Read. Check trusted plan |
| 219 full head and readable target | Door | Read. Refuse missing evidence |
| 225 lock and recheck plan, repository and launch | Loop | Weaker. Single in-memory item |
| 230 acceptance and free gate path | Loop | Read. Reserve before launch |
| 237 admission free of secrets | Loop | Read. Check before writing |
| 238 seat admitted with deadline, plan and target | Loop | Weaker. No durable reservation |

## E. Evidence

[evidence.py](../../cli/wuwei/evidence.py). The door must read the evidence
itself. The recording servers supplied no authoritative PRs or checks.

| Line and trigger | Place | Result and reason |
|---|---|---|
| 61 prohibited authorship in PR title or body | Door | Read. Need submitted text |
| 78 safety versus process versus duty | Door | Read. Only safety blocks, process stays off board |
| 96 review duty | Loop | Read. Check review venue, receipt and independent reviews |
| 105 item link and fallback | Door | Read. Resolve in correct repository |
| 115 generated release exemption | Door | Read. Check author, branch and every patch against base |
| 136 ancestry | Door | Read. Require verified comparison |
| 146 repository template sections | Door | Read. Record process omissions |
| 174 spec artifacts, tasks and checklists | Door | Read. Read selected engine at head |
| 194 spec tier and analysis requirements | Door | Read. Full and applicable smart gaps hold |
| 211 revert and failed deployment attribution | Door | Read. Need merged and deployment history |
| 227 elevated error budget | Door | Read. Recompute 28-day rate for strict check |
| 248 attested verdict eligibility | Door | Read. Recheck path, digest, scope and ancestry |
| 277 full tier and code quality | Door | Read. Classify changed files |
| 282 security on risky, owner or smart signals | Door | Read. Includes measured complexity rise |
| 284 architecture on contracts, width or smart signals | Door | Read. Need patches and waiver changes |
| 290 goal gate on smart risk, complexity or doubt | Door | Read. Need plan classification |
| 309 owner rule or verdict definition change | Door | Read. Check sensitive diff |
| 314 always-review paths | Door | Read. Require owner |
| 318 breaking, widened trust or absent measurements on owner paths | Door | Read. Need current arch and security verdicts |
| 330 rate over 15 percent | Door | Read. Raise tier and retain prior gates |
| 332 light touches trust path | Door | Read. Raise to standard |
| 345 pass only for relevant scope | Door | Read. PR identity and ancestry required |
| 348 finding displaces pass | Door | Read. Require descendant or explicit same-head supersession |
| 355 missing required gates | Door | Read. Need accepted verdict set |
| 359 delta after last pass | Door | Read. Compare own patches against base |
| 363 generated delta exclusions | Door | Read. Preserve owner, risk and contract paths |
| 369 delta review priority and trivial allowance | Door | Read. Need size and path class |
| 374 uncounted verdict explanation | Loop | Read. Preserve rejection reason |
| 398 breaking declaration or arch finding | Door | Read. Require announcement and separate confirmation |
| 419 classify review workflows | Door | Read. Distinguish pending reviews and changes requested |
| 429 failing versus successful CI | Door | Read. ci_gaps ran on supplied checks only, no full hook comparison |
| 429 strict completed check conclusions | Door | Read. Security checks require success |
| 439 running CI | Door | Read. Pending helper ran, auto-merge distinction untested |
| 451 duplicate plan item | Door | Read. Check all links in body |
| 465 settled PR cache | Door | Read. Match head and update time, skip for strict audit |
| 472 PR raised record | Door | Read. Record each item and lane |
| 473 missing or unknown plan link | Door | Read. Process gap |
| 482 legacy footer | Door | Read. Process gap |
| 497 code change without test or reason | Door | Read. Hold unless exempt |
| 499 over 400 lines without reason | Door | Read. Process gap |
| 502 full or owner change without rollback | Door | Read. Process gap |
| 510 CI not started | Door | Read. Inspect both names and applicable workflows |
| 519 unsettled required checks | Door | Read. Distinguish pending from absent after settlement |
| 520 required check absent | Door | Read. Need base policy and rollup |
| 525 unreadable required policy | Door | Read. Hold without caching failure |
| 530 unanswered threads | Door | Read. Need resolution state |
| 531 no reviewer requested | Door | Read. Process gap |
| 536 stale approval | Door | Read. Compare review commit to head |
| 541 owner review required | Door | Read. Hold until current owner approval |
| 543 gates carry owner paths | Door | Read. Preserve process record |
| 546 open three days | Loop | Read. Report staleness |
| 547 unexplained host hold | Door | Read. Respect host state and configured policy |
| 553 unattended owner path or previous failed attempt | Door | Read. Require owner merge |
| 555 incomplete file list or head | Door | Read. No unattended merge |
| 557 closed, draft or unclean | Door | Read. Require open clean change |
| 559 raised error budget | Door | Read. Pause unattended merge |
| 561 unresolved findings | Door | Read. Hold unattended merge |
| 563 strict audit record | Door | Read. Preserve CI, gate heads, process and budget evidence |
| 567 already merged gaps | Loop | Read. Retain for retrospective |
| 571 unreadable evidence | Door | Weaker. Recorder does no evidence fetch |
| 573 approved exception | Door | Read. Exact gap or gate set, PR and head |
| 583 owner approval | Door | Read. Owner at head or matching review ruling |

## B. Work state and progress

[board.py](../../cli/wuwei/board.py). These include advice and accounting,
even where there is no refusal.

| Line and trigger | Place | Result and reason |
|---|---|---|
| 11 andon raised or cleared | Loop | Read. Keep latest repository state and reason |
| 22 answered discussion | Loop | Read. Reconcile replies with host |
| 28 reply due | Loop | Read. Keep outstanding obligations first |
| 42 adopt work or report unknown login | Loop | Read. Need host identity |
| 55 live seats and reservations | Loop | Weaker. No matching host, session, stop or expiry |
| 70 hosted builder session | Loop | Read. Count separately |
| 80 claims, compatible sessions and takeover | Loop | Weaker. No ownership ledger |
| 96 personal view and lanes | Loop | Read. Filter by planner |
| 113 automatic merge opt-in and personal scope | Loop | Read. Only shepherd assigned references |
| 117 unattended merge preflight | Door | Weaker. No fresh full audit |
| 123 squash at checked head | Door | Weaker. No conditional remote write |
| 128 failed or unconfirmed merge | Door | Read. Preserve failure for owner |
| 130 confirmed merge | Door | Read. Record auto.merge and merge.checked |
| 134 host read failure | Loop | Read. Preserve unavailable status |
| 155 merged item without open PR | Loop | Read. Mark complete |
| 158 run item after code merged | Loop | Read. Keep run owed |
| 164 missing link or PR | Loop | Read. Surface correct next work |
| 165 andon versus awaiting approval | Loop | Read. Suppress new builds |
| 174 missing repository | Loop | Read. Surface gap |
| 176 ignored answer | Loop | Read. Reconcile confirmed prompt IDs |
| 179 parked item | Loop | Read. Show waiting reason |
| 196 no shepherd with open PRs | Loop | Read. Report staffing |
| 202 gates owed without gate seat | Loop | Read. Report staffing |
| 203 seat ceiling | Loop | Read. Report crowding |
| 211 ambiguous pending delivery | Loop | Read. Need host identity |
| 217 owner limits | Loop | Read. Apply latest standards |
| 224 WIP and queue | Loop | Weaker. No ranked admission |
| 244 stage, class, cost and lane ordering | Loop | Read. Recompute from plan and events |
| 263 open dependencies | Loop | Weaker. No dependency check |
| 265 stale, stalled or unfinished work | Loop | Read. Need last event and live seats |
| 284 registered job liveness | Loop | Read. Check job and lock |
| 298 board cache and display | Loop | Read. Retain refresh and visibility rules |
| 317 handover and checkpoint | Loop | Read. Preserve claim timeline |
| 350 bounded clean summaries | Loop | Read. Mask before display |
| 353 digest scope, waits and replay | Loop | Read. Need previous delivery marks |
| 436 digest record after delivery | Loop | Read. Commit only shown entries |
