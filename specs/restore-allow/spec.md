# Restore a workspace

Only the owner can opt this clone into repo-settings.

- Session start leaves that entry out of a restored config and says so once. Other entries and settings survive.
- Two pull and push cycles keep a local opt-in.
- The first push sends the restored config. Later syncs agree without repeating the note.
- Without that entry the branch bytes arrive intact.
- In a config this Python cannot read as UTF-8 or parse, nobody can tell which list the word is in. An underscore replaces it wherever it stands, comments and other keys included. Every other byte stays. A config over 16 KB counts as unparsed. A stray byte or a control character other than a line feed inside the word or its escapes does not hide it.
