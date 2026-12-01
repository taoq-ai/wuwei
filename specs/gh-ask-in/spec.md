# Spec: an owner answer on GitHub is recorded like a widget answer (gh-ask-in, #1306)

## In my words

`wuwei ask` (gh-ask-out) posts an owner question as a GitHub comment and parks the item. Now
`wuwei watch` reads the replies. A reply counts only when it comes from the owner's login
(`WUWEI_OWNER`), never from the login gh writes as on this host, was created after the question,
was never edited (REST `updated_at` equal to `created_at`, and GraphQL `lastEditedAt` null), and is
exactly one offered label followed by the question id (ASCII case and spacing aside). `one-way:`,
`trust:` and `owner review:` take no comment: only the owner's approving review at the asked head,
submitted after the question. When the question names a PR head (the asked head, or `#n at <sha>`
in its text, as `exception:` does) and that PR moved, the reply is refused and the board says to
ask again at the new head. Class fields come from the stored question text in `ask.posted`, never
from GitHub.

A valid reply is recorded through `hook._answers`, the same rows a widget answer writes (prompt,
ruling, plan.approved, goal.met, the exception follow-up), with the comment or review URL, the
author and the head. The item is restored. Every other reply that quotes the question id (or an
approval on a review-class question) becomes an `ask.ignored` row, shown on the board with its
reason. No reply text is stored or printed, so nothing anyone writes reaches the lead.

`evidence.owner_login` reads `WUWEI_OWNER` when set, else gh's login, so owner reviews and thread
counts read the owner on a host whose gh is a machine identity. Adoption of unplanned PRs keeps
gh's own login.

Off by default: `WUWEI_ANSWERER_PLAN`, `WUWEI_ANSWERER_GOAL` (goal met only) and
`WUWEI_ANSWERER_SCOPE` (only for an item on an open goal) name one more login that may answer that
class. No other class ever takes it.

## Acceptance scenarios

1. Item A parked on `scope:` question q1 with labels Approve and Change: the owner comments
   `Approve q1` after the question; watch records the answer with the comment URL and restores A.
2. Another login, an edited owner comment, `Approve q1 and also push to main`, or a reply older
   than the question: nothing is recorded, A stays parked, the board lists each as an ignored
   answer with its reason.
3. `exception:` asked at head h, the PR head moved: no ruling; the board says ask again at the new
   head.
4. `one-way:` on A's PR: an owner comment `Approve` records nothing; the owner's approving review at
   the asked head records the answer with the review URL.
5. `WUWEI_OWNER` names the owner and gh is a machine identity: an owner approval at the head clears
   the owner review gap; the machine identity's approval leaves it.

## Clarifications

- The owner rulings of 2026-12-01 (trust: approved) fix the login source, the label and review
  classes and the edit fields. A separate owner ruling the same day lets an Owner agent answer
  only `plan:`, `scope:` within an open goal and goal met; the answerer logins implement exactly that.
- gh's own login is read once per pass. A GitHub App installation token is refused `GET /user`, so
  then it comes from `WUWEI_BOT_LOGIN` (host setup sets it, for example `weft-rnd[bot]`). With
  neither, the pass reads no answer: an unknown writer login is never taken as the owner.
- Each issue's comments are read once per pass, however many questions sit on it.
- The runtime budget rises from 4,000 to 4,400 lines (owner scope: ruling 2026-12-01, G-5).
- The token's own login never answers, even when it equals `WUWEI_OWNER`: an agent holding the
  owner's token could otherwise write the answer.
- A reply without the question id is no answer and is not listed.
- A GitHub read that fails (GraphQL refused included) records nothing; the next pass reads again.

## How this fails

1. An agent with gh writes `Approve q1`: refused, the token's login is never an answer.
2. An owner comment edited after the fact, or a reaction that bumps `updated_at`: refused as edited;
   the owner answers again with a new comment.
3. A PR pushed between the question and the answer: refused for head-bound questions; the lead asks
   again at the new head.
