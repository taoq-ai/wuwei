# Harness adapters

## 1. Research memo

No harness has been run for this comparison. Each row or bullet carries the source access date
from the survey and the status of all claims in it, including recommendations. Unknown means the
survey left a question open. A missing event in a reference is weak evidence of absence.

### Capability matrix

Stars are rounded. Release counts include prereleases and nightlies since 2026-09-21.
Dates without a year fall in 2026. The links point to moving sources.

| Project | Licence | Stars | Release sampled / count | Provider choice and governance | Sources and access |
|---|---|---:|---|---|---|
| OpenCode | MIT | 235k | v2.6.6 Dec 20 / 50 | anomalyco. Bedrock, ChatGPT Plus/Pro and Copilot in v1. | [repo](https://api.github.com/repos/anomalyco/opencode) [releases](https://api.github.com/repos/anomalyco/opencode/releases) [providers.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/v1/content/providers.mdx) unverified, 2026-12-21 |
| Qwen Code | Apache-2.0 | 31.5k | v0.30.9 Dec 20 / 190 | Alibaba's Qwen team. Qwen login by default, with OpenAI-compatible, Anthropic, Gemini and Vertex providers. | [repo](https://api.github.com/repos/QwenLM/qwen-code) [releases](https://api.github.com/repos/QwenLM/qwen-code/releases) [overview.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/overview.md) [model-providers.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/configuration/model-providers.md) unverified, 2026-12-21 |
| Goose | Apache-2.0 | 58k | v1.64.0 Dec 17 / 19 | Agentic AI Foundation. ACP providers can delegate to Claude Code and Codex. | [repo](https://api.github.com/repos/aaif-goose/goose) [releases](https://api.github.com/repos/aaif-goose/goose/releases) [LF](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation) [GOVERNANCE.md](https://github.com/aaif-goose/goose/blob/main/GOVERNANCE.md) [acp-providers.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/acp-providers.md) unverified, 2026-12-21 |
| Hermes Agent | MIT in file, API NOASSERTION | 275k | v1.0.8 Dec 20 / 46 | Nous Research. Nous Portal, OpenRouter, OpenAI or a custom endpoint. | [repo](https://api.github.com/repos/NousResearch/hermes-agent) [releases](https://api.github.com/repos/NousResearch/hermes-agent/releases) [LICENSE](https://github.com/NousResearch/hermes-agent/blob/main/LICENSE) [README.md](https://github.com/NousResearch/hermes-agent/blob/main/README.md) unverified, 2026-12-21 |
| Codex CLI | Apache-2.0 | 139k | rust-v0.179.0 Dec 17 / 101 | OpenAI. Agents have a `model_provider` setting. Breadth unknown. | [repo](https://api.github.com/repos/openai/codex) [releases](https://api.github.com/repos/openai/codex/releases) [subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents) unverified, 2026-12-21 |
| Pi | MIT | 128k | v1.10.0 Dec 11 / 24 | Earendil Works. Multiple subscriptions including Copilot and ChatGPT. | [repo](https://api.github.com/repos/earendil-works/pi) [releases](https://api.github.com/repos/earendil-works/pi/releases) [subscriptions.md](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/subscriptions.md) unverified, 2026-12-21 |
| Gemini CLI | Apache-2.0 | 110k | v0.74.1 Dec 17 / 98 | Google. The model picker documents Gemini models only. | [repo](https://api.github.com/repos/google-gemini/gemini-cli) [releases](https://api.github.com/repos/google-gemini/gemini-cli/releases) [model.md](https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/model.md) unverified, 2026-12-21 |
| Crush | FSL-1.1-MIT | 29.8k | v1.1.0 Dec 17 / 17 | Charmbracelet. Provider coverage unknown. | [repo](https://api.github.com/repos/charmbracelet/crush) [releases](https://api.github.com/repos/charmbracelet/crush/releases) [LICENSE.md](https://github.com/charmbracelet/crush/blob/main/LICENSE.md) unverified, 2026-12-21 |
| Cline CLI | Apache-2.0 | 72k | v4.1.30 Dec 16 / 62 | Cline. Includes ChatGPT OAuth. | [repo](https://api.github.com/repos/cline/cline) [releases](https://api.github.com/repos/cline/cline/releases) [README.md](https://github.com/cline/cline/blob/main/apps/cli/README.md) unverified, 2026-12-21 |
| OpenHands | MIT | 96k app, 1.5k SDK | app v1.57.0 and SDK v1.73.1 Dec 18 / unknown | OpenHands. Configurable model and base URL. | [repo](https://api.github.com/repos/OpenHands/OpenHands) [releases](https://api.github.com/repos/OpenHands/OpenHands/releases) [repo](https://api.github.com/repos/OpenHands/software-agent-sdk) [releases](https://api.github.com/repos/OpenHands/software-agent-sdk/releases) [README.md](https://github.com/OpenHands/software-agent-sdk/blob/main/examples/01_standalone_sdk/33_hooks/README.md) unverified, 2026-12-21 |
| Kilo Code | MIT | 28k | unknown | Kilo-Org. OpenCode fork, compatibility unknown. | [repo](https://api.github.com/repos/Kilo-Org/kilocode) [releases](https://api.github.com/repos/Kilo-Org/kilocode/releases) [README.md](https://github.com/Kilo-Org/kilocode/blob/main/README.md) unverified, 2026-12-21 |
| Aider | Apache-2.0 | 50.5k | v0.86.0 Aug 9, 2025 / 0 | Aider-AI. Provider coverage unchecked. | [repo](https://api.github.com/repos/Aider-AI/aider) [releases](https://api.github.com/repos/Aider-AI/aider/releases) unverified, 2026-12-21 |

The remaining tables cover the ten projects surveyed beyond repository metadata.

| Harness | Hook decisions | Packaging, delegation and questions | Sources and access |
|---|---|---|---|
| OpenCode | V2 allows rejection in `tool.execute.before`. Check `permission.evaluate` separately. No clear prompt submission, session start or child stop counterpart. | TypeScript plugins via npm, git or local files. Markdown subagents set model and permissions. Whether a variant controls effort is unknown. V1 documents `question`. | [hooks.ts](https://github.com/anomalyco/opencode/blob/dev/packages/core/src/plugin/hooks.ts) [plugins.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/plugins.mdx) [agents](https://opencode.ai/docs/agents/) [tools.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/v1/content/tools.mdx) unverified, 2026-12-21 |
| Qwen Code | Native hooks include PreToolUse, PermissionRequest, UserPromptSubmit, PostToolUse, Stop, SubagentStop, session boundaries and PreCompact. Handlers can block on failure. | Extensions can convert Claude agents and skills. Hook conversion unknown. Markdown agents select models. Per-role effort unknown. Question tool is `ask_user_question`. | [hooks.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/features/hooks.md) [introduction.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/extension/introduction.md) [sub-agents.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/features/sub-agents.md) [acp-ask-user-elicitation.md](https://github.com/QwenLM/qwen-code/blob/main/docs/design/acp-ask-user-elicitation.md) unverified, 2026-12-21 |
| Goose | PreToolUse blocks on exit 2 or a block decision. Also prompt, start, stop and post-tool events. Child stop unknown. | Plugin manifests bundle hooks and skills. Recipes act as subagents. Per-role models unknown. MCP elicitation. | [hooks.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/context-engineering/hooks.md) [plugins.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/context-engineering/plugins.md) [subagents.mdx](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/context-engineering/subagents.mdx) [mcp-elicitation.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/mcp-elicitation.md) unverified, 2026-12-21 |
| Hermes | Shell or Python hooks can block before tools and model calls. Child start and stop only observe. | Agent import, `delegate_task`, one documented delegation model override and `clarify`. | [hooks.md](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/hooks.md) [delegation.md](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/delegation.md) [import-from-other-agents.md](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/import-from-other-agents.md) unverified, 2026-12-21 |
| Codex | PreToolUse can deny or rewrite. Prompt submission can block. Stop and SubagentStop can require continuation. SubagentStart cannot block. | Plugin hooks JSON, TOML agents with model and reasoning effort, `request_user_input` mapping. | [hooks](https://learn.chatgpt.com/docs/hooks) [subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents) [hook.py](https://github.com/taoq-ai/wuwei/blob/632f60567c26c91c1d8f51cfdc0f7afc3dacb897/cli/wuwei/hook.py#L741-L748) unverified, 2026-12-21 |
| Pi | Extension `tool_call` can block. Input, session start and agent end events. | npm or git packages, skills and extension UI prompts. No built-in subagents. | [extensions.md](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/extensions.md) [skills.md](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/skills.md) [README.md](https://github.com/earendil-works/pi/blob/main/README.md) unverified, 2026-12-21 |
| Gemini CLI | BeforeTool can block or rewrite. BeforeAgent, AfterAgent and SessionStart also exist. Child stop unknown. | Extensions bundle skills, hooks and Markdown agents with model overrides. Question tool unknown. | [index.md](https://github.com/google-gemini/gemini-cli/blob/main/docs/hooks/index.md) [index.md](https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/index.md) [subagents.md](https://github.com/google-gemini/gemini-cli/blob/main/docs/core/subagents.md) unverified, 2026-12-21 |
| Crush | PreToolUse exit 2 blocks, exit 49 halts the turn. | Skills. Delegation and questions unknown. | [05-reference.md](https://github.com/charmbracelet/crush/blob/main/docs/integrations/hooks/05-reference.md) [03-skills.md](https://github.com/charmbracelet/crush/blob/main/docs/integrations/03-skills.md) unverified, 2026-12-21 |
| Cline CLI | File hooks for PreToolUse, PostToolUse, UserPromptSubmit and TaskComplete. Blocking unknown. | Packaging, delegation and questions unknown. | [README.md](https://github.com/cline/cline/blob/main/sdk/examples/hooks/README.md) unverified, 2026-12-21 |
| OpenHands | Exit 2 blocks PreToolUse, UserPromptSubmit and Stop. Session boundaries and PostToolUse cannot block. | Plugins, marketplace and skills. Delegation and questions unknown. | [README.md](https://github.com/OpenHands/software-agent-sdk/blob/main/examples/01_standalone_sdk/33_hooks/README.md) [README.md](https://github.com/OpenHands/software-agent-sdk/blob/main/README.md) unverified, 2026-12-21 |

| Harness | Session evidence and automation | Permission or isolation boundary | Sources and access |
|---|---|---|---|
| OpenCode | SQLite. V1 documents JSON export, `run --format json`, serve, attach and ACP. | Ordered allow, ask and deny rules plus policies. OS isolation unknown. | [troubleshooting.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/troubleshooting.mdx) [cli.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/v1/content/cli.mdx) [permissions.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/permissions.mdx) [policies.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/policies.mdx) unverified, 2026-12-21 |
| Qwen Code | JSONL under `~/.qwen/projects/<cwd>/chats`, JSON or stream-json output, HTTP and SSE via serve. | Five approval modes and a Linux execution sandbox. | [headless.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/features/headless.md) [qwen-serve.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/qwen-serve.md) [approval-mode.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/features/approval-mode.md) [settings.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/configuration/settings.md) unverified, 2026-12-21 |
| Goose | SQLite, `goose run -t`, ACP server. Streaming format unknown. | Tool permission modes. | [session-management.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/sessions/session-management.md) [goose-cli-commands.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/goose-cli-commands.md) [remote-goose-server.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/remote-goose-server.md) [goose-permissions.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/managing-tools/goose-permissions.md) unverified, 2026-12-21 |
| Hermes | SQLite, `hermes -z` and ACP. JSON output unknown. | Approval prompts and container execution. | [sessions.mdx](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/sessions.mdx) [cli.mdx](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/cli.mdx) [acp.md](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/acp.md) [README.md](https://github.com/NousResearch/hermes-agent/blob/main/README.md) unverified, 2026-12-21 |
| Codex | WUWEI reads JSONL rollouts from the sessions tree. | Children inherit the parent sandbox. | [hook.py](https://github.com/taoq-ai/wuwei/blob/632f60567c26c91c1d8f51cfdc0f7afc3dacb897/cli/wuwei/hook.py#L473-L475) [subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents) unverified, 2026-12-21 |
| Pi | JSONL tree, print mode and stdio RPC. | External isolation needed for unattended commands. | [session-format.md](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/session-format.md) [README.md](https://github.com/earendil-works/pi/blob/main/README.md) [security.md](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/security.md) unverified, 2026-12-21 |
| Gemini CLI | JSON or streamed JSONL and ACP over stdio. Storage unknown. | Sandbox options. | [headless.md](https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/headless.md) [acp-mode.md](https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/acp-mode.md) [sandbox.md](https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/sandbox.md) unverified, 2026-12-21 |
| Crush | SQLite and HTTP server. Headless output unknown. | Unknown. | [index.md](https://github.com/charmbracelet/crush/blob/main/docs/server/index.md) unverified, 2026-12-21 |
| Cline CLI | NDJSON from `cline --json`. Storage unknown. | `--yolo` skips approvals. | [README.md](https://github.com/cline/cline/blob/main/apps/cli/README.md) unverified, 2026-12-21 |
| OpenHands | Conversation events, SDK and REST server. Encoding unknown. | Docker or Kubernetes workspaces. | [README.md](https://github.com/OpenHands/software-agent-sdk/blob/main/README.md) unverified, 2026-12-21 |

### Ranking

1. OpenCode comes first for provider choice and the combination of policy controls, session export and programmable tool rejection. The biggest uncertainty is how much of the lifecycle a plugin can observe or block in v2. [providers.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/v1/content/providers.mdx) [cli.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/v1/content/cli.mdx) [policies.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/policies.mdx) [hooks.ts](https://github.com/anomalyco/opencode/blob/dev/packages/core/src/plugin/hooks.ts) unverified, 2026-12-21
2. Qwen Code comes second and looks like the smallest port. Its native event names, Markdown agents and JSONL sessions resemble the inputs WUWEI uses. Confirm child stop behavior and hook installation before counting on that overlap. [hooks.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/features/hooks.md) [sub-agents.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/features/sub-agents.md) [headless.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/features/headless.md) [introduction.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/extension/introduction.md) unverified, 2026-12-21

Keep two projects on watch.

- Goose has foundation governance and packaged command hooks. Check child completion and model selection per role. [LF](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation) [plugins.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/context-engineering/plugins.md) [subagents.mdx](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/context-engineering/subagents.mdx) unverified, 2026-12-21
- Hermes can block tool calls, but an observer at child stop may be too late to require a corrected report. Check whether each role can select a model. [hooks.md](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/hooks.md) [delegation.md](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/delegation.md) unverified, 2026-12-21

### Thinnest adapter candidates

- Try existing `SKILL.md`, MCP configuration and `AGENTS.md` first. Check discovery paths separately from file contents. OpenCode v1 lists several skill roots and a fallback to `CLAUDE.md`. [LF](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation) [skills.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/v1/content/skills.mdx) [rules.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/v1/content/rules.mdx) [AA](https://aaif.io/blog/from-skills-and-tools-to-portable-agent-plugins) unverified, 2026-12-21
- Keep the charter text shared. Compare Markdown model fields with the existing Codex TOML renderer before translating effort or tool grants. [agents](https://opencode.ai/docs/agents/) [sub-agents.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/features/sub-agents.md) [agents.py](https://github.com/taoq-ai/wuwei/blob/632f60567c26c91c1d8f51cfdc0f7afc3dacb897/cli/wuwei/agents.py#L21-L42) unverified, 2026-12-21
- Compare command hook stdin and decision output event by event. On OpenCode, try a TypeScript plugin that passes calls to the existing command and throws on refusal. Test whether `experimental.idle` can do any part of Stop. Prompt submission and child completion remain open. [hooks.ts](https://github.com/anomalyco/opencode/blob/dev/packages/core/src/plugin/hooks.ts) [README.md](https://github.com/anomalyco/opencode/blob/dev/packages/plugin/src/README.md) [hooks.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/features/hooks.md) [hooks.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/context-engineering/hooks.md) unverified, 2026-12-21
- For independent role runs, compare `opencode run --format json --agent` with `qwen -p --output-format stream-json`. Check whether the captured events prove the launch, role and final report before using them as evidence across different stores. [cli.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/v1/content/cli.mdx) [headless.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/features/headless.md) [hook.py](https://github.com/taoq-ai/wuwei/blob/632f60567c26c91c1d8f51cfdc0f7afc3dacb897/cli/wuwei/hook.py#L178-L205) unverified, 2026-12-21
- Refer to the structured question tool in shared instructions. Map `AskUserQuestion`, `request_user_input`, `question` and `ask_user_question` separately from confirming an answer. [hook.py](https://github.com/taoq-ai/wuwei/blob/632f60567c26c91c1d8f51cfdc0f7afc3dacb897/cli/wuwei/hook.py#L591-L604) [hook.py](https://github.com/taoq-ai/wuwei/blob/632f60567c26c91c1d8f51cfdc0f7afc3dacb897/cli/wuwei/hook.py#L741-L748) [tools.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/v1/content/tools.mdx) [acp-ask-user-elicitation.md](https://github.com/QwenLM/qwen-code/blob/main/docs/design/acp-ask-user-elicitation.md) unverified, 2026-12-21

### Risks

- Hook failure can let a protected action through. Goose defaults to allow on failure. Qwen portable hooks treat a nonzero exit as no decision. Exercise timeouts, malformed output and missing commands on every protected action. [hooks.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/context-engineering/hooks.md) [agent-plugins.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/extension/agent-plugins.md) unverified, 2026-12-21
- OpenCode changed plugin and server interfaces in v2. Qwen publishes frequent prereleases. Pin versions for comparisons and repeat the checks on upgrade. [migrate-v1.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/migrate-v1.mdx) [repo](https://api.github.com/repos/QwenLM/qwen-code) [releases](https://api.github.com/repos/QwenLM/qwen-code/releases) unverified, 2026-12-21
- Agent Plugins 1.0 covers skills and MCP. Do not assume hooks or agents travel with them. Qwen documents draft 1.1 hooks. The relationship to Goose's Open Plugins format is unclear. [AA](https://aaif.io/blog/from-skills-and-tools-to-portable-agent-plugins) [AP](https://agent-plugins.org/) [agent-plugins.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/extension/agent-plugins.md) [plugins.md](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/context-engineering/plugins.md) unverified, 2026-12-21
- Check licence files and contribution rules. Crush uses a source-available licence, Hermes metadata differs from its licence file and Pi restricts new contributors. [LICENSE.md](https://github.com/charmbracelet/crush/blob/main/LICENSE.md) [repo](https://api.github.com/repos/NousResearch/hermes-agent) [releases](https://api.github.com/repos/NousResearch/hermes-agent/releases) [LICENSE](https://github.com/NousResearch/hermes-agent/blob/main/LICENSE) [README.md](https://github.com/earendil-works/pi/blob/main/README.md) unverified, 2026-12-21
- Provider choice does not establish subscription rights or hook coverage. OpenCode's Claude Agent provider invokes Claude Code without loading its hooks. Check default login requirements and delegated tools independently. [claude-agent.mdx](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/claude-agent.mdx) [overview.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/overview.md) [sub-agents.md](https://github.com/QwenLM/qwen-code/blob/main/docs/users/features/sub-agents.md) unverified, 2026-12-21

## 2. Claude Code coupling inventory

Read at [632f60567c26c91c1d8f51cfdc0f7afc3dacb897](https://github.com/taoq-ai/wuwei/tree/632f60567c26c91c1d8f51cfdc0f7afc3dacb897).
This is a source inventory. “already mapped for Codex” means a shared contract
(`docs/design.md:498-501`) or an explicit Codex path exists. “Claude only” identifies
a specific spelling, format or behavior that still depends on Claude Code. Neither
label establishes that a run succeeded.

Run from the root at that commit. Count matching lines once per file.

```sh
git grep -n -E 'CLAUDE|claude|Claude|AskUserQuestion|SubagentStop|SubagentStart|PreToolUse|PostToolUse|SessionStart|UserPromptSubmit|transcript|subagent_type|hookSpecificOutput|permissionDecision|\.claude' -- 'cli/wuwei/*.py'
```

| File under `cli/wuwei/` | Lines |
|---|---:|
| `__main__.py` | 3 |
| `agents.py` | 2 |
| `evidence.py` | 4 |
| `gh.py` | 1 |
| `guards.py` | 6 |
| `hook.py` | 92 |
| `report.py` | 1 |
| `setup.py` | 19 |
| `sync.py` | 1 |
| `ws.py` | 5 |
| Total | 134 |

Bare Python filenames below are relative to `cli/wuwei/`. Ranges include both ends
and cover every hit, including comments and diagnostics. There are no grep exclusions.
The tables also include dependencies the pattern misses. For generated copies under
`.claude/wuwei/`, `.claude/agents/` and `.claude/skills/`, use the corresponding source
locations below. Tests and historical documentation are outside the inventory.

### Hook events and output JSON

| Location | Dependency | Coverage |
|---|---|---|
| `hooks/hooks.json:3-7`, `setup.py:31`, `hook.py:724-725`, `__main__.py:512`, `hook.py:850-864` | SessionStart, PreToolUse, PostToolUse, SubagentStop and Stop dispatch through stdin JSON and stdout JSON. No SubagentStart or UserPromptSubmit registration. | already mapped for Codex |
| `bin/wuwei:21-23`, `bin/wuwei.cmd:19`, `hook.py:800-819` | Launcher failure exits 2 on PreToolUse. Handler failures on protected calls return a denial. The handler receives `hook.codex()` output. | already mapped for Codex |
| `hook.py:26-55`, `hook.py:759-764`, `hook.py:794-799`, `evidence.py:51` | `hookSpecificOutput` carries hookEventName, additionalContext, permissionDecision and permissionDecisionReason. Evidence classification recognizes the decision field. | already mapped for Codex |
| `hook.py:113-149`, `hook.py:275-296`, `hook.py:794-795` | Stop recursion flag and top-level block decision with reason for continuation or report correction. | already mapped for Codex |
| `hook.py:516`, `hook.py:550`, `hook.py:561-590` | PostToolUse context for unconfirmed jobs, plan sessions, PR gaps and reply receipts. | already mapped for Codex |
| `hook.py:672`, `hook.py:696-723` | SessionStart orientation, compact source, vendored skill lookup and Claude's 10,000-character cap. | Claude only |
| `scripts/hook_latency.py:36-46`, `scripts/hook_latency.py:76` | Benchmark payloads and plugin environment. | Claude only |

### Tool names

| Location | Dependency | Coverage |
|---|---|---|
| `hook.py:40-45`, `hook.py:56-57`, `hook.py:65-92`, `hook.py:367-385`, `hook.py:530-550`, `hook.py:732-740`, `hook.py:830-839` | Agent and Task use `subagent_type`, prompt, model, effort and agentId. Spawn calls become Agent inputs or an unconfirmed launch. | already mapped for Codex |
| `guards.py:27`, `guards.py:623-625`, `hook.py:727-731` | Write, Edit, MultiEdit and NotebookEdit guard paths. `apply_patch` becomes Edit with file paths. | already mapped for Codex |
| `guards.py:547-553`, `guards.py:674`, `hook.py:525-529`, `hook.py:567-571`, `hook.py:837` | Bash command and stdout conventions. The tool mapper has no general shell rename. | Claude only |
| `guards.py:626`, `hook.py:551-556`, `hook.py:741-748`, `report.py:40` | AskUserQuestion guard, answer capture and refusal count. `request_user_input` answer IDs map to question text. Confirmation is separate. | already mapped for Codex |
| `hook.py:21`, `hook.py:35-39`, `hook.py:290`, `hook.py:674-676`, `hook.py:796-798` | SubagentHandback, permission modes, retry advice, delivery wording and SendMessage refusal. | Claude only |

### Transcript roots and formats

| Location | Dependency | Coverage |
|---|---|---|
| `ws.py:19-27`, `hook.py:150-156`, `guards.py:68-72`, `guards.py:104-110` | Account-derived PROJECTS (`.claude/projects`) and SESSIONS (`.codex/sessions`). JSONL reads check resolved paths. Write guards cover both trees. | already mapped for Codex |
| `guards.py:69-72`, `guards.py:107-110`, `__main__.py:239-244` | Project memory exception and idle check for user rows with human origin in project session files. | Claude only |
| `hook.py:7-25`, `hook.py:157-158`, `hook.py:221-244`, `hook.py:261` | Assistant content, token usage, last report, child JSONL and companion `.meta.json`. Match toolUseId to a parent Agent or Task tool_use outside sidechains and reject replay. | Claude only |
| `hook.py:159-205`, `hook.py:208-220`, `hook.py:245-265`, `hook.py:350` | Parent and child paths, native rollout metadata, fork and spawn evidence, final answer, SubagentStop and masked path recording. | already mapped for Codex |
| `hook.py:551-560`, `hook.py:591-627`, `hook.py:673`, `hook.py:803-810` | Pending answers require matching AskUserQuestion tool_use and tool_result rows. Stop can wait for writes. Translating the question alone cannot prove a Codex answer. | Claude only |
| `hook.py:777-783` | Enqueued task notification markup, cleared queue entries and hand-back text. | Claude only |
| `hook.py:750-758`, `hook.py:784-795` | Native final-answer message check before delivering a kept report. | already mapped for Codex |

### Plugin manifest and CLAUDE_PLUGIN_ROOT

| Location | Dependency | Coverage |
|---|---|---|
| `.claude-plugin/plugin.json:1-28`, `ws.py:42`, `hooks/hooks.json:3-7` | Manifest, icon, version read and `CLAUDE_PLUGIN_ROOT` in shell and Windows commands use the shared plugin layout. | already mapped for Codex |
| `.claude-plugin/marketplace.json:1-14`, `scripts/build-release.py:13`, `release-please-config.json:27-32` | Marketplace source, shipped directories and release version targets including the vendored manifest. | Claude only |

### Setup and settings

| Location | Dependency | Coverage |
|---|---|---|
| `setup.py:8-29`, `setup.py:101`, `setup.py:134-141`, `.claude/settings.json:2-88` | Merge allow, deny and ask entries, install cloud commands with CLAUDE_PROJECT_DIR and check permissions and hook activity. Init still merges these settings with the Codex option. | Claude only |
| `setup.py:35-48`, `setup.py:104-105`, `__main__.py:468`, `hook.py:705`, `hook.py:841`, `hook.py:850-852` | Cloud copy, skill migration, agent installation and suppression of the local vendored hook. | Claude only |
| `setup.py:50-60`, `setup.py:102-103`, `__main__.py:469` | `setup.codex_files()` writes TOML agents and translates Bash deny and ask prefixes into exec rules. It skips allow entries and edit rules. | already mapped for Codex |
| `evidence.py:13`, `evidence.py:29`, `gh.py:32` | CLAUDE.md prose exception, settings ownership classification and cloud restriction behind REST use. | Claude only |

### Claude CLI launches and environment

| Location | Dependency | Coverage |
|---|---|---|
| `hook.py:386-411`, `hook.py:457-516` | Claude parent Bash tool_use and tool_result prove a Codex companion launch. Job and rollout checks supply the other half. | already mapped for Codex |
| `hook.py:412-456`, `hook.py:508-516`, `hook.py:525-529`, `evidence.py:379` | The CLAUDE pattern recognizes `claude -p --agent wuwei:… --session-id` or a later `test -s` check. A Codex parent must match Claude project turns, agent setting, timing and report. | already mapped for Codex |
| `hook.py:93-105`, `setup.py:130-131` | Claude family matching and model floor. CLAUDE_CODE_SUBAGENT_MODEL and CLAUDE_CODE_EFFORT_LEVEL suppress corresponding advice and appear in doctor. | Claude only |
| `sync.py:16`, `hook.py:850-864` | CLAUDE_CODE_REMOTE selects remote operation, including restore on SessionStart and push on Stop. | Claude only |

### Generated agents and skills

| Location | Dependency | Coverage |
|---|---|---|
| `agents.py:15-29`, `agents.py:44-54`, `__main__.py:416-420`, `agents/allowlist.json:2-9`, `agents/*.md:1-9` | Build and drift check for eight Markdown roles. Frontmatter sets Claude tool names, model ID and effort. Charter text follows the generated header. | Claude only |
| `agents.py:30-42`, `setup.py:53-55` | `agents.render_codex()` reuses charter bodies, maps model families and emits TOML reasoning effort without the Markdown tool list. | already mapped for Codex |
| `skills/*/SKILL.md:1-4`, `skills/wuwei-run/SKILL.md:48-55` | Shared skill discovery and explicit question tool alternatives. | already mapped for Codex |
| `skills/wuwei-close/SKILL.md:14`, `skills/wuwei-rules/SKILL.md:14`, `skills/wuwei-rules/SKILL.md:92-100`, `skills/wuwei-watch/SKILL.md:29-35` | CLAUDE.md, vendored charter path, scheduling tools and optional Sonnet frontmatter. | Claude only |

### Charter wording

| Location | Dependency | Coverage |
|---|---|---|
| `charters/_common.md:78-79`, `charters/builder.md:46-48`, `charters/planner.md:24-25`, `charters/planner.md:57`, `charters/planner.md:69-72` | Auto mode, SubagentHandback, Agent calls, Bash and SubagentStop instructions. | Claude only |
| `charters/planner.md:72-83` | Native Codex and companion evidence instructions alongside Claude gate handling. | already mapped for Codex |
| `charters/planner.md:147-181` | Claude model IDs, escalation order, independence, effort floor and environment precedence remain literal in shared prose. | Claude only |
| `charters/_gate.md:21`, `charters/_gate.md:41-42`, `charters/builder.md:60-63`, `charters/planner.md:94`, `charters/shepherd.md:7-8`, `charters/shepherd.md:64`, `charters/steward.md:25`, `charters/steward.md:39-40`, `charters/steward.md:57` | CLAUDE.md references, Bash call boundaries, cloud GraphQL limits and project skills under `.claude/skills/`. | Claude only |

## Measurements 2026-12-22

These results update the earlier survey above. OpenCode v2.6.6 ran on Linux 7.0 arm64
with Landlock ABI 8, Yama scope 1, private home and XDG directories. A local scripted
OpenAI-compatible endpoint selected calls and recorded requests. A cloud run repeated
the A4 shell pair. The results describe those fixtures. The [release tests](tasks.md)
must establish the WUWEI integration. See also the [first spike][first-run] and the
[separate ACP tests][acp-run] on #1363.

### A. Approval and execution

- A1. Wildcard ask missed worktree and session actions. Deny first removed those tools
  except worktree removal under edit. Default MCP Code Mode exposed computed code.
  Explicit servers with `codemode:false` exposed names and arguments.
- A2. With bridge, server and tool code together, a rejection could lose to a competing
  approval and apparent assistant text could enter the stream. Planner files stayed
  protected. Restricting only the shell missed a server helper. Direct HTTP with TCP
  limits held for the shell pair but the permission event lacked the full command.
- A3. Project config could start processes. Disabling it and using read-only global config
  with policy denies for auto, save and plugin use held against the tested role, plugin,
  reload and stored grant changes. Higher-priority integration settings remain untested.
- A4. Keeping the ACP bridge outside and restricting the server and descendants with
  Landlock files, TCP and scopes plus seccomp held against the tested shell, helper and
  MCP cases. Landlock alone left local sockets and alternate transports open. Shell,
  edit, write, explicit MCP, subagent and late child shell produced full requests,
  zero effects on reject and one on allow once. The bridge relied on undocumented
  executable lookup. Server secrets, allowed-port services, UDP and DNS remained exposed.
  Cache loading, database event integrity and outside preview reads still need controls.

### B. Interactive planner

B1-B6 found instruction and skill discovery, an idle continuation and background launches.
A loaded plugin could veto tools, including nested calls. Project changes could remove it
silently. A form reply lacked authenticated identity. A second client could lose the decision
race. Stopping the process that owned the server stopped the session.

### C. Headless seats

- C1. With deny first, the wire inventory was exactly `glob`, `grep`, `read`. Forced shell,
  write, skill, execute and configured MCP names were unavailable. Tool errors could exit 0.
  Provider failure, even mid-run, and unknown agent exited 1. Timeout and signals produced
  empty streams and nonzero exits. There was no result event. Final text shared the
  `messageID` of the last `step_finish` with `reason:"stop"`. The stream lacked role, model
  and effort. A high variant reached the provider request. Stdin delivered the brief.
  Omitting `--title` sent the brief again to name the session.
- C1 helper trace. A cold grep downloaded ripgrep, Git on PATH ran discovery and three
  local providers probed loopback by default. With project config, watcher, model fetch, local provider plugins,
  snapshots, LSP, formatter and updates disabled, pinned rg and Git off PATH,
  only the provider and run server received connections. No snapshot, watcher, language
  server, formatter, pty runtime or npm process was observed with those settings.
- C2. The harness rejected external home, state and proc reads. With its path rule opened
  for a control, Landlock still protected home and state. A link escaped the harness rule
  alone. The runtime needed proc access. Status was readable and the harness rejected
  `/proc/self/environ` as binary. The kernel allowed that file. No network restriction.
- C3. A child export passed the initial prompt check but reading a source file brought
  root and nested `AGENTS.md` into instructions. With a sibling export and a scoped
  external-directory grant, neither turn picked up those instructions, `CLAUDE.md`,
  skills or project config. The tool list stayed fixed.
- C4. Rootless Podman 4.9.3 ran `opencode run --auto` with read-only root, dropped
  capabilities, no new privileges, scratch storage, a remote-free clone and no external
  interface. A Unix socket relayed one model endpoint. No publication credentials were
  visible. The builder wrote, committed and returned a bundle that verified and fetched.
  Resource limits, TLS, relay-side key insertion and hostile bundle checks were untested.

### D. Planner observations

D1-D2 found that the location-specific plugin registry and a canary reflected current
activation, including removal mid-session. Neither predicted the next call. Standalone
runs lacked service registration. D3 found nested harness environment markers ambiguous.
D4 saw raw inputs and session IDs before execution. Parent and directory needed a lookup.
A same-user stamp could be forged and throwing after execution made a success look failed.
D5 saw one duplicate skill, with the agents directory winning. Host work is independent
of the headless seat.

### E. Long shell calls and final text

On v2.6.6 the `shell` schema gives a 120 s foreground default and a 600 s
maximum. In a scripted 135 s run the tool completed at 120 s with running
metadata and no exit code. The eventual result arrived as a user message.
The standalone stream included a stop, `background_wait`, another turn and
another stop. A completed probe could report exit 1 or 3. An unknown tool
reported an error. Preserve those distinctions in [S5](tasks.md#build-order).

In E1 both standalone and interactive runs got a single
`execute.after` at the move with outer status completed, metadata running and
null exit code. Later `shell.exited` and the user message supplied no second
after. Alongside running jobs a short foreground call still gave completed
metadata, explicit exit and output. Require both `result.metadata.exit` and
`result.output.exitCode` zero on join, completed status at both levels and
`truncated:false`. A synthetic wake-up cannot prove completion.

In a separate rootless fixture with a scripted TLS endpoint the client sent
`max_completion_tokens`. Once accepted, two roles showed `glob`, `grep`,
`read` and `shell` on the wire. The reviewed grant name Bash did not enable
the tool verbatim. Ordinary tool output remained tool data, but replacing the
in-box model endpoint could produce an apparent final answer with a clean exit.
Require the host's independent upstream digest. The earlier launcher also left
a box running on SIGTERM. Repeat the controls against the revised implementation.

[first-run]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868
[acp-run]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7920048342

## Publication replay

On 2026-12-22 Git 2.43.0 pushed a full OID to one branch of a disposable local
bare repository. A trusted pre-push hook required one row matching new OID,
destination and advertised old OID (forty zeros for creation). Creation and
fast-forward succeeded. Creation at the assigned base before push and a no-op
with no update row failed in the hook. In separate runs the test advanced the
destination to an intermediate ancestor or created it at the base from inside
the hook after advertisement. Both pushes failed at the receiver's ref lock.
This exercises [the transaction](contracts/harness-adapter.md#publication) on
local Git only. The import checks and production transport still need B2.

## Reference command run 2026-12-22

A cross-check extracted the Python block from [podman.md](podman.md) and ran it
unchanged on Linux arm64 with rootless Podman 4.9.3, OpenCode v2.6.6, a scripted
TLS model and a synthetic key. The image was a local import of the harness, Git,
a shell and a Python stand-in for socat, without rg. Every job started from an
empty jobs folder through `prepare`.

First, the command as proposed at 5cfc13d:

- Every model request got 403 from the relay, because the client sends
  `max_completion_tokens`. With that field allowed the run completed.
- The shell tool is named `shell`. A config allowing `bash` gave the wire list
  `glob`, `grep`, `read`.
- Started inside the clone, a read next to a nested `AGENTS.md` put that file
  into the next request as instructions.
- Frames printed on tool stdout and stderr stayed tool output. The tool process
  had its own pipe and no protocol descriptor. A non-zero exit was a completed
  tool event with its exit status, never a failed one.
- A tool process could write lines into the harness's output through the
  process table, and could read the local server's credential there.
- A tool process could replace the in-box forwarder and answer as the model.
  The harness emitted a well-formed final message, clean stop and exit 0, with
  one upstream request seen by the host.
- A shell call over its foreground wait (120 seconds by default, capped at 600)
  returned as completed without an exit status. Its result arrived later as a
  user message, followed by a `background_wait` event and a second final answer.
- SIGTERM to the launcher left the box running. `/etc/hosts` in the box named a
  host address. `/dev/shm` was read-only. `podman inspect` did not list a volume
  added by `containers.conf`.

Then the revised command, 34 checks, all passing:

- One builder and one gate end to end. The builder committed and returned one
  bundle that verified on the host. Both final texts hashed to the relay's digest.
- Gate: four tools on every request, effort and policy on every upstream request,
  start in the empty folder, read, glob and shell reaching the clone, no
  instruction text from the pull request, no hosts file, writable `/dev/shm`,
  6 GiB memory limit, read-only root and inputs, no `/out`, no egress.
- Relay refusals: unlisted field, non-function tool, other or missing effort,
  other model, non-streaming request.
- `prepare` refusals: `bash` as tool name, a wider tool list, a gate config
  without the clone rule, a link in the config, a head that does not descend
  from the base, a reused job folder, a jobs path too long for the socket.
- Run refusals before READY: wrong role, head, model setting or profile digest,
  changed `profile.json` or launcher without new qualification. After READY: a
  brief with another digest, with no model request.
- A volume from user `containers.conf` was not applied. A mount added to the
  launcher on purpose ended the box with status 97 before any model request.
- SIGTERM to the launcher removed the box.
- With the in-box fake model the stream was clean and carried the forged text.
  No digest matched it.

Not run: OpenRouter or any live provider, a production image, real socat, rg,
SELinux, a quota, a supervisor for a killed launcher, a real charter, and a
forged write to the output handle placed after the real final answer.

## S4 exchange prototype, 2026-12-25

The Linux stand-in took 70 ms to prepare, print READY, receive 1,000,000 bytes
and return stdout and stderr separately. With one 400 ms deadline, 1 MiB of
combined output and 100 ms of grace, elapsed times through reap were 405 ms
for stalled prepare, 405 for stalled launch, 506 for ignored TERM, 61 for early
stdout close, 68 for stderr overflow, 405 for unread stdin and 58 for TERM
to the caller. One run each, without containers.

The exchange alone took 83 physical Python lines including imports. Allow 79
after reuse, plus the [plan's](plan.md#constitution-and-runtime-budget) 46 for
qualification, doctor and staging, 12 for provider config, 11 for seat records
and 3 for the head repository check. That puts S4 near 151 lines, above 140.

## Scope of the evidence

C1 measured three readers. C4 measured an auto-approved builder. The
[run above](#reference-command-run-2026-12-22) measured the four-tool profile,
a gate's output channel and the [reference command](podman.md) against a
scripted model. Nothing has measured live OpenRouter behavior. The [credit standard](plan.md#credit-standard)
is a comparison with existing gate guarantees. A2 remains a warning against
claiming hostile-code attribution. Run [both live suites](tasks.md#release-checks)
before enabling any pin.
