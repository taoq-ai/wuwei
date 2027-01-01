# Clean up a worktree after its merge

Merged work left its worktree and branch behind until someone cleaned up by hand. The session that made them removes both once GitHub confirms the merge, at the latest at close.

- A clean, idle worktree at the merged head goes, then its local branch. Ignored output the repository rebuilds does not keep it.
- A worktree with changed, hidden or ignored files, an unfinished Git operation or a seat still working there stays. The session names it and says why in one line.
- A missing folder is skipped silently.
- The main checkout, links, builder job folders and paths outside the workspace are never touched.
- A pull request closed without a merge removes nothing.
