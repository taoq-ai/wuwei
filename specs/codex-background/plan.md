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

## Gate follow-up

The planner ran the live check at ae3ad83e on Linux arm64 with codex-cli
0.179.0. It exited 0. The board showed running after the launching shell
ended and then completed with the handoff. The settings file stayed byte
for byte unchanged. That check predates the combined output pipe.

The [non-interactive guide](https://developers.openai.com/codex/noninteractive/)
puts progress on stderr and the final reply on stdout. In
[0.179.0 print_final_output](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/exec/src/event_processor_with_human_output.rs#L459-L503)
the token count precedes the final reply. The
[normal exit path](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/exec/src/lib.rs#L1829-L1836)
then checks for errors and returns. Verify the joined stream on the next live run.

Reserve 50,000 bytes for the JSON envelope and up to 8,192 bytes escaped at
six bytes each. A short overwrite restores the changed prefix. A single pipe
bounds memory and avoids temporary output files. One lookbehind byte identifies
a cut word. Show the end of a masked failure and preserve the full retained
handoff. Read the marker before probing the lock. Only marked jobs use locks,
and only a free lock lets the board trust their status. A shared probe lets
several boards read the same result. Offline rows also show companion status.
