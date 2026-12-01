# Spec: with owner-on-github, owner questions go to GitHub and their item parks (gh-ask-out, #1306)

## In my words

You want no owner question to reach a Claude session. When `allow` holds `owner-on-github`, the
session's question tool refuses every owner question and names `wuwei ask`. `wuwei ask` posts the
question as one GitHub comment: on the item's open PR, else on the item's own issue, else on one
pinned workspace issue (the only place for `plan:` and goal-met questions, which have no item). The
comment mentions the owner (`WUWEI_OWNER`) and holds the class, the recommendation, a question id
and the exact option labels. `one-way:`, `trust:` and `owner review:` go only on the item's open PR
and ask for an approving review at its head. The item parks with reason `owner: <class> <url>`, an
`ask.posted` row records the question, and the board shows the item as waiting on the owner with the
link. An infrastructure command (`tofu apply` and the like) is refused instead of asked, so its item
parks as an owner-run step. Without the entry nothing changes.

The comment is posted with whatever identity gh holds; it never claims to be the owner. Nothing read
from GitHub is trusted here: answers are read in gh-ask-in.

## Acceptance scenarios

1. With the entry, an AskUserQuestion holding a `scope:` question is refused, and the reason names
   `wuwei ask`.
2. With the entry and item A with open PR #n, `wuwei ask A "scope: ..." --option Approve --option
   Change --recommend Approve` posts one comment on #n holding the question id and both labels; A is
   parked with reason `owner: scope: <url>`; the command returns at once, so item B can start in the
   same turn.
3. A `plan:` or goal-met question with no item goes to the pinned workspace issue, created once and
   reused.
4. With the entry, `tofu apply` is refused with a hint to park it as an owner-run step; it never
   returns ask.
5. Without the entry, no route in `tests/fixtures/routes.json` moves between main and the head.

## Clarifications

- The item's issue is its id when numeric, or an `issue` field; a `#n` in prose never counts.
- The repository of the workspace issue is the item's repository, else the first configured repo.
- A question with a class but no `--option` is refused, except `one-way:`, `trust:` and
  `owner review:`, whose yes is an approval at the head. `--recommend` must name one of the labels.
- A seat may not run `wuwei ask`: it parks an item, which only the owner's session does.

## How this fails

1. The comment carries a secret or workspace content: `wuwei ask` runs the guard's leak check on the
   body and posts nothing when it trips.
2. The owner never sees the comment: the body opens with an @-mention of `WUWEI_OWNER`, and the
   command refuses to post when it is unset.
3. A second workspace issue appears each time: the issue number is kept in the `ask.posted` row and
   reused for the same repository.
