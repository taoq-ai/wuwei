# Plan

Check the incoming config in memory with the same reader the doors use. Remove only the list entry before the atomic write. Keep the fetched digest for the existing push comparison.

Assumptions: Malformed TOML stays byte for byte so the existing reader can report it. Revisit if restore gains its own validation policy.
