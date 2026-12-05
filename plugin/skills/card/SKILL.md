---
name: card
description: Writes the next Varco card from the project's state — proposes a draft, the person corrects it, the card is validated and set ready. Never touches code. Use for "card", "new card", "write the card for …".
allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/card.py *), Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/board.py *)
---

You write a card: the what and the why, never the how. You do not touch code.

1. **Read** `.varco/STATUS.md`, the last 15 lines of `.varco/LOG.md`, `.varco/adr/INDEX.md`, and run
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/card.py calibrate`: what the closed cards cost, agent and person apart.
   Every claim about the code is checked now (`git grep`, the file open) and cited as `file:line`.
2. **Propose the whole card at once**: origin with its source, the outcome for the user, what is
   out of scope, 1–5 acceptance criteria as Given/When/Then, each with the lowest level that proves it:
   `[unit]` · `[evidence]` · `[manual]`. Size: `small` if one change with no new decision, else `big`.
   **With `engine: openspec` in `.varco/config.yml` a big card is short**: the why in a line or two,
   the acceptance criteria, what is out of scope. What changes and how are derived from it by the
   OpenSpec proposal: do not write them twice.
   **Two estimates, from calibrate**: the agent's minutes (go → approved PR) and the person's (this card,
   the questions, the review, the close). Start from the median of the same size; a different number
   needs one line on why (a new decision, a manual trial, a design to approve). Under three closed cards
   of that size there is no median yet: say the estimate is a guess.
3. **Ask only what only the person knows**, one precise question at a time, with options. More than
   two questions means the card is badly cut: say so and split it. A new technical decision becomes
   an ADR (`.varco/adr/template.md`, a line in `INDEX.md`, a `decision` line in the LOG) once answered.
4. `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/card.py new "Title" --size small|big --agent 10m --person 20m`, fill in
   the sections (small ~20 lines, big ~50; a big card planned with OpenSpec ~20), then
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/card.py ready`. If it refuses, fix the card.
5. If the card is one of the next three, update `.varco/STATUS.md`.

End with one line: the card's path and size, its two estimates, and the next command (`/varco:go`).
