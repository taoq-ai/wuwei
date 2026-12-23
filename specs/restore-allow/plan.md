# Plan

If this Python parses the branch file, read it token by token and take every `repo-settings` entry out of the top-level `allow` list, with its comma. Every byte outside that list stays, so no setting has to be written again. If it cannot parse the file, take the word out everywhere, in any TOML spelling, and run once more for a word that the first removal joined. Keep the fetched digest for the existing push comparison.

Assumptions: A file this Python cannot parse may be read by a newer one, or repaired by hand later, and either would bring the entry back. Losing the word in a comment or another key of such a file is the smaller harm. Revisit if the config stops being TOML.
