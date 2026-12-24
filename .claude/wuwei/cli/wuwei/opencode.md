Run <executable> doctor alone first. Show the OpenCode hooks line to the owner.
If missing, failed or OFF, say "WUWEI doors are OFF" and stop this pass.
Load the wuwei-run skill and follow it here. Use wuwei ask on GitHub for every owner decision. Ignore local answers.
Run each WUWEI command separately and show any OFF warning. A seat start may
continue in the background. Use a short foreground wuwei seat join JOB for its receipt.

Start OpenCode and run /wuwei-run. Check the doctor OpenCode hooks line after each start.
If missing, failed or OFF, stop. A session can still switch the forwarder off with either install.
For GitHub decisions enable owner-on-github in allow and set WUWEI_OWNER. Use a distinct
authenticated writer for PRs. With one login keep it for the owner and use a GitHub App
as writer. Set WUWEI_BOT_LOGIN to its actual login if discovery fails.

<install>
Root installation needs all four parts. Only root may write these files and folders.
1. `/etc/opencode/opencode.json` as below, readable by the service's account, with the
   same absolute plugin path twice. The path is a folder that holds the forwarder as
   `index.js`. Keep provider keys out of this file. Name each provider in use with
   its settings and pin its `package` and the `package` of each of its models.
   Use only packages built into OpenCode, such as
   `@opencode/ai/providers/openai-compatible`: it loads any other from the user's cache
   without a check. OpenCode's own provider (`opencode`) cannot be used here, because
   its account names the server it takes settings from.
2. `opencode serve` started by root's service manager as an ordinary account, never as
   root, from a folder that root owns, never from the project. Clients connect with
   `--server` and a password.
3. The `opencode` program, the WUWEI CLI that the forwarder names and its Python belong
   to root. The service's `PATH` holds only folders that root alone can write, because
   the CLI takes the first `python3.x` it finds in any of them.
4. In that service, `OPENCODE_DISABLE_PROJECT_CONFIG=1`, `XDG_CONFIG_HOME` set to a
   read-only folder that already holds an empty `opencode` folder, and
   `OPENCODE_MODELS_PATH` set to a model file that root owns (`{}` when the managed file
   names every model). The project's OpenCode skills and `AGENTS.md` then stop loading,
   so the managed file names the instructions to read.

```json
{"plugins": ["<managed-plugin-path>"],
 "policies": [{"action": "plugin.use", "resource": "*", "effect": "deny"},
              {"action": "plugin.use", "resource": "<managed-plugin-path>", "effect": "allow"},
              {"action": "provider.use", "resource": "*", "effect": "deny"},
              {"action": "provider.use", "resource": "<provider>", "effect": "allow"},
              {"action": "integration.use", "resource": "*", "effect": "deny"},
              {"action": "integration.use", "resource": "<provider>", "effect": "allow"}],
 "providers": {"<provider>": {"package": "<package>", "models": {"<model>": {"package": "<package>"}}}}}
```
