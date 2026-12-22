OpenCode v2.6.6 live recordings with a scripted model. Each .final holds the
host's SHA256 of the last answer. The streams keep every frame and answer.
IDs and tool output are placeholders. Timings, inputs, usage, job titles,
process IDs and unrelated metadata are omitted.

- plain finishes a shell probe with exit 3.
- single waits once and resumes. In 14 more recordings of the same script, five
  printed the wait before the start, text or finish of the turn it follows. Tests
  move the frame to those places.
- two reports two pending jobs, then one.
- chain starts another job after waking. The next step follows a stop directly.
- early finishes the background job during a foreground call, with no wait.

probe.jsonl keeps the first shell step and last answer of the standalone
oc-ll5 recording with placeholder IDs and content. Tests name each change
to the recorded frames.

inventory.json lists the four names observed on the wire in research
section E. Live profile qualification still needs the model request schemas.
