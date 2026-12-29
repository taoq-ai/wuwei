# Require an independent approval (WUWEI-REQUIRE-APPROVAL)

With the setting on, no merge goes through WUWEI unless another user account with write access, not the author's and not the configured bot's, approved the exact head.

## Acceptance scenarios

1. With the option on, name the missing approval if no eligible account approved
   the full head. Exclude the author, the login in `WUWEI_BOT_LOGIN`, accounts
   GitHub does not mark as `User`, and stale or superseded approvals. This applies
   to releases and to requests to enable auto-merge.
2. A qualifying latest review clears only this gap. Owner review rulings do
   not count. The usual exact exception applies to manual merges.
3. Refuse if reviews or the author cannot be read. Skip a reviewer whose write
   access cannot be verified. One verified approval suffices in either order.
4. Without the option, keep the same decisions and host calls.
