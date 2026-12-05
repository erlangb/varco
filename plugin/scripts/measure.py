#!/usr/bin/env python3
"""measure.py — computes the cards' times again from the register, with the thresholds in force.

  measure.py [F03 …]            shows, card by card, what is on the card and what the register gives now
  measure.py [F03 …] --write    rewrites the photograph on the closed cards named (all of them when none is named)

The register is the datum, the numbers on a card are a photograph taken at close with the thresholds written
beside them. A closed card never changes by itself: after changing a threshold in .varco/config.yml, this is the
command that takes the photograph again. The person's answers are in the register, one per stretch, so they hold;
an answer for a pause that is now under the threshold is ignored, a pause now over it with no answer is unassigned.
Cards closed before 0.9 keep their old fields beside the new ones.
"""
import os, sys, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varco as v

FIELDS = ('agent_measured', 'person_measured', 'person_declared', 'person_unassigned', 'pause_threshold', 'watch_threshold')

p = argparse.ArgumentParser()
p.add_argument('cards', nargs='*', help='card IDs (F03); none: every closed card')
p.add_argument('--write', action='store_true')
a = p.parse_args()

if not os.path.exists(v.SESSIONS):
    sys.exit('✗ no register (.varco/sessions.jsonl): nothing to compute from')
cfg, changed = v.config(), []
for path in v.cards(('done',)):
    cid = v.cid_of(path)
    if a.cards and cid not in a.cards:
        continue
    s = v.read(path)
    m = v.measure(path, s, cfg=cfg)
    if not m:
        print(f'{cid}  no start or closure with a time of day: left as it is'); continue
    open_guard = [g for g in m['guard'] if g[4] is None]
    if open_guard and (v.field(s, 'agent_raw') or v.field(s, 'agent_rev')):
        # corrected by hand before answers were kept in the register: the register cannot give that figure back
        print(f'{cid}  ⚠ agent time corrected on the card, with no answer in the register for {len(open_guard)} long stretch(es): agent fields left as they are')
        m['agent'] = None
    new = v.snapshot(s, m)
    was = ' · '.join(f'{k} {v.field(s, k) or "—"}' for k in FIELDS)
    now = ' · '.join(f'{k} {v.field(new, k) or "—"}' for k in FIELDS)
    print(f'{cid}  card:     {was}\n     register: {now}' + ('' if new != s else '   (same)'))
    if new != s:
        changed.append(cid)
        if a.write:
            v.write(path, new)
if a.write and changed:
    v.log('measure', f'photograph taken again from the register on {", ".join(changed)} · pause_threshold {v.dur(cfg["pause_threshold"])}, watch_threshold {v.dur(cfg["watch_threshold"])}')
    v.commit(f'{", ".join(changed)} measured again')
    print(f'✓ {len(changed)} card(s) rewritten')
elif changed:
    print(f'{len(changed)} card(s) would change: --write to rewrite them')
