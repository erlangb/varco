#!/usr/bin/env python3
"""close.py — the hands of /varco:close.

  close.py ask                                      lists what only the person can say; changes nothing
  close.py [--pause N=MIN …] [--agent N=MIN …] [--other MIN] [--note "…"]     closes, with the answers

Refuses unless the card in flight is `review` (go.py ready wrote it), and, for a card planned with OpenSpec
(`change:` on the card), unless that change is archived.

`ask` prints the pauses longer than the pause threshold that no other session of the card covers, and the agent
stretches over an hour or with no recorded end. The answers, by the numbers of that list, are appended to the
register one per stretch; closing never waits for them: a pause with no answer stays in person_unassigned, a
stretch with no answer is kept as measured.

Closing merges the PR (squash, with gh), writes closed_at and the photograph of the card's times (agent_measured,
person_measured, person_declared, person_unassigned, with the two thresholds beside them — see timing.py), the LOG
line (and a `decision` line for each ADR of this card that the LOG does not cite yet), commits the process, rebuilds
the board. Then brings the product back to the main branch — only if the
working tree is clean and on the card's branch; it never forces, stashes or discards.
"""
import os, sys, json, argparse, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varco as v

git = lambda *a: subprocess.run(['git', '-C', v.PRODUCT, *a], capture_output=True, text=True)
reason = lambda r: (r.stderr.strip().splitlines() or ['?'])[-1]   # git's last line says why


def merge(pr):
    """Merges and returns (branch, head commit) of the PR. The remote branch is deleted with git, not by gh,
    so that gh never touches the local checkout: what happens there is decided by back_to_main."""
    gh = lambda *a: subprocess.run(['gh', *a], cwd=v.PRODUCT, capture_output=True, text=True)
    r = gh('pr', 'view', pr, '--json', 'state,headRefName,headRefOid')
    if r.returncode != 0:
        sys.exit(f'✗ PR #{pr} not readable with gh: {r.stderr.strip()}')
    info = json.loads(r.stdout)
    if info['state'] == 'OPEN':
        r = gh('pr', 'merge', pr, '--squash')
        if r.returncode != 0:
            sys.exit(f'✗ merge of PR #{pr} failed: {r.stderr.strip()}')
        print(f'✓ PR #{pr} merged (squash)')
        if git('push', '-q', 'origin', '--delete', info['headRefName']).returncode == 0:
            print(f'✓ remote branch {info["headRefName"]} deleted')
    elif info['state'] == 'MERGED':
        print(f'· PR #{pr} already merged')
    else:
        sys.exit(f'✗ PR #{pr} is {info["state"]}: nothing to merge')
    return info['headRefName'], info['headRefOid']


def main_branch():
    ref = git('symbolic-ref', '--short', 'refs/remotes/origin/HEAD').stdout.strip()   # origin/main
    return ref.split('/', 1)[1] if ref else 'main'


def back_to_main(branch, head):
    """Returns the line that says where the product is now."""
    main, current = main_branch(), git('rev-parse', '--abbrev-ref', 'HEAD').stdout.strip()
    if current != branch:
        return f'· product left on {current}: it is not the card branch {branch}, so nothing was switched'
    dirty = git('status', '--porcelain').stdout.splitlines()
    if dirty:
        return f'· product left on {branch}: {len(dirty)} uncommitted change(s) — commit or move them, then: git checkout {main} && git pull --ff-only'
    r = git('checkout', '-q', main)
    if r.returncode != 0:
        return f'· product left on {branch}: git checkout {main} failed ({reason(r)})'
    r = git('pull', '-q', '--ff-only')
    if r.returncode != 0:
        return f'✗ on {main}, but the pull is not fast-forward: stopped, nothing else done ({reason(r)}). Card branch {branch} kept'
    # After a squash merge `git branch -d` always refuses. Delete only if the local tip is the PR's head: nothing is lost.
    if git('rev-parse', branch).stdout.strip() != head:
        return f'✓ on {main}, up to date · local branch {branch} kept: it has commits that are not in the merged PR'
    git('branch', '-D', branch)
    return f'✓ on {main}, up to date · local branch {branch} deleted'


def questions(m):
    """What is asked at close, numbered: the long pauses left uncovered, then the agent stretches in the guard."""
    out = []
    if m['asked']:
        out.append(f'Pauses over {v.dur(m["pause_threshold"])} — minutes worked on this card? (no answer: unassigned)')
        out += [f'  {i}. {v.span(a, b)}' + (f' — answered {got}' if got is not None else '') for i, (a, b, got) in enumerate(m['asked'], 1)]
    if m['guard']:
        out.append('Agent stretches over 60 min or with no recorded end — keep, or the real minutes?')
        for i, (a, b, opened, covered, got) in enumerate(m['guard'], 1):
            note = (f', of which {v.timing.hm(covered)} covered by subagents' if covered >= 60 else '') + (', no recorded end' if opened else '')
            out.append(f'  {i}. {v.span(a, b)[:-1]}{note})' + (f' — answered {got}' if got is not None else ''))
    out.append('Other time outside the session (QA, thinking)? [0]')
    return out


def numbered(pairs, n, flag):
    out = {}
    for x in pairs or []:
        try:
            i, mins = (int(y) for y in x.split('='))
        except ValueError:
            sys.exit(f'✗ {flag} {x}: write it as N=MINUTES, N from `close.py ask`')
        if not 1 <= i <= n or mins < 0:
            sys.exit(f'✗ {flag} {x}: there is no line {i} in `close.py ask`' if mins >= 0 else f'✗ {flag} {x}: minutes cannot be negative')
        out[i] = mins
    return out


p = argparse.ArgumentParser()
p.add_argument('action', nargs='?', default='close', choices=['close', 'ask'])
p.add_argument('--pause', action='append', metavar='N=MIN', help='minutes worked during pause N of `ask` (0 is an answer)')
p.add_argument('--agent', action='append', metavar='N=MIN', help='the real minutes of agent stretch N of `ask`')
p.add_argument('--other', type=int, default=0, metavar='MIN', help="the person's minutes outside the session (QA, thinking)")
p.add_argument('--note')
a = p.parse_args()

live = v.live()
if not live:
    sys.exit('✗ no card in flight')
path = live[0]; s = v.read(path); cid = v.cid_of(path); pr = v.field(s, 'pr')
if v.field(s, 'status') != 'review' or not pr:
    sys.exit(f'✗ {cid} is not ready: the PR is not approved yet (go.py ready). Answer the open question in the PR first.')
change = v.field(s, 'change')
if change and v.change_state(change, v.field(s, 'branch')) != 'archived':   # with OpenSpec the unit is closed when its change is archived
    sys.exit(f'✗ {cid}: the OpenSpec change `{change}` is not archived (no openspec/changes/archive/YYYY-MM-DD-{change}/ in the checkout or '
             f'on the card\'s branch). Archive it (openspec archive {change} --yes) and put it in the PR, then /varco:close.')
end = v.now()
m = v.measure(path, s, end)
if a.action == 'ask':
    print('\n'.join(questions(m)) if m else 'No register (.varco/sessions.jsonl): nothing was measured.\nYour time on this card, in minutes? [0]')
    v.next_step('close.py --pause N=MIN … --agent N=MIN … --other MIN (leave out what has no answer)')
    sys.exit(0)

if m:   # the answers go to the register first: the photograph below is computed from it, like any later one
    pauses, guard = numbered(a.pause, len(m['asked']), '--pause'), numbered(a.agent, len(m['guard']), '--agent')
branch, head = merge(pr)
if m:
    for i, mins in pauses.items():
        v.answer(cid, 'pause', mins, m['asked'][i - 1][0])
    for i, mins in guard.items():
        v.answer(cid, 'agent', mins, m['guard'][i - 1][0])
    if a.other:
        v.answer(cid, 'other', a.other)
    s = v.set_field(v.set_field(s, 'status', 'done'), 'closed_at', v.iso(end))
    m = v.measure(path, s, end)
    s = v.snapshot(s, m)
    person = (f'person {v.timing.hm(m["person_measured"])} measured, {v.timing.hm(m["person_declared"])} declared'
              + (f', {v.timing.hm(m["person_unassigned"])} unassigned' if m['person_unassigned'] else ''))
else:   # no register: only what the person declares
    s = v.set_field(v.set_field(s, 'status', 'done'), 'closed_at', v.iso(end))
    s = v.set_field(s, 'person_declared', v.timing.hm(a.other * 60))
    person = f'person {v.timing.hm(a.other * 60)} declared'
v.write(path, s)
for adr, title in v.decisions(cid):   # decisions taken during the flow: the ADR is there, its LOG line is not
    v.log('decision', f'{adr} {title} (taken during {cid})')
    print(f'· LOG: decision {adr} (taken during {cid})')
agent = v.field(s, 'agent_measured') or v.field(s, 'agent_clock')
v.log('closure', f'**{cid} {v.title_of(s)}** · PR #{pr} · agent {agent} · {person}' + (f' · {a.note}' if a.note else ''))
v.commit(f'{cid} closed')
print(f'✓ {cid} closed · PR #{pr} · agent {agent} · {person}')
where = back_to_main(branch, head)
print(where)
sys.stdout.flush()
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'board.py')])
v.next_step('/varco:go if a card is ready, otherwise /varco:card' if where.startswith('✓')
            else 'sort out the product checkout (line above), then /varco:go or /varco:card')
