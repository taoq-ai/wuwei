# Spec: item-less questions for other tools: --repo, --key and wuwei answers (WUWEI-ASK-KEY)

## In my words

A tool outside WUWEI (taoq-ai/weft#102) wants to put an owner question with no plan item on
GitHub once, and later read the owner's answer. Today it can only do that by reading the ledger's
`ask.posted` and `prompt` rows, which are WUWEI's internal format. This change gives it three
documented pieces instead:

- `wuwei ask --repo owner/name` posts an item-less question on that configured repository, not on
  the first entry of `repos`.
- `wuwei ask --key <string>` posts at most once per key. A second call with the same key prints the
  first question's URL and posts nothing. Two callers at once still post one question: the check
  and the post run under one lock.
- `wuwei answers [--json] [--key k]` prints each item-less question with its key, URL, options,
  recommendation and the owner's recorded answer (label, time, author), or none.

Without the new flags `wuwei ask` posts the same comment, on the same place, and prints the same
line as 5.7.4. The docs say the ledger rows stay internal and tools use these commands.

## Acceptance scenarios

1. Two concurrent `wuwei ask --key k` calls post exactly one question, and both print its URL.
2. An item-less question asked with `--repo owner/name` lands on that repository whatever the
   order of `repos`.
3. When the owner answered an item-less question with an offered label, `wuwei answers --json`
   prints that label with the question's key; with no answer it prints null (none).
4. With no `--key` and no `--repo`, `wuwei ask` behaves as in 5.7.4.

## Requirements

- FR-1: `--repo` must name a repository in `repos`; any other value is refused and nothing posts.
  With an item, the item's own repository still wins.
- FR-2: with `--key`, the lookup of an `ask.posted` row carrying that key and the post itself run
  under one lock file in `.wuwei/cache` (local to the machine, never synced).
- FR-3: `ask.posted` rows also keep the recommendation and, when given, the key.
- FR-4: `wuwei answers` reads `ask.posted` rows with no item and the `prompt` row `wuwei watch`
  wrote for the same question id.

## Assumptions

- `--repo` is limited to `repos`: posting on any repository gh can reach would widen what
  `wuwei ask` may write. Overturned if the owner wants questions on unconfigured repositories.
- One lock file serves every key: keyed asks are rare, so serialising them costs nothing.
  Overturned if many tools ask at once.
- The key is unique per workspace clone; two machines syncing `.wuwei` could each post once.
  Overturned if tools ask from several machines.
- The `ask.posted` row gains `recommend` for every question. The row is internal; the comment,
  the output and the parking stay as in 5.7.4.
- `answers` prints a short text line per question by default and JSON with `--json`, like
  `wuwei status`.
