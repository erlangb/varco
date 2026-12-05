# {{PROJECT}} — rules for the agents

The product, its user and what we don't do: `.varco/STATUS.md` §Product. Work arrives as a card in
`.varco/cards/`, through `/varco:go`. A rule lives here, never inside an agent.

## Stack (don't deviate without an ADR)

*(language, framework, data, tests, hosting — and the verification commands run before every PR)*

## Architecture — the zones

| Agent | Writes here | Never |
|---|---|---|
| `backend` | | |
| `frontend` | | |

## Non-negotiables

- Every input (form, import, model output) goes through a schema. No empty catches, no magic numbers.
- No hard deletes, no destructive migrations, no protected data without a permission check.
- No new library without an ADR (`.varco/adr/`).
- Code, commits and logs in English; the user's language only in text shown to the user.

## Delivery

- Branch `flow/fNN-name` from `origin/main`; never touch `main`. Small commits.
- Tests in the same branch; the verification commands above green before the PR.
- The PR: each acceptance criterion pointing at its test, with the real output; a "Deferred"
  section with every shortcut left (`class · where · debt · trigger`), marked `ponytail:` in code.
- Review by the `reviewer` agent, never by whoever wrote the code. The person merges.
- Missing a decision only the person can take? Stop and ask one precise question.
- `.varco/` is the process: you read it, only the Varco scripts write it.
