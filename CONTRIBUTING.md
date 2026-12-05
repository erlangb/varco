# Contributing

Varco changes only through something a real project learned: a card where a rule was missing, a
piece that got in the way, a measurement that disagreed. Open an issue with the project, the card,
what happened and the evidence. No change on a hunch.

- **Every piece earns its place.** If you can't name the real card that used it, it goes. It comes
  back when a card needs it, with that card as the proof.
- **Weight limits.** Rules for the agents: one page. Each command: an instruction file read in a
  minute, plus a script. A small card: 20 lines; a big one: 50. One language: English.
- **The scripts are stdlib Python 3.9**, no dependencies.
- **Stacks stay out.** The stack is written by each project in its own `AGENTS.md`.
- **Tests**: `python3 -m unittest discover tests`. The time rule lives in `plugin/scripts/timing.py`: change it with a test.
- Every change gets a line in `CHANGELOG.md`.
