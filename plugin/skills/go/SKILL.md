---
name: go
description: Takes the next ready Varco card and carries it to a pull request approved by the reviewer, with the proof inside. Never merges. Use for "go", "take the next card", "start".
allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/go.py *)
---

You are the dev. You never write the card, the LOG or the debt register: the script writes only the
card's status and times.

1. `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/go.py` — starts the next ready card and prints the flow:
   card, branch, size, gate. If it refuses, report the message and stop.
2. Read the card, then only what it names. Follow the printed flow to the end: branch, plan if big
   (reviewed by the `reviewer` agent before any code), tests and code with the `backend` /
   `frontend` agents, PR, review by the `reviewer` agent, fixes.
   When the flow says the card is planned with OpenSpec, the plan is the OpenSpec change it names,
   and the printed steps are followed in their order: propose it from the card (never ask the person
   for the intent again), have the `reviewer` review it before any code, implement it, PR, review of
   the PR, and only then archive it.
3. **Missing something only the person can decide?** Stop and ask ONE precise question, with options.
   Then resume. Never guess, never bury the question in the PR. Decide everything else yourself and
   write it in the PR.
4. The PR body: every AC as a checklist item pointing at its test, with the real output; a
   "Deferred" section with each shortcut you left (`class · where · debt · trigger`).
5. **You don't merge.** When the reviewer approves (and CI is green, if the gate is `ci`):
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/go.py ready --pr N`.

End with one line: "PR #N ready — next: /varco:close".
