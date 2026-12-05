#!/usr/bin/env python3
"""card.py — the hands of /varco:card.

  card.py new "Title" [--size small|big] --agent 10m --person 20m
                                                          creates the next card (ID and branch are derived); the two
                                                          estimates are written apart, `estimate` is their sum
  card.py ready                                           validates the newest todo card and sets it ready
  card.py calibrate [--size small|big]                    what the closed cards cost, per size: agent and person apart

The gate is derived: `ci` if the product has a workflow in .github/workflows, otherwise `local` (the review is the gate).

With `engine: openspec` a big card is short: why, acceptance criteria, out of scope. It stays the unit Varco measures
and the person's contract; what changes and how are written once, in the OpenSpec proposal derived from it.
"""
import os, re, sys, glob, argparse, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varco as v
from board import mins, fmt

TEMPLATE = """---
status: todo
size: {size}
gate: {gate}
estimate: {estimate}{split}
branch: flow/{idl}-{slug}
---
# {id} · {title}

**Origin:** *(why this card exists, with its source: a LOG line, an ADR, feedback, a closed card)*

## Read first

- `AGENTS.md` · *(only the ADRs that matter: `.varco/adr/…`)*

## What changes

1. *(the outcome for the user, not the implementation)*

## Acceptance criteria

- [ ] AC1 — Given … When … Then … `[unit]`

## Out of scope

…
"""


# A big card planned with OpenSpec: nothing the proposal will say again.
SHORT = """---
status: todo
size: {size}
gate: {gate}
estimate: {estimate}{split}
branch: flow/{idl}-{slug}
---
# {id} · {title}

**Origin:** *(why this card exists, in a line or two, with its source: a LOG line, an ADR, feedback, a closed card)*

## Acceptance criteria

- [ ] AC1 — Given … When … Then … `[unit]`

## Out of scope

…
"""


def next_id():
    nums = [int(m.group(1)) for f in v.cards() if (m := re.match(r'F(\d+)', v.cid_of(f)))]
    return f'F{max(nums, default=0) + 1:02d}'


def slugify(title):
    return re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:40].strip('-')


def calibrate(size):
    """Per size, the closed cards' measured times, agent and person apart: the reference a new estimate starts from.
    Median and range from three cards up; fewer than three, the single values. The person's time is shown as measured
    and as declared, apart; cards closed before 0.9 are read from their old fields."""
    for sz in [size] if size else ['small', 'big']:
        done = [v.read(f) for f in v.cards(('done',))]
        done = [s for s in done if v.field(s, 'size') == sz]
        print(f'{sz} · {len(done)} closed card(s)')
        for label, keys in (('agent', ('agent_rev', 'agent_measured')), ('person, measured', ('person_measured', 'pm_measured')),
                            ('person, declared', ('person_declared', 'hours_pm'))):
            vals = sorted(m for s in done if (m := mins(next((v.field(s, k) for k in keys if v.field(s, k)), None))) is not None)
            if not vals:
                print(f'  {label:17} —'); continue
            if len(vals) < 3:
                print(f'  {label:17} {", ".join(fmt(x) for x in vals)} (too few for a median)'); continue
            mid = vals[len(vals) // 2] if len(vals) % 2 else (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) // 2
            print(f'  {label:17} median {fmt(mid)} · range {fmt(vals[0])}–{fmt(vals[-1])} · on {len(vals)} cards')


p = argparse.ArgumentParser()
p.add_argument('action', choices=['new', 'ready', 'calibrate'])
p.add_argument('title', nargs='?')
p.add_argument('--size', choices=['small', 'big'])
p.add_argument('--agent', help='estimated agent time, from go to the approved PR (e.g. 10m)')
p.add_argument('--person', help="estimated person time: writing the card, the questions, the review, the close (e.g. 20m)")
p.add_argument('--estimate', help='one total estimate, when agent and person cannot be told apart (old style)')
a = p.parse_args()

if a.action == 'calibrate':
    calibrate(a.size)
    sys.exit(0)

if a.action == 'new':
    if not a.title:
        sys.exit('✗ new needs a title')
    size = a.size or 'small'
    if a.agent or a.person:
        ag, pm = mins(a.agent), mins(a.person)
        if ag is None or pm is None:
            sys.exit('✗ give both --agent and --person, each like 10m, 1h or 1h30 (or one --estimate for the total)')
        estimate, split = v.hm(ag + pm), f'\nestimate_agent: {v.hm(ag)}\nestimate_pm: {v.hm(pm)}'
    else:
        estimate, split = a.estimate or '1h', ''
    cid, slug = next_id(), slugify(a.title)
    gate = 'ci' if glob.glob(os.path.join(v.PRODUCT, '.github', 'workflows', '*.y*ml')) else 'local'
    path = os.path.join(v.CARDS, f'{cid}-{slug}.md')
    os.makedirs(v.CARDS, exist_ok=True)
    short = size == 'big' and v.config()['engine'] == 'openspec'
    v.write(path, (SHORT if short else TEMPLATE).format(id=cid, idl=cid.lower(), slug=slug, title=a.title, size=size, gate=gate, estimate=estimate, split=split))
    print(f'✓ {os.path.relpath(path, v.PRODUCT)} created ({size}, gate {gate}, estimate {estimate}' + (f': agent {v.hm(ag)} + person {v.hm(pm)})' if split else ')'))
    v.next_step('fill in the why, 1 to 5 acceptance criteria and what is out of scope — the OpenSpec proposal says the rest — then card.py ready'
                if short else 'fill in the sections, then card.py ready')
    sys.exit(0)

todo = v.cards(('todo',))
if not todo:
    sys.exit('✗ no todo card to set ready')
path = todo[-1]; cid = v.cid_of(path)
board = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'board.py')
r = subprocess.run([sys.executable, board, '--check', cid], capture_output=True, text=True)
if r.returncode != 0:
    sys.exit((r.stdout + r.stderr).strip() + f'\n✗ {cid} stays todo: fix the card, not the validator')
v.write(path, v.set_field(v.read(path), 'status', 'ready'))
v.log('card', f'**{cid} {v.title_of(v.read(path))}** ready')
v.commit(f'{cid} ready')
print(f'✓ {cid} ready')
v.next_step('/varco:go')
