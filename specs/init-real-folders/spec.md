# Init writes only into real folders of the workspace

Before its first write, init checks each folder it writes and each file and folder it reads in `.wuwei`. If one leads outside the workspace, a file occupies a folder's place, or a file holds contents init cannot use, it stops with one line naming that path. Older day files are read when the upgrade reaches them. A file init does not use does not stop it. Running init again keeps the same workspace.

`--opencode` also writes OpenCode's own plugin file in the user's configuration folder, because the option asks for it. Nothing else is written outside the workspace.
