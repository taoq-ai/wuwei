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

The planner ran the live check at 11c2c1be on Linux arm64 with codex-cli
0.179.0. It exited 0. The board showed running after the shell ended,
then completed with a handoff. The settings file stayed byte for byte
unchanged. The joined stream also contained warnings, the settings banner,
brief, progress and token count. A path in the brief can look like a handoff
when the final answer contains none.

Follow the [non-interactive guide](https://developers.openai.com/codex/noninteractive/)
and [0.179.0 output processor](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/exec/src/event_processor_with_human_output.rs#L459-L503).
A daemon thread drains each unbuffered pipe. Each keeps 8 KiB and one
boundary byte to detect a partial word. Wait for the builder itself, then
allow one second per reader. An inherited descriptor cannot keep the job
running. Use stdout alone on success and stderr on failure, falling back
to stdout if stderr is empty. A marked question supplies no handoff.

At `1287d206` the planner's Linux live check retained just the answer and
left settings unchanged. This assumes only the builder writes to stdout.
A descendant can add output during the drain or lose later output.

A reader can fail to start after the builder has already begun work. On a
supervisor exception, register cleanup before trying to save the reason.
Send SIGKILL to the process group led by the supervisor on both write
success and failure. The supervisor holds the job lock until it dies.
This covers descendants in that group. Normal completion leaves them alone.

One encoder pads each record to 50,000 bytes for the worst JSON escaping.
A short overwrite restores the changed prefix. The board probes the lock
only for marked jobs and trusts the state after acquiring a shared lock.
The Linux and macOS CLI runs launch on the main thread, where it can install
a SIGALRM handler. Set a two-second alarm around the ordinary exclusive lock.
The handler raises ValueError to interrupt the wait. The command exits nonzero
and leaves the record alone, even for a second launch of a running job.
Cancel the alarm as soon as the lock is held, before registration or startup.
Only an exact match for the prepared record permits startup.
Offline rows also show companion status.
