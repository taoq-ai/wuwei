# Implementation Plan: Defer to GitHub

Use the existing GitHub CLI adapter and JSON cache in Python 3.11+. Resolve active branch rules
to their ruleset details. Use classic protection as a fallback. Only explicit no-bypass evidence
opens the guard. Use the existing Git and gh argument readers when selecting the target.

Inspect branch existence live for the first push. Add `wuwei init --rulesets` so workspace
bootstrap and vendoring can still run offline. Setup makes a create-only request after checking
for existing rulesets and branches.

Keep existing harness policies in user settings. Move the generated static admin refusal into
the hook, where it can read policy. Keep the 4,400-line runtime budget and refresh the vendor
copy. Run the route corpus on main and the feature branch with identical fixtures and compare
the complete reasons.
