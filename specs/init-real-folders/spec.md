# Init writes only into real folders of the workspace

Before its first write, init checks each folder it writes and each file and folder it reads in `.wuwei`. If one leads outside the workspace, a file occupies a folder's place, or a file cannot be read, it stops with one line naming that path. Running init again keeps the same workspace.

`--opencode` also writes OpenCode's own plugin file in the user's configuration folder, because the option asks for it. Nothing else is written outside the workspace.
