# Changelog

## 0.11.0 — `/varco:init`: no clone needed

Evidence: installing from the marketplace gave the commands but no `.varco/`, so the hook recorded nothing and
`/varco:card` stopped; the only way to create it was a script in a clone of this repository.

- **`/varco:init`**, a skill of the plugin, does what `bin/varco-init.py` did, on the project Claude Code is in:
  `.varco/` and only the missing files on a repository that exists, a new project with a first commit in an
  empty folder. A folder with files and no git repository is refused. On a product with code it proposes the
  empty `AGENTS.md` sections (stack, checks, zones) from what the repository shows; the person corrects them.
- **The template moves into the plugin** (`plugin/template/`), since a plugin installed from the marketplace
  carries only its own folder. `bin/` is gone.
- **`.claude/settings.json` enables the plugin from `erlangb/varco` on GitHub**, no longer from the path of a
  local clone: it can be committed and works for whoever opens the project.
- Tests: `tests/test_init.py` (an existing repository, an empty folder, a folder with files and no git).

## 0.10.6 — the README says why

- **README rewritten for someone who arrives from outside**: why measure (METR's 2026 update and its
  transcript rule, linked), a quick start that works from a clone, the rule in five points, the method in five
  rules, what an engine has to give Varco and that OpenSpec is the only one today. Field names, configuration
  and the team install moved to a reference at the end. No change in the code.

## 0.10.5 — the repository as published

- **README rewritten on the rule in force**: two counts, two thresholds, the question at close, the register as
  the datum, the OpenSpec engine. It still described the 0.8 fields.
- **`bin/varco-migrate.py` is gone**, with its test: it moved projects made before the plugin and renamed the
  0.8 time fields, and no project outside the author's has either. Cards closed before 0.9 still open as they were.
- **One script, `bin/varco-init.py`**: on a folder that does not exist it creates the project, as `varco-new.sh`
  did. `varco-new.sh`, its `--preset` option and `bin/lib/merge_agents.py` are gone: no preset ships here, and a
  project writes its stack in its own `AGENTS.md`. The template loses the `preset:` markers.
- README: what Varco is, in three lines; the board of a real project (`docs/board.png`); the `ponytail:` marker
  named for what it is.
- `plugin.json` and `marketplace.json` name the author and the repository.

## 0.10.4 — the board's chart: estimates in their bar's colour, a line where the rule changed

Evidence (a board with five cards closed before 0.9 and five after): the estimate ticks were all black, told
apart only by where they stood, and two equal estimates ran into one line; and the cards on the left, measured
with the old rule (declared °, pauses cut at 10 minutes ‡), read as comparable with those on the right.

- **Each estimate tick takes the colour of its bar** — the agent's green, the person's violet — and overhangs
  it on the outer side only. The key shows "estimate" in both colours.
- **A vertical line, "time rule 0.9"**, between the last card closed before the rule with two thresholds and
  the first closed with it (the first card with `pause_threshold`). No line when every card is on one side.

## 0.10.3 — what was decided on the way reaches the LOG, the card and the reviewer

Evidence (the first card with `engine: openspec`): a STOP in the middle of `/varco:go` produced an ADR by the
person's decision, with no `decision` line in the LOG, because the dev does not write the LOG; that ADR
changed an acceptance criterion and the card still stated the old one; and the plan had restated a criterion
with another threshold ("not under 0.94" as "≥ 0.938") without the reviewer saying so.

- **`close.py` logs the decisions taken during the flow**: for each ADR in `.varco/adr` whose heading says
  `**Card:** <this card>` and that the LOG does not cite yet, one line
  `decision · ADR-NNNN <title> (taken during <card>)`. Other cards' ADRs are left alone.
- **A criterion a decision changed is said on the card, not rewritten**: `/varco:close` adds
  `> Closure: AC4 changed — <how>, <the ADR or the reason>` under the criteria. The board shows the line.
- **The `reviewer`, on a plan, with either engine**: a criterion restated with a different value, threshold
  or condition is a drift, and it is the question for the person, never an approval.

## 0.10.2 — with OpenSpec a big card is short; `ready` looks at the archived tasks

Evidence: with `engine: openspec` the card and the OpenSpec proposal said the same things twice — why, what
changes, acceptance criteria; and `openspec archive --yes` archives a change with tasks still open (seen on
2.3.0), so "every task ticked first" was only an instruction.

- **A big card planned with OpenSpec is short**: frontmatter, title, **Origin** (the why, a line or two),
  1 to 5 acceptance criteria with their level, out of scope. No "What changes", no "Read first": the proposal
  derives them from the card. `card.py new` writes that template when the engine is `openspec` and the size is
  `big`; the card stays the unit Varco measures and the person's contract.
- **`board.py --check`** on such a card: more than 5 acceptance criteria is an error, and the line limit is the
  small card's (20). A big card that has a "What changes" section was written with the full template and stays
  valid as it is.
- **The `reviewer`'s first check** on an OpenSpec change: every acceptance criterion of the card has its
  scenario, and there is no scenario more.
- **`go.py ready` refuses when the archived change has a task not ticked**, and lists them. Without a
  `tasks.md` in the archive it says so in one line and goes on.
- With `engine: builtin` nothing changes.

## 0.10.1 — with OpenSpec the plan is reviewed again, and the archive comes last

Evidence (reading 0.10.0 against OpenSpec 2.3.0, and a throwaway change archived with it): 0.10.0 left the plan
of a big card reviewed by no one, because OpenSpec expects a person to read the proposal; it archived before
the PR's review, so a fix asked by the review left the merged specs behind the code; and it named commands
(`/opsx:…`) that 2.3.0 no longer installs.

- **The `reviewer` reviews the OpenSpec change before any code**, as it reviews a `.plans/` file: APPROVE, or
  the one product question for the person. Its checks: every AC of the card has a scenario and no scenario
  asks for more than the card; nothing out of scope; every task assigned and verified by a fact;
  `openspec validate` passes. The person does not reread the proposal: the card already says what and why.
- **The proposal is derived from the card**: the agent does not ask the person for the intent again.
- **The printed flow is numbered**: propose → review of the change → apply → PR → review of the PR and fixes
  → archive → `go.py ready`.
- **Archive with `openspec archive <name> --yes`**, the skill as the alternative: the skill asks the person
  whether to sync the specs. Checked on 2.3.0: `--yes` merges the change's specs into `openspec/specs/` and
  moves the change under `archive/` with the date in front; it does not stop on an unticked task, so the flow
  says to tick them first.
- **Skill names are those of OpenSpec 2.x** (`openspec-propose`, `openspec-apply-change`,
  `openspec-archive-change`), with the older `/opsx:` names beside them.
- No new configuration, no new threshold.

## 0.10.0 — the engine: a big card can be planned by OpenSpec

Varco measures; it does not have to be the method. With `engine: openspec` in `.varco/config.yml` the plan of a
big card is an OpenSpec change. Not yet tried on a real card.

- **`engine: builtin`** (the default) is what Varco did until now: a small card implemented directly, a big one
  with a plan in `.plans/` reviewed by the `reviewer`. Nothing changes for projects that do not set it.
- **`engine: openspec`** changes the big card only. `/varco:go` names the change after the card, writes
  `change: <name>` on it and prints a flow that opens the change (`/opsx:propose`), implements it
  (`/opsx:apply`) and archives it (`/opsx:archive`); the archive goes in the PR. No `.plans/` file and no plan
  review; the PR and its review by the `reviewer` are the same. `go` refuses when the project has no
  `openspec/` folder.
- **The adapter reads two folders**: open is `openspec/changes/<name>/`, closed is
  `openspec/changes/archive/YYYY-MM-DD-<name>/`. `go.py ready` and `/varco:close` refuse until the change is
  archived; close also looks on the card's branch.
- **The measure is the same with either engine.**

## 0.9.1 — a question inside a turn is a pause; automatic messages from a datum

Evidence (three sessions with a probe on every hook event): a question to the person inside a turn waited 22
seconds that went to the agent; the report of a background subagent arrived 16 seconds after its SubagentStop,
outside the 3-second window; 160 SubagentStop events with an empty type, one a second after each turn, are
Claude Code's own agents, and 5 hand-written messages near them had been read as automatic.

- **A question inside a turn (`AskUserQuestion`) is a pause**: the agent's stretch ends where the question
  appears and a new one starts at the answer. Up to `pause_threshold` the wait is the person's time, beyond it
  is asked about at close; either way it is no longer the agent's. The hook records the question's
  `PreToolUse` and `PostToolUse` (no other tool is recorded).
- **Automatic messages are read from the register, not guessed from the clock**: the hook records the name of
  the tag a message opens with (never its text), and a message that opens with a tag is the harness's. Rows
  written before 0.9.1 keep the 3-second heuristic.
- **A SubagentStop with an empty agent type no longer counts** in that heuristic.
- The hook also records, at each Stop, how many background tasks are still running (`background`): not used
  by the rule yet.
- Permission dialogs are not measured yet: what follows a refusal is still to be seen.

## 0.9.0 — the time rule: two counts, two thresholds, the register as the datum

Evidence (one project's register: 582 events, 7 cards, 7 sessions): pauses cut at 10 minutes gave the person
2h40 where they had declared 6h; the same three days of silence were open in two sessions; one turn left open
overnight read 15h36; 18 of a card's 33 agent minutes were a subagent working in the background after its turn
had ended; 53 of 160 messages were the harness resuming the agent, not the person.

- **Two counts that overlap and are never added together**: the agent's time and the person's. No total, on the
  card or on the board, and neither count is the card's duration.
- **The agent's time** (`agent_measured`) is the union of its stretches and of its subagents. A stretch runs from
  a message to its Stop and goes on through the waits that an automatic message ends (heuristic: a message
  within 3 seconds after a SubagentStop of the same session). A subagent counts from start to stop when the
  pair is safe; an `agent_id` started twice before a stop is dropped.
- **The person's time** (`person_measured`) is the union, across the card's sessions, of the pauses up to
  `pause_threshold` (20m) and the agent stretches up to `watch_threshold` (5m). A minute counts once.
- **A longer pause is asked about at close**, one line each, only for the part no other session covers:
  `close.py ask` lists them, `close.py --pause N=MIN … --other MIN` closes. The answers are `person_declared`;
  what has no answer is `person_unassigned`. Closing never waits.
- **A stretch over an hour, or with no recorded end, is listed at close** to keep or correct
  (`--agent N=MIN`), with how much of it subagents cover: a correction never goes under that. A stretch with no
  end is closed at the last event of its session, no longer at the moment of the measure. `agent_rev` is gone.
- **The register is the datum.** Answers are appended to `.varco/sessions.jsonl`, one per stretch, with the
  card's ID; the last one wins. A closed card is a photograph, with its two thresholds written beside the
  numbers, and never changes by itself: `measure.py [F03 …] [--write]` takes it again after a threshold changes.
  The board computes the card in flight from the register.
- **`.varco/config.yml`** (optional): `pause_threshold`, `watch_threshold`. `--hours` is gone from `close.py`.
- **Board**: agent and person side by side, each against its own estimate (`estimate_agent`, `estimate_pm`); the
  total column and "actual ÷ estimate" are gone. Cards closed before 0.9 open as they were.
- **`bin/varco-migrate.py`** renames the old time fields: `hours_pm` → `person_declared`, `pm_measured` →
  `person_measured`, `agent_rev` → `agent_measured` (the figure it replaces stays in `agent_raw`).
- **Tests** (`python3 -m unittest discover tests`): the rule on small registers, close/board/measure/migrate on a
  throwaway project. The reference values are checked when `VARCO_TEST_REGISTER` points at that register.
- The README still describes the 0.8 fields: it is rewritten with the next steps.

## 0.8.0 — Varco on a project that already exists

- **`bin/varco-init.py <folder>`** adds Varco to an existing repository: `.varco/` and only the files that are
  missing. A file already there is never touched; the script prints what to add by hand, and commits nothing
  in the product. Tried on a repository with `master` as main branch, its own `.gitignore` and `CLAUDE.md`.
- **The main branch is no longer taken to be `main`** in the dev flow and in the clock: it is read from
  `origin/HEAD`.
- README: what you need, install from GitHub, known limits of the measures.

## 0.7.1 — a correction beside the measure; the stacks move out

- **`agent_rev` now wins over `agent_measured` on the board**, marked ✱, with the original left in the card.
  Evidence: one card of seven had a turn left open overnight, 15h36 measured for about an hour of work; the
  board ignored the revised value and its totals read 163% of the estimate instead of 66%.
- **The board reads debt IDs with or without a dash** (`D01`, `D-001`). It counted only the dashed form, so a
  register of 61 rows showed "0 debt items open".
- **Presets are no longer in this repository.** `varco-new.sh --preset` takes a folder of your own. The two
  that were here (`next-supabase`, `symfony-postgres`) carried one person's stack, not the method.
- README: the measuring hook described on its own; `LICENSE` (MIT) added.

## 0.7.0 — your time, measured; the estimate, split

Evidence (a project on 0.6, 7 cards measured by the hooks): the person's declared time was 0.1h on 6 cards
of 7, while the register's pauses give 1 to 27 minutes, 84 against 54 in total; F14: 6 minutes declared, 12
measured, 118 between the approved PR and the closure. The agent's time was stable (4–11 min), the person's
was not: the part of an estimate worth calibrating is the person's.

- **`pm_measured`**, written by `close`: the pauses with no agent working, per session, from the previous
  closure to this one (`varco.attention`; under 3 s ignored, over 10 min counted as 10). A lower bound,
  said so on the board. `hours_pm` stays, declared, beside it; the board uses it only where nothing was
  measured, marked °.
- **Two estimates**: `card.py new … --agent 10m --person 20m` writes `estimate_agent`, `estimate_pm` and
  their sum as `estimate`. `--estimate` alone still works, for a total that cannot be split.
- **`card.py calibrate`**: per size, median and range of the closed cards' agent and person times (single
  values under three cards). `/varco:card` starts its two estimates from there and says why when it departs.
- The hook records which `/varco:` command opened a turn (`cmd`, the name only, never the prompt's text), so
  that a later version can attribute the person's time by phase instead of by time window.
- `close` brings the product back to the main branch after the merge, only if the checkout is clean and on the
  card's branch; it never forces, stashes or discards (the change pending as 0.6.2, released here).

## 0.6.1 — a board you can show

- **The board, rewritten**: light only, three colours (agent, person, grey). From the top: the card in
  flight and what it is missing, six numbers, estimate against actual with axes (dashed estimate, solid
  actual, stacked agent and person bars, % per card), a breakdown table with totals and small/big
  summaries (no average under three cards), cards by status with full detail, debt and log folded.
- **Honest times**: ◷ clock (not measured), ✱ agent time estimated after closure (`agent_rev`), † estimate
  revised after closure (`estimate_rev`); a closed card without a valid time stays out of every total and
  the page names it.
- `varco-migrate.py` converts the old time fields once, keeping the originals: `stopwatch` → `agent_clock`
  (`calendar` past 24h), `flow_est` → `agent_rev`. It also runs on projects migrated earlier.

## 0.6.0 — Varco, rewritten simple

Measured on the 21 real cards of two projects before cutting: every piece kept was used by one.

- **A plugin, three commands.** Varco is a Claude Code plugin (`plugin/`, marketplace at the repo root):
  `/varco:card`, `/varco:go`, `/varco:close`, one session from the project folder. Skills and scripts are no
  longer copied into projects; a project holds only its own documents.
- **The merge moved to `close`.** `go` stops at a PR approved by the `reviewer` agent; `close` refuses
  anything else, merges with `gh` and rebuilds the board.
- **Measuring is the core.** The plugin's hook records every turn and subagent into
  `.varco/sessions.jsonl`; `go` writes `agent_measured` (real working minutes) and `agent_clock` (wall
  time, `calendar` across sessions) into the card; `close` writes `hours_pm`. The board charts estimate
  against agent and person time, card by card, with no hand-edited value.
- **Kept:** cards, STATUS (with the product compass, ex VISION), LOG, DEBT, ADRs, the `backend` /
  `frontend` / `reviewer` agents (the reviewer now also reviews big-card plans), presets, CI.
- **Renamed, in English only:** STATO → STATUS, DEBITO → DEBT, `.varco/docs/{cards,adr}` → `.varco/{cards,adr}`,
  cycle HOT/COLD → size small/big, gate FULL/LOCAL → ci/local (derived from the presence of a CI workflow).
- **Removed** (no real card used them, or they were replaced): DELIVERY, the design, idea and intake modules,
  `journey`, the `[permissions]` level, NO-GATE, RETRO, `pm-reviewer`, Conductor settings, the OTel/Grafana
  monitor and its reports, `varco-sync` (replaced by `bin/varco-migrate.py`), the Italian template.
- `bin/varco-migrate.py` moves an old project to this layout (dry run by default).

Varco existed before this release as a set of skills copied into each project; that history is not in this repository.
