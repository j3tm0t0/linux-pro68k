# Collaboration workflow

- Keep the project root checkout on `main`. Do not implement new changes or push directly to main.
- Create one issue branch and one worktree per agent, under `<project-root>/.codex/worktrees/<task-name>`. Do not place worktrees beside the project or in a global directory.
- Branch names should identify the issue or task. One agent owns each worktree and branch.
- Scope changes to the assigned issue and state dependencies in the PR. Never edit another agent's worktree.
- Each worktree must have separate build outputs, emulator config, disk copies, serial ports and container/volume names. Do not drive another agent's emulator or build concurrently against its volume.
- Put generated outputs in ignored `build/` and `artifacts/` directories. Preserve validated serial logs and screenshots as evidence with their conditions.
- Open a draft PR while integration is in progress. Mark ready only after relevant validation passes. Do not merge without the user's instruction.
- Treat kernel serial output, an init attempt and a working shell as distinct validation levels. Never claim emulation proves real-hardware operation.
- The canonical mission log is the GitHub Wiki. Keep facts, hypotheses, failed experiments and measured timings distinguishable.
