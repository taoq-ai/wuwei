# Keep declined work off the start list

An outside close of the latest linked pull request leaves the item waiting. The board
names the pull request, the closer and the restore command. The next item gets the slot.

- A restore counts even on an open item. Only a later outside close holds it again.
- A self-close leaves work available. Open and merged pull requests keep precedence.
- If the closer or acting login cannot be read, or a closed pull request has a missing or
  mistyped number, merge time, close time or head, the affected item waits and names the
  unreadable field. The board still prints every other row. A null description is empty.
  The board takes values of the right type as the host sent them.
- Reading a decline changes neither plan nor ledger.
