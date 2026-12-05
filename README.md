# Varco

Deliver software with agents one card at a time, and measure what each card really cost: the agent's time
and the person's, kept apart. A Claude Code plugin: three commands, one session, opened from the project folder.

What it is: a small card-based delivery method with a time measurer inside. The method is deliberately thin;
the measurer is the point. A big card can be planned by another tool instead of Varco's own plan (today
[OpenSpec](#who-plans-a-big-card)); Varco keeps measuring the card the same way. It is one person's tool,
published as it is used.

![The board of a real project: twelve cards, agent and person time against their own estimates](docs/board.png)

*The board of one of the author's projects, twelve cards. Before the line, the cards measured with the
earlier rule.*

| Command | Who decides | What happens | Ends with |
|---|---|---|---|
| `/varco:card` | you | reads the project's state, proposes a card with two estimates, you correct it, it is validated and set ready | the card is ready; no code touched |
| `/varco:go` | the agent | takes the next ready card: branch, plan if big, tests and code, PR with the proof, review by a second agent, fixes | the PR is approved. **No merge** |
| `/varco:close` | you | merges the PR, asks you about the long pauses, records the deferred shortcuts, updates LOG and board | the card is closed |

When something only you can decide is missing, the command stops and asks one precise question.
Every command ends by naming the next one.

## The time rule

A hook records when things happen in the session. From that register Varco derives two counts per card.
They overlap, and they are never added together: there is no total, and neither is the card's duration.

- **The agent's time** (`agent_measured`): the union of its working stretches and of its subagents, between
  `go` and the ready PR. A stretch runs from a message to its stop. A question to you inside a turn ends the
  stretch; the answer starts a new one.
- **The person's time** (`person_measured`): the union, across the card's sessions, of
  - the pauses before a message of yours, up to `pause_threshold` (default 20 minutes): reading, deciding, typing;
  - the stretches in which the agent works and you watch, up to `watch_threshold` (default 5 minutes).
- **A longer pause the register cannot tell.** You may have been reviewing, cooking or asleep. `/varco:close`
  lists those pauses, one line each, and asks how many minutes were work on this card. Your answers are
  `person_declared`; what you leave unanswered is `person_unassigned`. Zero is an answer, and closing never waits.
- **An agent stretch over an hour, or with no recorded end**, is listed at close too, to keep or correct.
  The figure it replaces stays on the card as `agent_raw`.
- Time is counted per card, not per session: a minute counts once.

`agent_clock` is the wall time from `go` to the ready PR, kept as an upper bound.

**The register is the datum.** Your answers are appended to it; the numbers on a closed card are a photograph
taken at close, with the two thresholds written beside them. After changing a threshold,
`plugin/scripts/measure.py [F03 …] [--write]` takes the photograph again.

The estimate is split the same way, `estimate_agent` and `estimate_pm`, starting from what the closed cards
of the same size cost (`card.py calibrate`). The board (`.varco/board.html`) puts each count against its own
estimate, card by card.

## Configuration

`.varco/config.yml` is optional. These are the defaults:

```yaml
pause_threshold: 20m
watch_threshold: 5m
engine: builtin        # builtin | openspec
```

## Who plans a big card

Varco measures; it does not have to be the method. A small card is one file and is implemented directly.
A big card needs a plan, and `engine` says who writes it:

- **`builtin`**: a plan in `.plans/`, reviewed by the `reviewer` agent before any code.
- **`openspec`** (experimental, tried on one card with OpenSpec 2.3): the plan is an
  [OpenSpec](https://github.com/Fission-AI/OpenSpec) change named after the card. The card is short (why,
  acceptance criteria, out of scope) and the proposal is derived from it. The `reviewer` reviews the change
  against the card before any code, and the change is archived after the PR's review. The project needs an
  `openspec/` folder.

The measure is the same with either.

## Only the measuring

The hook is `plugin/hooks/record.py`, wired in `plugin/hooks/hooks.json` to the session, prompt, stop and
subagent events, and to `AskUserQuestion`. It appends one line per event to `.varco/sessions.jsonl` in any
project that has a `.varco/` folder, and does nothing elsewhere. It records when things happen and what kind
they are, never what was said: of a prompt it keeps the name of a `/varco:` command and the name of an opening
tag, never the text. The rule is `plugin/scripts/timing.py`: pure functions over the register, standard-library
Python, with its tests in `tests/test_timing.py`. It can be copied without the rest.

## What you need

Claude Code with plugins, Python 3.9 or later (standard library only), git, and the GitHub CLI `gh`,
authenticated: `/varco:go` opens a pull request and `/varco:close` merges it. The project needs a GitHub
remote named `origin`; its main branch is read from `origin/HEAD` (`main` when that is not set).

## Install

In a Claude Code session:

```
/plugin marketplace add erlangb/varco
/plugin install varco@varco
```

For a team, commit the source in the project's `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": { "varco": { "source": { "source": "github", "repo": "erlangb/varco" } } },
  "enabledPlugins": { "varco@varco": true }
}
```

The script below needs a clone of this repository, and enables the plugin from that clone.

## Add Varco to a project

```bash
bin/varco-init.py ~/Projects/my-project [--name "Project name"]
```

On a repository that exists, it creates `.varco/` and adds only what is missing (ignore lines, `AGENTS.md`,
`CLAUDE.md`, the PR template, `.claude/settings.json`). A file that is already there is never touched: the
script prints what to add to it by hand, and nothing is committed in your repository. On a folder that does
not exist, it creates the project as a git repository with a first commit.

Then write the product in `.varco/STATUS.md` §Product, your stack and its verification commands in
`AGENTS.md`, and run `/varco:card`. With a CI workflow in `.github/workflows`, cards get gate `ci`; without,
gate `local` (the review is the gate).

## Where things live

```
plugin/                      the varco plugin: skills card · go · close, agents backend · frontend · reviewer,
                             the measuring hook, the scripts and the board
template/                    a new project: AGENTS.md (one page), PR template, .claude/settings.json,
  .varco/                    the process, a git repository of its own: STATUS · LOG · DEBT · cards/ · adr/
bin/varco-init.py            adds Varco to a project, or creates it
tests/                       python3 -m unittest discover tests
```

## What does not change

1. The card is self-contained: a fresh agent completes it reading only the card.
2. The proof is in the PR: every acceptance criterion points at its test, with the real output.
3. The review is done by a second agent, never by whoever wrote the code.
4. The merge is the person's decision.
5. Every deferred shortcut lands in `.varco/DEBT.md`, with a reason and a fate.

In the code a deliberate shortcut is marked with a `ponytail:` comment, the convention of the
[ponytail](https://pi.dev/packages/@dietrichgebert/ponytail) plugin. Varco only asks for the marker; it does
not need the plugin.

## Known limits

The measures are honest about how they were taken, not complete.

- **The two thresholds are chosen, not calibrated.** They come from one person's registers and are written on
  every card so the numbers can be read against them.
- **Above the threshold the person is trusted.** A declared minute is a declared minute.
- **Work outside the session leaves no event**: a review on GitHub, a trial by hand. Declare it at close as other time.
- **While the agent works beyond the watch threshold, your time is not counted**, even if you were reading every line.
- **Permission dialogs are not measured.**
- **The register (`.varco/sessions.jsonl`) is not versioned**: it lives on the machine that produced it.
- **Tried on one person's projects.** One card at a time, GitHub, squash merges.

## License

MIT, see `LICENSE`.
