---
name: init
description: Adds Varco to the project open in Claude Code — creates .varco/ and only the files that are missing, never overwriting one — or creates the project in an empty folder. Use for "init", "add Varco to this project", "set up Varco".
allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/init.py *)
---

You set Varco up in this project. You do not touch the product's code, and you do not commit in the product.

1. `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/init.py` (add `--name "Project name"` if the person gave one).
   If it refuses, relay its line and stop.
2. Show what it created and the "To do by hand" list as printed. For a file that already existed (AGENTS.md,
   CLAUDE.md, the PR template, .claude/settings.json), offer the lines to add, read from the template path the
   script names: the person decides, you never overwrite their file.
3. If the product already has code, propose the `AGENTS.md` sections that are still empty — the stack, the
   checks run before every PR, the zones table (which folders `backend` and `frontend` write) — from what the
   repository shows (`file:line`). The person corrects them; then you write them.

End with one line: what is left to do by hand, and the next command (`/varco:card`).
