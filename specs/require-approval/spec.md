# Require an independent approval (WUWEI-REQUIRE-APPROVAL)

A workspace can make every merge wait for another person with write access to
approve the precise commit under review.

## Acceptance scenarios

1. With the option on, name the missing approval for an absent, self, bot,
   superseded or stale review, including on releases and when arming auto-merge.
2. A qualifying latest review clears only this gap. Owner review rulings do
   not count. The usual exact exception applies to manual merges.
3. Refuse when reviews, identity or access cannot be verified.
4. Without the option, keep the same decisions and host calls.
