# Plan

If this Python parses the branch file, read it token by token and take every `repo-settings` entry out of the top-level `allow` list, with its comma. Every byte outside that list stays, so no setting has to be written again. If it cannot parse the file, put an underscore in the place of the word everywhere, in any TOML spelling. The underscore keeps the letters around it apart, so they never form the word again. Keep the fetched digest for the existing push comparison.

Assumptions: A file this Python cannot parse may be read by a newer one, or repaired by hand later, and either would bring the entry back. Losing the word in a comment or another key of such a file is the smaller harm. Revisit if the config stops being TOML.
