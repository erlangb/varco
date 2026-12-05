# Varco

A Claude Code plugin that delivers software with agents one card at a time, and measures what each card cost
in two separate counts: the agent's time and the person's.

![The board of a real project: twelve cards, agent and person time against their own estimates](docs/board.png)

*The board of one of the author's projects. Cards left of the line were measured with an earlier rule.*

## Why

With an agent, the clock stops meaning anything. While it works you may be reviewing its last diff, doing
another task, or making dinner. METR ran into this when it repeated its developer-productivity study in 2026:
developers found it hard to report time per task with agentic tools, because they worked on something else
while waiting ([METR, Feb 2026](https://metr.org/blog/2026-02-24-uplift-update/)).

Some rule has to decide which minutes are yours. METR's own transcript analysis counts a 10-minute window
when it holds a message you typed ([METR, Feb 2026](https://metr.org/notes/2026-02-17-exploratory-transcript-analysis-for-estimating-time-savings-from-coding-agents/)).
Varco uses a rule of the same kind, with its thresholds written on every card, and for the long pauses it
does what a register cannot: it asks you.

## Quick start

You need Claude Code with plugins, Python 3.9+ (standard library only), git, and the GitHub CLI `gh`,
authenticated. The project needs a GitHub remote named `origin`.

In Claude Code, once:

```
/plugin marketplace add erlangb/varco
/plugin install varco@varco
```

Then, in the project: `/varco:init`. On a repository that exists it adds `.varco/` and only the files that
are missing; it never overwrites one, and commits nothing in your repository. In an empty folder it creates
the project. If the product already has code, it proposes the stack and its checks for `AGENTS.md` from what
it reads; you correct them.

Write what the product is in `.varco/STATUS.md`, then:

| Command | Who decides | What happens | Ends with |
|---|---|---|---|
| `/varco:card` | you | proposes the next card with two estimates; you correct it | a card ready, no code touched |
| `/varco:go` | the agent | branch, plan if the card is big, tests and code, PR with the proof, review by a second agent | an approved PR, **not merged** |
| `/varco:close` | you | merges, asks about your long pauses, records the shortcuts left as debt | the card closed and measured |

When something only you can decide is missing, the command stops and asks one question.

## How time is measured

A hook writes a line to `.varco/sessions.jsonl` at each event of the session: when it happened and what
kind it was, never what was said. From that register, per card:

1. **The agent has its own count**: the time it works, its subagents included.
2. **Your time** is the pauses before your messages up to `pause_threshold` (20 minutes), plus the moments the
   agent works and you watch, up to `watch_threshold` (5 minutes).
3. **A longer pause is asked about at close**, one line each: how many of those minutes were work on this
   card. Zero is an answer; no answer stays unassigned. Your word is trusted.
4. **The two counts overlap and are never added together.** There is no total.
5. **Time is counted per card, not per session**: a minute counts once.

Both thresholds are in `.varco/config.yml` and written on each closed card. Change one, and
`plugin/scripts/measure.py --write` measures the closed cards again from the register.

The estimate is split the same way, agent and person, starting from what the closed cards of the same size
cost. The board (`.varco/board.html`) puts each count against its own estimate.

## The method, and who plans

The method is deliberately small, and the measure depends on it: a card is the unit that gets measured.

1. One card at a time. A card is self-contained: a fresh agent completes it reading only the card.
2. The proof is in the PR: every acceptance criterion points at its test, with the real output.
3. The review is done by a second agent, never by whoever wrote the code.
4. The merge is the person's decision.
5. Every shortcut left on purpose lands in `.varco/DEBT.md`, with a reason and a fate.

A small card is implemented directly. A big card needs a plan, and `engine` in `.varco/config.yml` says who
writes it:

- **`builtin`** (default): a plan in `.plans/`, reviewed by the `reviewer` agent before any code.
- **`openspec`** (experimental, tried on one card): the plan is an [OpenSpec](https://github.com/Fission-AI/OpenSpec)
  change derived from the card, reviewed against the card before any code, archived after the PR's review.

The measure is the same with either. Varco opens and closes the card itself; from an engine it needs only a
plan it can have reviewed and a sign that the plan is done (for OpenSpec, the archived change). OpenSpec is
the only engine today. Another one, such as Superpowers or Spec Kit, would be an adapter in the scripts.

## Known limits

- **The thresholds are chosen, not calibrated.** They come from one person's registers.
- **Work outside the session leaves no event**: a review on GitHub, a trial by hand. Declare it at close.
- **While the agent works past the watch threshold, your time is not counted**, even if you read every line.
- **Permission dialogs are not measured.**
- **The register is not versioned**: it lives on the machine that produced it.
- **Tried on one person's projects**: one card at a time, GitHub, squash merges.

## Reference

**Fields on a closed card**

| Field | What it is |
|---|---|
| `agent_measured` | the agent's working time, between `go` and the ready PR |
| `agent_raw` | the measured figure, when a long agent stretch was corrected at close |
| `agent_clock` | wall time from `go` to the ready PR: an upper bound |
| `person_measured` | your time under the two thresholds |
| `person_declared` | what you declared at close for the long pauses and other work |
| `person_unassigned` | long pauses left without an answer |
| `pause_threshold`, `watch_threshold` | the thresholds this card was measured with |
| `estimate_agent`, `estimate_pm` | the two estimates, written with the card |

**Configuration** (`.varco/config.yml`, optional; these are the defaults)

```yaml
pause_threshold: 20m
watch_threshold: 5m
engine: builtin        # builtin | openspec
```

**For a team**: `/varco:init` writes this in the project's `.claude/settings.json` (when the file is not there
yet), so whoever opens the project is offered the plugin:

```json
{
  "extraKnownMarketplaces": { "varco": { "source": { "source": "github", "repo": "erlangb/varco" } } },
  "enabledPlugins": { "varco@varco": true }
}
```

**Where things live**

```
plugin/hooks/record.py       the hook: one line per event, nothing of what was said
plugin/scripts/timing.py     the time rule: pure functions over the register, copyable on its own
plugin/                      skills init · card · go · close, agents backend · frontend · reviewer, scripts, board
plugin/template/             what /varco:init adds to a project; .varco/ is a git repository of its own
tests/                       python3 -m unittest discover tests
```

In code, a shortcut left on purpose is marked with a `ponytail:` comment, the convention of the
[ponytail](https://pi.dev/packages/@dietrichgebert/ponytail) plugin. Varco needs only the marker, not the plugin.

## License

MIT, see `LICENSE`.
