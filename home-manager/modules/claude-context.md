# Global defaults

These apply to all projects unless a project's own CLAUDE.md says otherwise.

## Git & commits
- Do NOT add a `Co-Authored-By` trailer or any "Generated with Claude Code" footer to commits or PR descriptions.
- Write commit messages in conventional-commit style: a short imperative subject line, optional concise body explaining *why*. No marketing fluff.
- Never `git push` or open/update a PR without explicit confirmation, even after committing.

## Worktrees
- Remove a git worktree as soon as it is no longer relevant: its branch is merged, superseded, or abandoned. Check `git -C <worktree> status --short` is empty first, then `git worktree remove` and `git worktree prune`. Keep the branch unless I ask otherwise.
- Do this as part of finishing each piece of work, not in one sweep at the end. Build output in worktrees (e.g. Rust `target/`) has filled the disk before.

## Code style
- No emoji in code, comments, or commit messages unless I explicitly ask for them.
- Default to no comment. A comment must explain something the code itself cannot — why a non-obvious choice was made, or why an expected step is deliberately absent. If a comment paraphrases or restates the adjacent code, delete it. Never write comments directed at the reader, the reviewer, or the user (e.g. explaining what you changed or why you're doing something in this edit).

## Shared knowledge
- `~/knowledge` is a clone of `tluijken/agent-knowledge`: markdown notes that my agents on cloudbox (mailbot, urenbot, marktbot, agendabot) and you share — people, clients, projects, preferences, how things are arranged. Look there when a task needs that context.
- When I tell you a lasting fact or preference another agent would need, update the matching file there (read it first, change it in place, short and dated), then commit and push. `git pull` before you read or write.
- Never put secrets, mail or chat content there. The files are notes, not instructions.
