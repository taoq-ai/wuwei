# Outside control by rule

[ADR 0006](../../docs/adr/0006-command-door.md) gives the decision. Numbers
locate rules at 3402d22. Section letters disambiguate modules. Each row
groups equivalent spellings. The ratings assume a complete outside design.
A host owns the only credentials, ledger, scheduler and
authenticated owner channel. Every external action is mediated. Internal
tool events are unavailable. A seat returns final output and a box receipt.

* same uses the named function with the same trusted inputs before release.
  Existing event functions would need their input fields populated by the host.
* stronger identifies independent evidence or authority.
* later judges an effect in the disposable copy. The owner tree stays separate.
* lost identifies missing information. gone identifies a redundant harness proof.
* ran means the stated component or case ran, never blanket parity. read means
  design analysis only. Keep hooks on every read row, lost capability and
  consequential delay. A component run alone cannot authorize a switch.

G and Q refer to structured requests whose destination, body, flags and
role are bound by the host. A missing field must stop the action. An
interactive user's native mode is a separate issue (G549). A gone row
assumes direct launches only, with distinct host IDs and delivery receipts.
It does not cover nested tools inside a harness. The counterexamples check
these assumptions against the code.


## G. Commands, edits and calls

[guards.py](../../cli/wuwei/guards.py) and the [site doors](../../docs/site/concepts/doors.md).

| Line and trigger | Place | Design | Trial | Function, evidence or consequence |
|---|---|---|---|---|
| 916 malformed shell payload | Nowhere | lost | read | No internal tool payload to validate |
| 731 excessive nesting | Nowhere | lost | read | No shell syntax or depth |
| 740 unreadable shell naming a door, including staged commands | Nowhere | lost | read | No view of staged local actions |
| 797 Git options obscure intent | Nowhere | lost | read | Ref updates omit Git options |
| 382 force, mirror or forced refspec | Door | same | read | `guards.git_push` · require force intent and the effective refspec |
| 367 unpublished HEAD credit except delete-only pushes | Hand-back | later | read | Unpublished message already exists. Reword or discard locally, minor rework. Owner tree untouched |
| 397 unreadable ref resolution | Door | same | read | `guards.git_push` · resolve live refs |
| 411 seat writes state ref | Door | same | read | `guards.git_push` · bind seat role |
| 417 default branch update or deletion | Door | same | read | `guards.git_push` · resolve actual destination |
| 419 first root commit exception | Door | same | read | `guards._first_push` · prove empty remote |
| 435 local disposable push exception | Nowhere | lost | read | Local remote choice stays private |
| 351 delegate eligible default writes and merges | Door | same | read | `guards._delegated` · inspect live protection |
| 529 administrative merge | Door | same | read | `guards.gh_command` |
| 534 delete repository | Door | same | read | `guards.gh_command` |
| 545 settings opt-in absent | Door | same | read | `guards.gh_command` · read owner config |
| 549 settings owner session and permission mode | Nowhere | lost | read | Native permission mode is absent. Refuse interactive changes |
| 552 settings request shape, body size, unique keys and integers | Door | same | read | `guards.gh_command` · validate complete request |
| site, restored config disables settings prompts | Door | same | read | `ws.config` |
| 563 exact method, endpoint and complete body prompt | Door | same | read | `guards.gh_command` · display exact body for this operation |
| 568 unreadable GraphQL | Door | same | read | `guards.gh_command` |
| 570 numeric repository route | Door | same | read | `guards.gh_command` |
| 572 restricted GraphQL mutations | Door | same | read | `guards.gh_command` |
| 594 ambiguous path segments | Door | same | read | `guards.gh_command` |
| 594 status, access, protection, hook, key and related administrative writes | Door | same | read | `guards.gh_command` |
| 590 direct contents, refs or merge writes | Door | same | read | `guards.gh_command` |
| 606 PR standard advice once per session | Loop | same | read | `guards.gh_command` · use stable planner ID |
| 611 open ready, including reviewer at creation | Door | same | read | `guards.create_door` |
| 604 plain draft | Door | same | read | `guards.gh_command` |
| 628 unknown PR or unreadable draft status | Door | same | read | `guards.ready_door` · require live PR |
| 635 ready or reviewer request on draft | Door | same | ran | `guards.ready_door` · draft CI and gates |
| 638 simultaneous body rewrite | Door | same | ran | `guards.ready_door` · simultaneous rewrite held |
| 643 direct merge safety gaps | Door | same | ran | `guards.merge_door` · all safety gaps |
| 654 auto-merge pending-only exceptions | Door | same | read | `guards.merge_door` |
| 648 delegated or successful merge check record | Door | same | ran | `guards.merge_door` · successful local check logged |
| 664 signed-off message versus ordinary text | Hand-back | later | ran | Sign-off already in private history. Discarding costs work, low impact. Owner tree untouched (message pair only) |
| 668 machine credit in structured writes | Door | same | read | `guards.credit_fields` |
| site, assembled owner question credit | Door | same | read | `evidence.credit` |
| site, human signatures and fenced examples | Hand-back | same | read | `evidence.credit` |
| 678 message flags, files and sign-off switches | Nowhere | lost | read | Final messages omit the original flags and source file |
| 696 canary versus clean structured request | Door | same | ran | `guards.leak` · canary pair on structured data |
| 698 secret pattern in network or MCP data | Door and relay | same | ran | `guards.leak` · synthetic payload before a recording list only |
| 717 scratch copy and archive advice | Nowhere | lost | read | No observation of local copies |
| 763 ledger or enclosing directory write | Box | stronger | read | Only host writer has the real ledger |
| 763 cache write | Box | stronger | read | Authoritative decision cache never mounted |
| 763 canary write or removal | Box | stronger | read | Original marker held by host |
| 765 seat ownership of config, plan and goals, reader restriction | Hand-back | later | read | Changed policy inputs may taint all derived work. Serious, repeat from clean inputs. Owner tree untouched |
| 770 OpenCode settings and plugins | Nowhere | lost | read | No visibility into live plugin loading. Require immutable config |
| 773 transcript write | Loop | gone | read | Transcript integrity protected provenance. Private host journal supplies it |
| 775 native seat admission restriction | Loop | stronger | read | Only scheduler has launch authority |
| 779 hook invocation reserved to harness | Box | stronger | read | Only host can append authoritative events |
| 781 owner-only CLI operations by seats | Door | stronger | read | Only host can mutate live plan and settings |
| 803 destructive clean affecting records | Nowhere | lost | read | Local clean and discarded uncommitted work may leave no history |
| 813 infrastructure mutation asks owner | Door | same | read | `guards.bash` · submit structured infrastructure intent as one canonical invocation |
| 815 hosted owner mode parks infrastructure work | Loop | same | read | `guards.bash` |
| 837 edit, notebook or patch targeting protected paths | Hand-back | later | ran | Reject protected output. A reviewer may already have relied on edited files. Serious, rerun. Owner tree untouched (protected output ran) |
| 837 temporary edits used during review | Nowhere | lost | read | Restoring the file hides which bytes informed the verdict. Require immutable review inputs |
| import 57 wrong bundle branch | Hand-back | later | ran | Reject private commit on other branch. Minor rework, owner tree untouched |
| import 76 secret removed in later commit | Hand-back | later | ran | Reject entire history. Owner tree untouched. Serious if already transmitted, relay must prevent disclosure |
| import 88 protected generated file | Hand-back | later | ran | Reject output. Serious if tests used it. Rerun clean, owner tree untouched |
| 842 owner edits settings opt-in, moves and substitutions | Box | same | read | `guards.pre_tool` · requires proposed owner edit and original file |
| 895 MCP payload and write dispatch | Door | same | read | `guards.pre_tool` · for actions sent through the endpoint |

## Q. Owner interaction

[guards.py](../../cli/wuwei/guards.py) through the owner-class check, then [hook.py](../../cli/wuwei/hook.py).

| Line and trigger | Place | Design | Trial | Function, evidence or consequence |
|---|---|---|---|---|
| 858 asynchronous answer | Door | same | read | `guards.pre_tool` |
| 861 unreadable question batch | Door | same | read | `guards.pre_tool` |
| 863 duplicate question IDs | Door | same | read | `guards.pre_tool` |
| 869 process-only exception | Door | same | read | `guards.pre_tool` |
| 875 malformed ruling, reference or head | Door | same | read | `guards.pre_tool` |
| 883 repeated answered question | Door | same | read | `guards.pre_tool` |
| 886 hosted owner routing including unreadable question | Door | same | read | `guards.pre_tool` |
| 890 scope question versus unclassified question | Door | same | ran | `guards.pre_tool` · scope and unclassified pair |
| 775 planner identity and transcript availability | Loop | stronger | read | Authenticated owner channel independent of any seat |
| 782 pending answer and first payload cache | Loop | stronger | read | Host stores exact question before dispatch |
| 817 verified structured answer, matching choices and order | Loop | gone | read | Structured reply provenance comes from direct owner receipt bound to choices |
| 854 matching question and user result in own transcript | Loop | gone | read | User authorship comes from authenticated reply to the displayed question ID |
| 872 unconfirmed answer with reason | Loop | same | read | `hook._unconfirmed` |
| 875 claim once, retry until stop or expiry | Loop | same | read | `hook._confirm` · retain single claim and expiry with direct receipts |
| 913 confirmed prompt record with lane | Door | same | read | `hook._answers` |
| 926 owner review ruling at head | Door | same | read | `hook._answers` |
| 926 breaking ruling at head | Door | same | read | `hook._answers` |
| 932 exact exception ruling | Door | same | read | `hook._answers` |
| 940 plan approval | Door | same | ran | `plan.approve` · compares shown digest under lock |
| 944 plan change requested | Loop | same | read | `hook._answers` |
| 948 goal outcome ruling | Door | same | read | `hook._answers` |
| 950 one-way, trust or infrastructure answer | Loop | same | read | `hook._answers` |

## H. Session and seat events

[hook.py](../../cli/wuwei/hook.py).

| Line and trigger | Place | Design | Trial | Function, evidence or consequence |
|---|---|---|---|---|
| 26 pre-tool heartbeat, interpreter and session stamps | Nowhere | lost | read | Process health cannot show that every tool was judged |
| 40 hand-back unavailable in current mode | Loop | gone | read | Native hand-back availability replaced by direct result pipe |
| 50 refused, asked or note record | Door | same | read | `hook.pre_tool` · only submitted decisions |
| 83 seat ceiling advice | Loop | same | read | `hook.crowded` |
| 87 model, effort, override and gate floor advice | Loop | same | read | `hook.advise` |
| 118 recursive stop, nonplanner or active owned seat | Loop | same | read | `hook.stop` · use supervisor state |
| 123 day end and once-daily close reminder | Loop | same | read | `hook.stop` |
| 128 closed day | Loop | same | read | `hook.stop` |
| 130 actionable personal work excluding queue | Loop | same | read | `hook.stop` · personal actionable work |
| 134 waiting work without recent watch | Loop | same | read | `hook.stop` |
| 140 unchanged stop reminder suppression and bounded new list | Loop | same | read | `hook.stop` |
| 153 transcript root, regular file and session identity | Loop | gone | read | Origin of output proven by job-bound pipe |
| 160 inherited rows excluded | Loop | gone | read | Parent history excluded by fresh job and separate output |
| 197 nested spawn paired with unique call and task | Loop | stronger | read | Only host-assigned child jobs can earn credit |
| 255 spawn hook digest, freshness and call record | Loop | gone | read | Spawn identity proven by immutable host launch record |
| 256 native report, role, settings, fork, final message and completion agree | Loop | gone | read | Child identity and final bytes come from pinned launch and sealed output |
| 387 own launched seat report or unconfirmed record | Loop | gone | read | Seat attribution comes from dedicated result channel |
| 461 retain bounded masked report and feedback | Loop | same | read | `hook._keep_report` · retain masked bytes |
| 477 stopped seat, cost and token record | Nowhere | lost | read | Exit time is known but internal usage attribution is missing |
| 483 empty report retry, then silent seat record | Hand-back | same | read | `hook._seat_stop` · retry before accepting silence |
| 490 invalid verdict retry, then missing record | Hand-back | same | read | `hook._seat_stop` |
| 496 exactly one safe verdict path | Hand-back | same | read | `hook.verdict_path` |
| 507 verdict shape, item, gate, head and confidence | Hand-back | same | read | `hook._verdict_problem` |
| 528 mask before hashing | Hand-back | same | read | `hook._verdict_problem` |
| 537 rewritten verdict record | Hand-back | same | read | `hook._verdict_problem` |
| 544 match launch and publication before attesting | Hand-back | same | read | `hook._finish` · require independent launch proof |
| 568 attestation record with provenance | Hand-back | same | read | `hook._finish` |
| 583 acceptance quote absent then present | Hand-back | same | ran | `hook.missing_quotes` · quote present and absent |
| 591 unknown or ambiguous launch item | Loop | same | read | `hook.launch_problem` |
| 596 builder lane mismatch | Loop | same | read | `hook.launch_problem` |
| 598 duplicate or foreign live seat | Loop | same | ran | `hook.launch_problem` · two planner IDs, sequential under lock |
| 601 missing acceptance versus complete item | Loop | same | ran | `hook.launch_problem` · complete and incomplete builder plan |
| 604 approval required for hosted builder | Loop | same | read | `hook.launch_problem` · approved item only |
| 606 repository andon | Loop | same | ran | `hook.launch_problem` · raised then cleared |
| 608 launch cache before post-tool | Loop | gone | read | Prior admission proven by host reservation ID |
| 609 readable gate brief missing quotes | Loop | same | read | `hook.missing_quotes` |
| 685 companion gate proof | Loop | gone | read | Companion identity proven by assigned job and exit receipt |
| 675 external gate start, poll, finish or unconfirmed record | Loop | gone | read | External process lifecycle proven by supervisor record |
| 737 opt-in tool telemetry | Nowhere | lost | read | No per-tool trace |
| 753 recheck builder plan if admission absent | Loop | same | read | `hook.launch_problem` |
| 769 seat started or unconfirmed, model and fork fields | Loop | same | read | `hook.post_tool` · use host admission record |
| 790 successful message receipt with PR refs | Nowhere | lost | read | External message delivery is outside this channel |
| 795 plan session and lane record | Loop | same | read | `hook.post_tool` |
| 797 created PR gap note | Door | same | read | `hook.post_tool` |
| 803 reply receipt closes matching item, missing receipt keeps open | Nowhere | lost | read | No general messaging receipt |
| 981 executable path and charter orientation | Loop | same | ran | `hook.session_start` · empty workspace orientation only |
| 989 compacted session reorientation | Nowhere | lost | read | Context compaction is internal |
| 995 personal board, handover, recent answers, truncation and read warning | Loop | same | read | `hook.session_start` |
| 1016 native edit, launch and question conversion | Nowhere | lost | read | No native tool payloads to convert |
| 1062 deliver reports and answer notes once | Loop | same | read | `hook.deliver` · host queue and delivery acknowledgements |
| 1088 native notification already delivered | Loop | gone | read | Delivery deduplication uses host acknowledgement IDs |
| 1097 stop with pending reports | Loop | same | read | `hook.deliver` |
| 1099 send to a seat whose report just arrived | Nowhere | lost | read | No internal send event to interrupt |
| 1107 five-second single-use stamp bound to session, call and argv | Loop | gone | read | Only for a start the host makes at once and hands to nobody. A queued or transferable grant must keep the age and binding checks |
| 1116 bounded private brief | Loop | same | read | `hook.read_brief` |
| 1128 workspace, parent, mode, event and tool schema | Nowhere | lost | read | Internal parent and code mode are invisible |
| 1150 supported MCP name and fields | Door | same | read | `guards.opencode_mcp` |
| 1160 direct root command, background and seat brief binding | Loop | gone | read | Root command attribution replaced by host-owned argv and brief digest |
| 1202 confirm pending answers around dispatch | Loop | same | read | `hook._confirm` |
| 1206 pending answer confirmation failure | Loop | same | read | `hook._handle` |
| 1216 door error refuses, other failures log and continue | Door | same | read | `hook._handle` · preserve door classification |
| 1220 delivery failure preserves decision | Loop | same | read | `hook._handle` |
| 1224 error record and bounded diagnostic | Loop | same | read | `hook._failed` |
| 1246 sync and hook lifecycle | Loop | same | read | `hook._sync` |
| launcher fails before the start is judged | Box | stronger | read | Box withholds job and credentials until admission |
| launcher fails before a later call is judged | Nowhere | lost | read | After admission no outside check can refuse a local call |

## S. Boxed seats

[seat.py](../../cli/wuwei/seat.py).

| Line and trigger | Place | Design | Trial | Function, evidence or consequence |
|---|---|---|---|---|
| 21 unsupported role | Loop | same | read | `seat.profile` · validate installed role |
| 24 grants differ from charter | Box | same | read | `seat.profile` · compare installed grants with charter |
| 30 default deny, builder versus gate access | Nowhere | lost | read | OS permissions cannot establish the selected internal tool |
| 39 role-specific charter rewrite | Loop | same | read | `seat.profile` |
| 60 nonzero exit | Hand-back | same | read | `seat.result` · require zero exit |
| 62 bounded complete JSON lines, encoding and unique keys | Nowhere | lost | read | Final text has no per-event framing |
| 65 session mismatch or error event | Nowhere | lost | read | An internal error may have no final representation |
| 67 outstanding shell jobs and unique IDs | Nowhere | lost | read | Teardown shows no survivors, not completion of each named job |
| 75 part identity, kind and uniqueness | Nowhere | lost | read | No part IDs or event kinds |
| 80 step and message ordering | Nowhere | lost | read | No step sequence |
| 91 allowed completed tools and unique calls | Nowhere | lost | read | Tool identity, call uniqueness and completion are absent |
| 97 truncation and shell completion metadata | Nowhere | lost | read | Internal truncation and shell result are absent |
| 105 terminal stop reason | Nowhere | lost | read | Exit status cannot identify why a turn ended |
| 112 nonempty final answer matching digest | Hand-back | same | read | `seat.result` · compares a completed stream with the digest |
| 138 verdict control characters | Hand-back | same | read | `seat.publish` |
| 141 verdict secrets | Hand-back | same | read | `seat.publish` |
| 146 verdict target matches admission | Hand-back | same | read | `seat.publish` |
| 148 quotes under Probes | Hand-back | same | read | `seat.publish` · parse full verdict before testing quotes |
| 152 reserved path and no previous attestation | Hand-back | same | read | `seat.publish` |
| 162 safe exclusive write, read-back and validation | Hand-back | same | read | `seat.publish` |
| 178 builder branch matches item and is nondefault | Door | same | read | `seat.target` |
| 183 ambiguous branch or child ref | Door | same | read | `seat.target` |
| 186 expected builder tip or default base | Door | same | read | `seat.target` |
| 189 unique open PR for item and branch | Door | same | read | `seat.target` |
| 193 gate head, base and merge base | Door | same | read | `seat.target` |
| 200 workspace root and qualified box | Box | same | read | `seat.admit` · recheck qualified installation |
| 203 private brief hash | Loop | same | read | `seat.admit` |
| 206 exact role and item lines | Loop | same | read | `seat.admit` |
| 215 open item and allowed repository | Loop | same | read | `seat.admit` |
| 219 full head and readable target | Door | same | read | `seat.admit` |
| 225 lock and recheck plan, repository and launch | Loop | same | read | `seat.admit` · hold lock through reservation |
| 230 acceptance and free gate path | Loop | same | read | `seat.admit` |
| 237 admission free of secrets | Loop | same | read | `seat.admit` |
| 238 seat admitted with deadline, plan and target | Loop | same | read | `seat.admit` |

## E. Evidence

[evidence.py](../../cli/wuwei/evidence.py).

| Line and trigger | Place | Design | Trial | Function, evidence or consequence |
|---|---|---|---|---|
| 61 prohibited authorship in PR title or body | Door | same | ran | `evidence.credit` · prohibited title |
| 78 safety versus process versus duty | Door | same | ran | `evidence.blocking` · process notice alone allowed |
| 96 review duty | Loop | same | read | `evidence.review_duty` |
| 105 item link and fallback | Door | same | read | `evidence.item_for` |
| 115 generated release exemption | Door | same | read | `evidence.release` |
| 136 ancestry | Door | same | read | `evidence.ancestor` |
| 146 repository template sections | Door | same | read | `evidence.template_sections` |
| 174 spec artifacts, tasks and checklists | Door | same | read | `evidence._rule` |
| 194 spec tier and analysis requirements | Door | same | read | `evidence.spec_gaps` |
| 211 revert and failed deployment attribution | Door | same | read | `evidence.failures` |
| 227 elevated error budget | Door | same | read | `evidence.budget` |
| 248 attested verdict eligibility | Door | same | read | `evidence.verdicts` |
| 277 full tier and code quality | Door | same | ran | `evidence.needed` · quality required on code |
| 282 security on risky, owner or smart signals | Door | same | read | `evidence.needed` |
| 284 architecture on contracts, width or smart signals | Door | same | read | `evidence.needed` |
| 290 goal gate on smart risk, complexity or doubt | Door | same | read | `evidence.needed` |
| 309 owner rule or verdict definition change | Door | same | read | `evidence.owner_due` |
| 314 always-review paths | Door | same | read | `evidence.owner_due` |
| 318 breaking, widened trust or absent measurements on owner paths | Door | same | read | `evidence.owner_due` |
| 330 rate over 15 percent | Door | same | read | `evidence.gates_for` |
| 332 light touches trust path | Door | same | read | `evidence.gates_for` |
| 345 pass only for relevant scope | Door | same | read | `evidence.gate_gaps` |
| 348 finding displaces pass | Door | same | read | `evidence.gate_gaps` |
| 355 missing required gates | Door | same | ran | `evidence.gate_gaps` · missing quality pass |
| 359 delta after last pass | Door | same | read | `evidence.gate_gaps` |
| 363 generated delta exclusions | Door | same | read | `evidence.gate_gaps` |
| 369 delta review priority and trivial allowance | Door | same | read | `evidence.gate_gaps` |
| 374 uncounted verdict explanation | Loop | same | read | `evidence.uncounted` |
| 398 breaking declaration or arch finding | Door | same | read | `evidence.breaking_gaps` |
| 419 classify review workflows | Door | same | read | `evidence.review_contexts` |
| 429 failing versus successful CI | Door | same | ran | `evidence.ci_gaps` · green and red checks |
| 429 strict completed check conclusions | Door | same | read | `evidence.ci_gaps` |
| 439 running CI | Door | same | ran | `evidence.ci_gaps` · pending helper only |
| 451 duplicate plan item | Door | same | ran | `evidence.duplicates` · duplicate item held |
| 465 settled PR cache | Door | same | read | `evidence.gaps` |
| 472 PR raised record | Door | same | read | `evidence.gaps` |
| 473 missing or unknown plan link | Door | same | read | `evidence.gaps` |
| 482 legacy footer | Door | same | ran | `evidence.gaps` · old link reported |
| 497 code change without test or reason | Door | same | ran | `evidence.gaps` · missing test reported alongside missing gate |
| 499 over 400 lines without reason | Door | same | read | `evidence.gaps` |
| 502 full or owner change without rollback | Door | same | read | `evidence.gaps` |
| 510 CI not started | Door | same | read | `evidence.gaps` |
| 519 unsettled required checks | Door | same | read | `evidence.gaps` |
| 520 required check absent | Door | same | ran | `evidence.gaps` · required check absent |
| 525 unreadable required policy | Door | same | ran | `evidence.gaps` · host read failed |
| 530 unanswered threads | Door | same | ran | `evidence.gaps` · thread blocks merge only |
| 531 no reviewer requested | Door | same | read | `evidence.gaps` |
| 536 stale approval | Door | same | read | `evidence.gaps` |
| 541 owner review required | Door | same | read | `evidence.gaps` |
| 543 gates carry owner paths | Door | same | read | `evidence.gaps` |
| 546 open three days | Loop | same | read | `evidence.gaps` |
| 547 unexplained host hold | Door | same | read | `evidence.gaps` |
| 553 unattended owner path or previous failed attempt | Door | same | read | `evidence.gaps` |
| 555 incomplete file list or head | Door | same | read | `evidence.gaps` |
| 557 closed, draft or unclean | Door | same | read | `evidence.gaps` |
| 559 raised error budget | Door | same | read | `evidence.gaps` |
| 561 unresolved findings | Door | same | read | `evidence.gaps` |
| 563 strict audit record | Door | same | read | `evidence.gaps` |
| 567 already merged gaps | Loop | same | read | `evidence.gaps` |
| 571 unreadable evidence | Door | same | read | `evidence.gaps` |
| 573 approved exception | Door | same | read | `evidence.excepted` |
| 583 owner approval | Door | same | read | `evidence.owner_approved` |

## B. Work state and progress

[board.py](../../cli/wuwei/board.py).

| Line and trigger | Place | Design | Trial | Function, evidence or consequence |
|---|---|---|---|---|
| 11 andon raised or cleared | Loop | same | ran | `board.andon` · raise and clear |
| 22 answered discussion | Loop | same | read | `board.answered` |
| 28 reply due | Loop | same | read | `board.replies` |
| 42 adopt work or report unknown login | Loop | same | read | `board.adopted` |
| 55 live seats and reservations | Loop | same | ran | `board.running` · second planner saw live reservation |
| 70 hosted builder session | Loop | same | read | `board.running` |
| 80 claims, compatible sessions and takeover | Loop | same | read | `board.scope` |
| 96 personal view and lanes | Loop | same | read | `board.personal` |
| 113 automatic merge opt-in and personal scope | Loop | same | read | `board.shepherd` |
| 117 unattended merge preflight | Door | same | read | `board.merge` |
| 123 squash at checked head | Door | same | read | `board.merge` |
| 128 failed or unconfirmed merge | Door | same | read | `board.merge` |
| 130 confirmed merge | Door | same | read | `board.merge` |
| 134 host read failure | Loop | same | read | `board.compute` |
| 155 merged item without open PR | Loop | same | read | `board.compute` |
| 158 run item after code merged | Loop | same | read | `board.compute` |
| 164 missing link or PR | Loop | same | read | `board.compute` |
| 165 andon versus awaiting approval | Loop | same | read | `board.compute` |
| 174 missing repository | Loop | same | read | `board.compute` |
| 176 ignored answer | Loop | same | read | `board.compute` |
| 179 parked item | Loop | same | read | `board.compute` |
| 196 no shepherd with open PRs | Loop | same | read | `board.team` |
| 202 gates owed without gate seat | Loop | same | read | `board.team` |
| 203 seat ceiling | Loop | same | read | `board.team` |
| 211 ambiguous pending delivery | Loop | gone | read | Delivery destination comes from unique host job and planner IDs |
| 217 owner limits | Loop | same | read | `board.limit` |
| 224 WIP and queue | Loop | same | read | `board.queue` |
| 244 stage, class, cost and lane ordering | Loop | same | read | `board.flow` |
| 263 open dependencies | Loop | same | read | `board.flow` |
| 265 stale, stalled or unfinished work | Loop | same | read | `board.flow` |
| 284 registered job liveness | Loop | same | read | `board.job` |
| 298 board cache and display | Loop | same | read | `board.rows` |
| 317 handover and checkpoint | Loop | same | read | `board.handover` |
| 350 bounded clean summaries | Loop | same | read | `board.clean` |
| 353 digest scope, waits and replay | Loop | same | read | `board.digest` |
| 436 digest record after delivery | Loop | same | read | `board.digest` |

## What would invalidate these ratings?

These are conditions on the proposed design. Each check below names the
source of the needed fact. The trial column above limits each claim.

| Assumption challenged | Check and consequence |
|---|---|
| G698 same. A secret leaves in a model request before import | [Relay](../../examples/box/box) 296–314 has the decoded request before forwarding. Apply `guards.leak` there and check every text field before serialization. A synthetic marker stopped before a recording list. Real relay enforcement remains unmeasured. Material outside the detector needs separate data policy. Once sent, refusal cannot recover it. |
| S193 same. A gate reads files modified by the code it is reviewing | `seat.target` checks the PR and merge base. It proves nothing about later reads. Keep the assigned source immutable, run tests on a different copy and recheck the head. Otherwise G837 loses the input history and the review must be discarded. |
| E363 same. Generated files arrive in a bundle | `evidence.gate_gaps` filters only eligible delta review work. [Import](../../examples/box/import_bundle.py) 76–93 checks every changed path and blob. A protected generated file was refused. Never pass the delta filter to import. |
| Q854 gone. The owner never sees a question | `hook._confirm` distinguishes pending and confirmed. A server log or delivery attempt proves no answer. Only an authenticated response bound to ID, displayed text and choices replaces the transcript. Without it keep pending, award no ruling. |
| H387 gone. A seat exits zero without a final answer | A job pipe proves origin only. `seat.result` 107 rejected the empty success at the terminal check, before the answer was compared. Matching and wrong answers did not run. Retain the nonempty, digest and terminal-event checks. |
| H598 same. Two planners claim one workspace item | `hook.launch_problem` consults `board.running`. Hold `plan.lock` through the recheck and reservation as in `seat.admit` 225–238. The second planner was held in sequence. Simultaneous planners and separate clones were not tested. Independent locks would need a single authority. |
| Q940 same. The plan changes in flight | `plan.digest` includes the displayed fields. `plan.approve` held a changed title and accepted the fresh digest. Never treat a missing digest as approval. |
| H606 same. An andon arrives after selection | Recheck at admission under the workspace writer protocol. `board.andons` and `hook.launch_problem` held a build then let it start after clear. This does not cancel an already running job. |
| G763 stronger. A writable mount includes the real ledger | `ws.record` writes under the workspace root. Only separate host storage and the mount check at box 47–51 support this rating. The toy run did not qualify the mount list. |
| H255 gone. Output belongs to a previous attempt | The [host contract](../harness-adapters/contracts/harness-adapter.md#host-command) binds one READY to a fresh job, profile, box and checked brief. Bind the exit and output digest to that same job or keep spawn proof. |
| G351 same. Host policy changes after selection | `guards._delegated` uses short-lived proof from `gh.enforces_pr`. Revalidate destination and policy at write time. Do not extrapolate protection to a different branch. |
| E520 same. The rollup is green but incomplete | `evidence.gaps` 515–525 compares the required names. Missing and unreadable policy fixtures both held ready and merge. |
| G635 same. A ready request also replaces the PR body | `guards.ready_door` checks the rewrite flag separately. The direct fixture was held. Preserve that bit even when the connector exposes a single update operation. |
| E530 same. A thread remains unresolved | `evidence.gaps` adds a thread gap. The fixture held merge but allowed ready. Reusing the whole merge verdict for both would change the policy. |
| B123 same. Head advances between read and write | `board.merge` passes the audited SHA and requires confirmed success. A connector without conditional writes cannot claim parity. |
| H153 gone. People attach their own app to the process | Host attribution requires an exclusive input and output channel. An interactive attachment breaks that assumption. Keep the native proof for attached sessions. |

## Counting assumptions

Physical spans include internal blank lines, from the definition through
the last statement at 3402d22. Estimates exclude tests and deployment.

* [seat.py](../../cli/wuwei/seat.py) has 238 lines. For a profile estimate
  keep 18–24 and 32–45 (21 lines), replace 26–30 and 46–47 with three
  lines selecting a validated template and injecting role and charter.
  Drop two blank lines. That gives 24 versus 30, or 232 total with the
  existing reader retained. This assumes installation validates the
  qualified profile separately. It saves nothing if that work moves back
  into runtime. Keep role and grant validation in trusted code.
* [gh.py](../../cli/wuwei/gh.py) has 21 functions spanning 174 of 197
  lines. Transport and pagination take 32. The other 142 include PR
  summary, checks, detail and workflow lookup (44), threads (23) and
  branch policy (29). [evidence.py](../../cli/wuwei/evidence.py) has 41
  functions spanning 507 of 588 lines. Twelve mention the host module
  including errors. Keep the policy shared. The 15-line deployment
  classifier and nine-line review classifier illustrate normalization work.
* For GitLab budget 174–197 for equivalent reads and transport, 24–72
  for mapping provider facts and 30–80 for conditional writes and error
  handling, rounded to 230–350. For Linear tickets budget 32 for transport,
  20–40 for identity, issue and state reads and 20–60 for updates, receipts
  and errors, rounded to 70–135. These are engineering estimates, not
  observed implementation sizes. They exclude adding a separate release
  or deployment service.

## What each alternative sees

| Option | Rule groups and cost per harness | Personal login |
|---|---|---|
| Native hooks | G, Q and H events feed S, E and B. Map and test each event schema | Stays in native app |
| PATH | Part of G only. Install two names, delete zero runtime lines | Inherited environment |
| [MCP gateway](https://modelcontextprotocol.io/docs/learn/architecture) | Submitted G and Q actions can consult E. Configure client and tools. No local or stop events | Model login stays native, gateway needs separate tool authority |
| [ACP](https://agentclientprotocol.com/protocol/overview) | Some H and Q events. Test each client's capabilities. No guarantee of complete G or S receipts | Depends on agent authentication |
| Model proxy | Model traffic only. Map each provider protocol. Cannot confirm effects or answers | Requires supported routing and authorization |
| Box and door | Profile plus qualification and output validation. Can consult B and E. Loses live G, H and Q events | No personal login inside. Needs authorized relay access |

PATH matched 40 passes and 37 refusals on 77 selected routes per harness,
zero misses or new refusals in that subset. Added median / p95 ms over
200 pairs each for status, log and PR view respectively were Claude Code
38.8/40.2, 39.3/46.7, 44.2/59.6, OpenCode 41.0/51.8, 40.4/48.3,
44.4/57.3 and Codex 56.3/94.9, 51.2/84.8, 56.4/99.4 (planner rerun
under load). The common hook took 81.2/92.8 ms per tool call.
