# Plan

Read the branch file token by token and take every `repo-settings` entry out of the top-level `allow` list, with its comma. Every byte outside that list stays, so no setting has to be written again. Reading tokens has no depth or number limit, so a config that one reader cannot parse is handled like any other. Keep the fetched digest for the existing push comparison.

Assumptions: The entry also leaves a file that no reader can parse, since a later repair would bring it back. The rest of such a file stays for the existing diagnostic. Revisit if the config stops being TOML.
