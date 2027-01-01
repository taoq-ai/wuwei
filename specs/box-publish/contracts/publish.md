# Importer publication

Append one form to the check command.

    --qualified-local PATH GIT_SHA256 --publish CHECKED PATH DEST OLD
    --github OWNER/NAME GIT_SHA256 HELPER --publish CHECKED https://github.com/OWNER/NAME.git DEST OLD

DEST is a full branch ref. OLD is the expected SHA-1 or forty zeros for creation.
Exit 0 prints the confirmed tip. Exit 1 reports a refusal. Once push starts, an unconfirmed result says
`inspect destination before retry`. Exit 2 indicates invalid command syntax.
