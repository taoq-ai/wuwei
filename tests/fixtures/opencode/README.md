OpenCode v2.6.6. probe.jsonl retains the first shell step and last answer of
the standalone oc-ll5 recording. IDs and content are placeholders. Timings,
snapshots, usage, inputs and unrelated metadata are omitted. running.json
retains the shell status and truncation fields from the r1run after event.

The plain case takes the last step. The wait case inserts a background
turn following the sequence in research section E, using the running metadata.
The wait envelope is reconstructed because the hook log omits stdout.
Repeated waits repeat that turn with fresh IDs. Other tests name the change
to the replay in the test or parameter.

inventory.json lists the four names observed on the wire in section E.
The recordings do not include the model request schemas. The list alone
cannot qualify a live profile.
