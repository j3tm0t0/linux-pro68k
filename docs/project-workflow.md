# Project workflow

[Project #7](https://github.com/users/j3tm0t0/projects/7) is the source of truth for task status and priority. All repository Issues, including closed ones, stay registered.

| Status | Meaning |
|---|---|
| Backlog | Not yet executable, including dependency waits |
| Ready | Concrete work with prerequisites satisfied |
| In progress | Work has started in its own issue branch/worktree |
| In review | Implementation and validation are ready for review |
| Done | Completion conditions met; Issue closed and card retained |

Hi precedes Mid, which precedes Low. A blocked Hi Issue does not displace an executable task. Parent Issues aggregate their children; one active leaf per agent keeps progress legible.

The initial reconciliation used merged PRs #30 and #36 and their stored emulator evidence. Twenty-four completed Issues were closed and retained as Done. M1 still needs clean-volume verification (#4) and source/dependency documentation (#3). M4 still needs failure/retry checks (#20). M6 can start with controller work (#27); Linux disk recognition (#28) waits for #27, and persistent filesystem tests (#29) wait for #28.

The next Hi task is #4: reproduce the toolchain, userspace, kernel and loader starting from a new empty Docker volume. The following Hi task is #27. The Project remains editable as new evidence changes these priorities.
