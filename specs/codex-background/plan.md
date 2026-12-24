# Background builders on Codex

The planner measured CLI 0.179.0. Shell backgrounding lost the process
without a log. Keeping the shell open reached app-server initialization
and failed on a read-only Codex home. Neither probe measured escalation.

* The Claude Codex plugin's companion already writes board jobs. I read
  its task path in 1.0.6. It spawns a detached Node worker with the
  caller's environment. An approved external call should work with that
  plugin, Node and the right environment. Codex alone supplies no such
  script. I could not test escalation here.
* Choose a new session for a short Python supervisor of plain codex exec.
  Linux and macOS have session creation and file locks. Register a failed
  job before asking for escalation. Only the approved command can change
  it to running. Hold the job lock through completion so even a restart
  leaves evidence of interruption. Feed the file on stdin. Keep the
  builder's own permissions. Test with stubs and check live separately.
* A transient systemd user unit or launchd job could survive the shell,
  but needs separate commands and service environments, still needs a
  result writer and cannot record its own refused launch. Design only.

Windows keeps native builders and companion job reads. No detached launch there.
