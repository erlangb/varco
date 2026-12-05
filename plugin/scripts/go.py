#!/usr/bin/env python3
"""go.py — the hands of /varco:go.

  go.py                  the next ready card starts: status in_progress, started, LOG; prints the dev flow
  go.py ready --pr N     the PR is approved by the reviewer: status review, pr, ready_at, agent_clock, agent_measured

go never merges: the merge is the person's, in /varco:close. go writes only the card's status and times.

With `engine: openspec` in .varco/config.yml a big card is planned by OpenSpec: go names the change after the card,
writes `change: <name>` on it and prints a flow in which the change is proposed, reviewed by the `reviewer` before any
code, implemented, and archived after the PR's review; `ready` refuses until it is archived, and while its archived
tasks.md has a task not ticked. A small card is the same with either engine, and so is the measure.
"""
import os, re, sys, argparse, datetime, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varco as v

GAP = datetime.timedelta(hours=2)   # a gap like this between commits = several sessions: agent_clock is calendar time


def pick():
    ready = {v.cid_of(f): f for f in v.cards(('ready',))}
    if not ready:
        sys.exit('✗ no ready card — write one with /varco:card')
    status = v.read(os.path.join(v.ROOT, 'STATUS.md'))
    sec = re.search(r'^## Next three\n(.*?)(?=^## |\Z)', status, re.M | re.S)
    for cid in re.findall(r'\bF\d+\b', sec.group(1) if sec else ''):
        if cid in ready:
            return ready[cid]
    return ready[sorted(ready)[0]]


def clock(start, end):
    out = subprocess.run(['git', '-C', v.PRODUCT, 'log', f'origin/{v.main_branch()}..HEAD', '--format=%cI'], capture_output=True, text=True).stdout
    ts = sorted([start, end] + [v.parse_time(x) for x in out.split()])
    calendar = any(b - a >= GAP for a, b in zip(ts, ts[1:]))
    return v.hm(max(0, int((end - start).total_seconds() // 60))) + (' calendar' if calendar else '')


def openspec_flow(path, s, evidence):
    """The flow of a big card planned with OpenSpec. The change is the plan, and it is reviewed like one before any
    code; the archive comes last, after the PR's review, so that the specs it merges are the ones the code ended with.
    Skill names are those of OpenSpec 2.x (`openspec-propose`…); older versions call them /opsx:propose, /opsx:apply."""
    c, br = v.field(s, 'change'), v.field(s, 'branch')
    return f"""
── Dev flow · {v.cid_of(path)} · big · gate {v.field(s, 'gate')} · planned with OpenSpec ──
Card: .varco/cards/{os.path.basename(path)} — read it, then only what it names.
Branch: git fetch -q origin && git checkout -b {br} origin/{v.main_branch()}. Never touch {v.main_branch()}.
1. Propose: open the change `{c}` with the `openspec-propose` skill (/opsx:propose in older OpenSpec). The card is the
   intent: derive the proposal, specs and tasks from it, do not ask the person for it again. openspec/changes/{c}/ is
   the plan: no .plans/ file. Each task assigned to `backend` or `frontend`, with how it is verified.
2. Review of the change, before any code: the `reviewer` agent reviews openspec/changes/{c}/ against the card. It
   answers APPROVE, or the one product question for the person: then STOP and ask the person that one question.
3. Apply: implement the change with the `openspec-apply-change` skill (/opsx:apply), task by task, ticking tasks.md.
4. PR (gh pr create): every AC as a checklist item pointing at its test, with {evidence}; deferred shortcuts in
   the "Deferred" section (what · why · trigger).
5. Review of the PR: the `reviewer` agent reviews the branch; fix; round 2 checks only its list (max 2 rounds). A fix
   that changes behaviour changes the change's specs too. A decision only the person can make → stop and ask ONE question.
6. Archive, only when the review approves: `openspec archive {c} --yes`, with every task ticked first (--yes does not
   stop on an open one). It merges the change's specs into openspec/specs/ and moves it to openspec/changes/archive/:
   commit and push that to the PR. (The `openspec-archive-change` skill does the same, but it asks the person questions.)
7. Do NOT merge. Then: python3 {os.path.abspath(__file__)} ready --pr N"""


def flow(path, s):
    size, gate, br = v.field(s, 'size'), v.field(s, 'gate'), v.field(s, 'branch')
    evidence = 'the CI run (CI must be green)' if gate == 'ci' else 'the output of the AGENTS.md verifications run locally'
    if v.field(s, 'change'):
        return openspec_flow(path, s, evidence)
    plan = ("Big card: first a plan in .plans/{id}.md — per task: what it touches, what it does, which AC it covers, how it is "
            "verified; each task assigned to `backend` or `frontend`; no code in the plan. The `reviewer` agent reviews the plan: "
            "if it raises a product decision, STOP and ask the person that one question. Then execute task by task."
            if size == 'big' else "Small card: the card is the plan — implement it directly with the zone agent.")
    return f"""
── Dev flow · {v.cid_of(path)} · {size} · gate {gate} ──
Card: .varco/cards/{os.path.basename(path)} — read it, then only what it names.
Branch: git fetch -q origin && git checkout -b {br} origin/{v.main_branch()}. Never touch {v.main_branch()}.
{plan.format(id=v.cid_of(path).lower())}
PR when done (gh pr create): every AC as a checklist item pointing at its test, with {evidence}; deferred shortcuts in
the "Deferred" section (what · why · trigger). Then the `reviewer` agent reviews the branch; fix; round 2 checks only
its list (max 2 rounds). A decision only the person can make → stop and ask ONE question.
Do NOT merge. When the review approves: python3 {os.path.abspath(__file__)} ready --pr N"""


p = argparse.ArgumentParser()
p.add_argument('action', nargs='?', default='start', choices=['start', 'ready'])
p.add_argument('--pr')
a = p.parse_args()

if a.action == 'ready':
    busy = v.cards(('in_progress',))
    if len(busy) != 1 or not a.pr:
        sys.exit('✗ ready needs exactly one in_progress card and --pr N')
    path = busy[0]; s = v.read(path); cid = v.cid_of(path)
    change = v.field(s, 'change')
    if change and v.change_state(change) != 'archived':
        sys.exit(f'✗ {cid}: the OpenSpec change `{change}` is not archived yet (no openspec/changes/archive/YYYY-MM-DD-{change}/). '
                 f'Once the PR is approved: openspec archive {change} --yes, commit and push it to the PR, then ready again.')
    if change:
        found, left = v.open_tasks(change)
        if left:
            sys.exit(f'✗ {cid}: the OpenSpec change `{change}` was archived with {len(left)} task(s) not ticked:\n'
                     + '\n'.join(f'  - [ ] {t}' for t in left)
                     + '\nDo them, or tick the ones that are done, in the archived tasks.md; commit and push, then ready again.')
        if not found:
            print(f'· {change}: no tasks.md in its archive — open tasks not checked')
    start, end = v.parse_time(v.field(s, 'started')), v.now()
    ac = clock(start, end)
    for k, val in (('status', 'review'), ('pr', a.pr), ('ready_at', v.iso(end)), ('agent_clock', ac)):
        s = v.set_field(s, k, val)
    m = v.measure(path, s, end)   # the agent's stretches and subagents from `started` to now; close.py takes the photograph again
    if m and m['agent'] is not None:
        s = v.set_field(s, 'agent_measured', v.timing.hm(m['agent']))
    v.write(path, s)
    v.log('ready', f'**{cid} {v.title_of(s)}** · PR #{a.pr} · agent {v.field(s, "agent_measured") or ac}')
    v.commit(f'{cid} ready, PR #{a.pr}')
    print(f'✓ {cid} review · PR #{a.pr} · agent_clock {ac} · agent_measured {v.field(s, "agent_measured") or "—"}')
    v.next_step('/varco:close — the person merges')
    sys.exit(0)

if v.live():
    sys.exit(f'✗ WIP=1: {v.cid_of(v.live()[0])} is in flight — finish it, or /varco:close')
path = pick(); s = v.read(path)
if v.field(s, 'size') == 'big' and v.config()['engine'] == 'openspec':
    if not os.path.isdir(os.path.join(v.PRODUCT, 'openspec')):
        sys.exit('✗ engine: openspec, but this project has no openspec/ folder. Run `openspec init --tools claude` in the project, commit it, then /varco:go')
    # the change takes the card's name: lowercase kebab-case, as OpenSpec wants it
    s = v.set_field(s, 'change', re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', v.field(s, 'branch').split('/')[-1].lower())).strip('-'))
s = v.set_field(v.set_field(s, 'status', 'in_progress'), 'started', v.iso(v.now()))
v.write(path, s)
v.log('opening', f'**{v.cid_of(path)} {v.title_of(s)}** · {v.field(s, "size")} · {v.field(s, "branch")}')
v.commit(f'{v.cid_of(path)} in flight')
print(f'✓ {v.cid_of(path)} in_progress')
print(flow(path, s))
