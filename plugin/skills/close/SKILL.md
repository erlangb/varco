---
name: close
description: Closes the Varco card in flight — merges its approved PR, asks the person about the long pauses, records the deferred shortcuts in the debt register, updates LOG, STATUS and the board. Use for "close", "merge it", "we're done".
allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/close.py *), Bash(gh pr view *)
---

The merge is the person's decision: this is where it happens. You never touch code.

1. Read the card in flight (`.varco/cards/`, status `review`) and its PR (`gh pr view N`). If the card
   is not `review`, the PR is not approved yet: say what is missing and stop. If the script says an
   OpenSpec change is not archived, relay that line and stop: you do not archive it here.
2. **Deferred shortcuts**: take the PR's "Deferred" section and check it (complete? something
   important passed off as minor?). One row each in `.varco/DEBT.md`, with a new ID that is never
   reused and its fate: `open` (stays in the register) · `card` (becomes a card) · `settled`. In the
   LOG a single `debt` line pointing at the IDs. No deferred items → skip.
   **A criterion the work changed.** If the PR, or an ADR of this card, changed an acceptance
   criterion (a person's decision moved a threshold, dropped a case), do not rewrite the criterion:
   add one quoted line under the criteria, `> Closure: AC4 changed — <how>, <the ADR or the reason>`.
   Whoever rereads the card sees what was asked and what was decided.
3. **The person's time.** `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/close.py ask` lists what the register
   cannot tell: the pauses over the threshold, the agent stretches over an hour or with no end, and
   one line for other time (QA, thinking). Show the list as printed and ask for the minutes, line by
   line. Zero is an answer. Do not guess, do not insist: a line with no answer is left out.
4. `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/close.py --pause N=MIN … --agent N=MIN … --other MIN` with the
   answers given (none: no flags) — merges, closes the card, writes its times (agent; person measured,
   declared, unassigned; the two thresholds), logs,
   commits the process, rebuilds the board. Then, if the product is clean and on the card's branch, it
   switches to the main branch, pulls (fast-forward only) and deletes the card's local branch.
   Otherwise it touches nothing and prints one line with what is left and why: relay that line, and
   never force, stash or discard to get past it.
5. `.varco/STATUS.md`: shift "Next three", update the open decisions.

End with one line: what closed with its times (agent; person measured, declared, unassigned — never added together), where the product is now (main,
or what is left), and the next command.
