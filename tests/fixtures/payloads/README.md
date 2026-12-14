# Fixture payloads

Hook payloads that tests/test_hook.py replays through `hook.handle`. None is captured hook stdin.
Their `~/.claude/projects` paths point at tests/fixtures/transcripts, which the replay lays out under
the test's projects folder: rows of a real session transcript with the question, answer, brief and
local paths replaced (specs/hook-transcript/fixtures.py builds ask-flow.jsonl and agent-launch.jsonl,
specs/1211-confirm/fixtures.py builds ask-late.jsonl, specs/handback-transcript/fixtures.py builds sentinel-launch.jsonl
and the sentinel's agent-a03dc7ca27072549b files). agent-a0130a2652c480942.jsonl is reconstructed: one assistant row
holding the builder report claude-seat-stop.json carries, since that seat's real transcript was not kept.
A green replay shows the hook handles these files; it proves nothing about a real harness shape
that differs from them. Replace a file with a captured payload when one exists, and change its
provenance line.

Each file has one provenance line, `- <file>: transcript | reconstructed: <source>`:

- transcript: `tool_input` and `tool_response` come from a real launch in a Claude Code session
  transcript (the assistant `tool_use` input and the `toolUseResult` row), with the prompt, output
  path and session id replaced. The hook envelope (`session_id`, `transcript_path`, `cwd`,
  `permission_mode`, `hook_event_name`, `tool_use_id`) follows the documented hook fields.
- reconstructed: written by hand from the source named; no real payload of this shape was recorded.

## Provenance

- claude-agent-pre-accepted.json: transcript: the Agent `tool_use` input of a sentinel-security launch on 2026-10-16
- claude-agent-post-accepted.json: transcript: that launch's `toolUseResult` (status async_launched, agentId)
- claude-agent-post-model-effort.json: transcript: the Agent `tool_use` input of a sentinel-goal launch on 2026-10-18 that passed `model` and `effort`, and its `toolUseResult` with `resolvedModel`
- claude-agent-pre-rejected.json: reconstructed: the accepted PreToolUse with an unknown subagent_type
- claude-agent-post-rejected.json: reconstructed: a string error response, the form tests/test_hook.py already uses; Claude Code may send a failed launch to PostToolUseFailure instead
- codex-spawn-agent-post.json: reconstructed: the shape tests/test_codex.py uses, which is the shape hook.codex parses; not checked against a real Codex payload
- claude-subagent-pre-tool.json: reconstructed: the documented PreToolUse fields plus agent_id and agent_type, as traces with an agent field show the hook receives them; the command is a 2026-10-16 trace target
- claude-subagent-stop.json: reconstructed: the documented SubagentStop fields and the agent id of a seat.stopped ledger row; no transcript fixture holds its launch, so it replays as a forged stop
- claude-ask-post.json: transcript: the AskUserQuestion `tool_use` input and `toolUseResult` of a plan question in a Claude Code session on 2026-10-19 (tests/fixtures/transcripts/ask-flow.jsonl), with the question and answer replaced by an owner review
- claude-seat-stop.json: reconstructed: the documented SubagentStop fields with the agent id, type and transcript layout of a builder launch on 2026-10-19 (tests/fixtures/transcripts/agent-launch.jsonl and its meta file); the message is written by hand
- claude-ask-post-plan.json: transcript: the AskUserQuestion `tool_use` input and `toolUseResult` of a plan question answered with its label (Approve) in a Claude Code 2.1.308 session on 2026-10-22, with the question replaced; that session's `answer.pending` row shows the real PostToolUse payload carried the same answers as the transcript. tests/fixtures/transcripts/ask-late.jsonl holds its rows (answer row 3 s after the question) and a trust question's (answer row 7 min after), as the harness wrote them
- claude-ask-post-free-text.json: reconstructed: a batch of a one-way question answered in the free-text Other field and a plan question answered Approve, in the shape of claude-ask-post-plan.json; no real free-text answer was recorded, so where the harness puts the typed text (the payload, the transcript, or both, with or without notes) is assumed
- claude-sentinel-handback-pre.json: transcript: the SubagentHandback `tool_use` of a sentinel-arch seat in a Claude Code session on 2026-10-22 (tests/fixtures/transcripts/agent-a03dc7ca27072549b.jsonl, its meta file and sentinel-launch.jsonl), with the report replaced by one naming an arch verdict for I-1; the PreToolUse envelope names no agent transcript, as the documented fields hold none
- claude-sentinel-stop-remote-control.json: reconstructed: the key set and value forms of SubagentStop stdin captured from Claude Code 2.1.346 on 2026-12-14 (a `claude -p` probe: no last_assistant_message; prompt_id, effort, model, context_window, background_tasks and session_crons added), with that seat's ids. The paths name the `<session>/remote-control` copy, which since 2.1.346 holds a Remote Control session's transcript and its seats' transcripts but no meta file; that a Remote Control payload names the copy is inferred (its stops fail exactly as this payload does on 5.9.0), not captured stdin
- claude-sentinel-stop.json: reconstructed: the documented SubagentStop fields for that seat; last_assistant_message is empty, as no payload after a hand-back was recorded (the ledger's 464 attest rows and no verdict.missing row show it was empty or named the verdict)

- codex/native-spawn-agent-post.json: transcript: sanitized collaboration.spawn_agent input and JSON task_name result (task root prefix scrubbed) observed on 2026-10-27; requested model and reasoning_effort are reconstructed settings for preservation checks. The hook envelope is reconstructed, not captured stdin.
