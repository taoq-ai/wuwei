# Spec: an owner reply counts under a quote; questions come from the workspace's bot (wuwei-ask-reply-parse)

## In my words

On taoq-ai/zhe#4 the owner answered a `wuwei ask` question with GitHub's quote reply: the question's
lines under `>`, then `Proceed aefa821f`. `wuwei watch` reads a reply only when the whole body is one
offered line, so a quote reply never counts. After this change the reply's quoted lines (a `>` after
optional spaces) and blank lines are dropped first; what remains must still be exactly one offered
line with the question id, under today's case and spacing rule. Every other check (author, edit,
age, head) is unchanged.

The ledger row for that reply reads `from leoneperdigao, the login gh writes as here`: the session's
gh held the owner's own token, so `wuwei ask` posted as the owner and `wuwei watch` refused the
owner's reply as one gh could have written. The bot identity already has a setting: gh's own
`GH_CONFIG_DIR`. weft's agent-gh keeps the taoq-infra App's gh config at `~/.config/gh-agents`. With it
set, `wuwei ask` posts as the bot and `wuwei watch` reads the owner's reply. No new WUWEI setting.

## Acceptance scenarios

1. A reply that quotes the question and then says `Proceed <id>` is recorded as the answer.
2. A reply with any other text outside the quote (`Proceed <id>, thanks`, two lines, the label only
   inside the quote) is ignored as today.
3. With gh writing as the workspace's bot, `wuwei ask` posts the question as the bot, never as
   `WUWEI_OWNER`, and the owner's quote reply restores the item.

## Requirements

- FR-1: `_label` drops lines matching ` *>` and then applies today's full match; blank lines were
  already allowed as surrounding whitespace.
- FR-2: lines split on `\n` only, so a Unicode line separator between label and id still fails.
- FR-3: `docs/site/reference.md` names `GH_CONFIG_DIR` as the way to post as a bot, and the quote rule.

## Assumptions

- No WUWEI setting for a separate posting identity. A setting used only by `wuwei ask` would not
  have fixed zhe#4: watch refuses replies by the login gh writes as in the session, and that was
  the owner. Letting watch trust the owner's login while the session's gh holds the owner's token is
  a trust change for the owner to decide. Overturned if the owner wants ask and watch to use one
  identity apart from the session's gh.
- A quoted line inside the reply never carries the answer, even if it holds the offered line.
