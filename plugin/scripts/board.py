#!/usr/bin/env python3
"""board.py — validates the cards and writes .varco/board.html. close.py runs it; it also runs on its own.

  board.py               writes board.html (ignored by git)
  board.py --open        same, and opens it
  board.py --check [F03] validates only (one card, or all); writes nothing; exit 1 on errors

Two counts, never added together and neither one the card's duration: the agent's and the person's.
A closed card shows the photograph in its frontmatter: agent_measured (agent_raw beside it when the person corrected a
long stretch), person_measured and person_declared, person_unassigned, with pause_threshold and watch_threshold;
estimate_agent and estimate_pm are compared each with its own count. The card in flight is computed from the register
with the thresholds in force. Cards closed before 0.9 stay readable: agent_rev (marked ✱) wins over agent_measured,
pm_measured stands for the person's time, hours_pm (marked °) where nothing was measured, agent_clock (marked ◷) where
the hooks measured nothing. A card without an agent and a person time stays out of the totals, and the page says so.
"""
import os, re, sys, html, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varco as v

STATUS = ['todo', 'ready', 'in_progress', 'review', 'done']
SIZE, GATE, LEVELS = ['small', 'big'], ['ci', 'local'], ['unit', 'evidence', 'manual']
REQUIRED = ['status', 'size', 'gate', 'estimate', 'branch']
MAX_LINES = {'small': 20, 'big': 50}   # non-blank body lines; beyond this the card almost certainly contains the plan
ENGINE = v.config()['engine']
MARKS = {'clock': '◷', 'rev': '✱', 'est': '†', 'decl': '°', 'old': '‡'}


# ── reading ────────────────────────────────────────────────────────────────────────────────────────────

def section(body, *names):
    for name in names:
        m = re.search(r'^## ' + re.escape(name) + r'[^\n]*\n(.*?)(?=^## |\Z)', body, re.M | re.S | re.I)
        if m:
            return m.group(1).strip()
    return ''


def parse(path, errors, warnings):
    s = v.read(path); cid = v.cid_of(path); rel = os.path.relpath(path, v.PRODUCT)
    m = re.match(r'^---\n(.*?)\n---\n(.*)$', s, re.S)
    if not m:
        errors.append(f'{rel}: missing frontmatter'); return None
    fm = {k: val.split(' #')[0].strip() for k, val in re.findall(r'^(\w+): (.+)$', m.group(1), re.M)}   # a value may carry a # note
    body = m.group(2)
    for k in REQUIRED:
        if k not in fm: errors.append(f'{rel}: missing field {k}')
    for k, allowed in (('status', STATUS), ('size', SIZE), ('gate', GATE)):
        if k in fm and fm[k] not in allowed: errors.append(f'{rel}: {k} must be one of {"/".join(allowed)}')
    if not v.title_of(s): errors.append(f'{rel}: missing H1 "# {cid} · Title"')
    # With engine: openspec a big card is short (card.py's SHORT template). A card that still has "What changes" was
    # written with the full template, before the engine or in spite of it: it stays valid as it is.
    short = fm.get('size') == 'big' and ENGINE == 'openspec' and not section(body, 'What changes')
    acs = [{'done': x == 'x', 'text': t, 'level': l} for x, t, l in
           re.findall(r'^- \[( |x)\] (.+?)(?: `\[([^\]]+)\]`)?\s*$', section(body, 'Acceptance criteria'), re.M)]
    if fm.get('status') in ('ready', 'in_progress', 'review'):   # todo is a draft, done is history
        if not acs: errors.append(f'{rel}: no acceptance criteria')
        for a in acs:
            if a['level'] not in LEVELS: errors.append(f'{rel}: "{a["text"][:30]}…" needs a level `[{"|".join(LEVELS)}]`')
        if fm.get('size') == 'small' and len(acs) > 5: errors.append(f'{rel}: {len(acs)} ACs on a small card (>5 ⇒ big, or split)')
        if short and len(acs) > 5: errors.append(f'{rel}: {len(acs)} ACs on a big card planned with OpenSpec (>5 ⇒ split it)')
    if fm.get('status') in ('review', 'done') and 'pr' not in fm: errors.append(f'{rel}: {fm["status"]} without pr')
    if fm.get('status') == 'done' and 'closed_at' not in fm: errors.append(f'{rel}: done without closed_at')
    n = sum(1 for l in body.split('\n') if l.strip())
    if fm.get('status') != 'done' and short and n > MAX_LINES['small']:
        warnings.append(f'{rel}: {n} lines on a big card planned with OpenSpec — what changes and how belong to the proposal, trim it')
    elif fm.get('status') != 'done' and n > MAX_LINES.get(fm.get('size'), 99):
        warnings.append(f'{rel}: {n} lines on a {fm.get("size")} card — the plan is in it, trim it')
    # a criterion a decision changed is not rewritten: the close adds `> Closure: AC4 changed — …` under the criteria
    closure = [l[1:].strip() for l in section(body, 'Acceptance criteria').split('\n') if l.startswith('>') and l[1:].strip()]
    origin = re.search(r'^\*\*Origin:\*\*\s*(.+)$', body, re.M)
    out = re.sub(r'^>.*$', '', section(body, 'Out of scope'), flags=re.M).strip()   # the closure quote is not scope
    return {'id': cid, 'path': rel, 'title': v.title_of(s), 'fm': fm, 'acs': acs, 'origin': origin.group(1) if origin else '',
            'changes': section(body, 'What changes'), 'constraints': section(body, 'Constraints', 'Non-negotiable constraints'),
            'out': out, 'closure': closure, 'time': times(fm)}


def mins(x):
    """'1h18' · '2h' · '0.5h' · '30m' · '1d' (8h) · '0.3' (hours) → minutes; None if unreadable (e.g. '98h12 calendar')."""
    x = (x or '').strip()
    if m := re.fullmatch(r'(\d+)h(\d{2})', x): return int(m.group(1)) * 60 + int(m.group(2))
    if m := re.fullmatch(r'(\d+(?:\.\d+)?)\s*([mhd]?)', x): return round(float(m.group(1)) * {'m': 1, 'd': 480}.get(m.group(2), 60))
    return None


def times(fm):
    """The card's two counts, each with how it was obtained. Nothing here adds the agent's time to the person's."""
    est, est_mark = (mins(fm.get('estimate_rev')), MARKS['est']) if fm.get('estimate_rev') else (mins(fm.get('estimate')), '')
    if mins(fm.get('agent_rev')) is not None:          # before 0.9: a correction written beside the original wins, and is marked
        ag, ag_mark = mins(fm['agent_rev']), MARKS['rev']
    elif mins(fm.get('agent_measured')) is not None:
        ag, ag_mark = mins(fm['agent_measured']), ''
    else:
        ag, ag_mark = mins(fm.get('agent_clock')), MARKS['clock']
    measured = mins(fm.get('person_measured', fm.get('pm_measured')))
    declared = mins(fm.get('person_declared', fm.get('hours_pm')))
    if 'pause_threshold' in fm:   # the rule with two thresholds: measured under them, declared over them — two parts of one count
        pm, pm_mark = (measured or 0) + (declared or 0) if measured is not None or declared is not None else None, ''
    elif measured is not None:    # before 0.9: pauses only, cut at 10 minutes; the declared figure was a total of its own
        pm, pm_mark = measured, MARKS['old']
    else:
        pm, pm_mark = declared, MARKS['decl']
    why = 'no agent time' if ag is None else 'no person time' if pm is None else ''
    return {'est': est, 'est_mark': est_mark, 'ag': ag, 'ag_mark': ag_mark, 'pm': pm, 'pm_mark': pm_mark,
            'measured': measured, 'declared': declared, 'unassigned': mins(fm.get('person_unassigned')),
            'est_ag': mins(fm.get('estimate_agent')), 'est_pm': mins(fm.get('estimate_pm')),
            'valid': not why, 'why': why}


def debt():
    p = os.path.join(v.ROOT, 'DEBT.md')
    rows = [[x.strip() for x in l.strip().strip('|').split('|')] for l in open(p, encoding='utf-8') if re.match(r'\| D-?\d', l)] if os.path.exists(p) else []
    closed = lambda r: len(r) > 5 and r[5].lower().startswith(('settled', 'saldato', 'card'))
    return rows, sum(1 for r in rows if not closed(r))


# ── writing ────────────────────────────────────────────────────────────────────────────────────────────

def esc(s):
    s = html.escape(s)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    return re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', s)


def block(s):
    out, items = [], []
    for line in s.split('\n'):
        m = re.match(r'^\s*(?:[-*]|\d+\.) (.*)$', line)
        if m:
            items.append(f'<li>{esc(m.group(1))}</li>')
        elif line.strip():
            if items: out.append('<ul>' + ''.join(items) + '</ul>'); items = []
            out.append(f'<p>{esc(line)}</p>')
    if items: out.append('<ul>' + ''.join(items) + '</ul>')
    return ''.join(out)


def fmt(m):
    return '—' if m is None else f'{m}m' if m < 60 else v.hm(m)


def pct(a, b):
    return f'{round(100 * a / b)}%' if b else '—'


def now(cards):
    live = [c for c in cards if c['fm'].get('status') in ('in_progress', 'review')]
    if live:
        c = live[0]; fm = c['fm']
        m = v.measure(os.path.join(v.PRODUCT, c['path']), v.read(os.path.join(v.PRODUCT, c['path'])), v.now())
        so_far = (f'<p>So far, from the register: agent {v.timing.hm(m["agent"])} · person {v.timing.hm(m["person_measured"])} measured'
                  + (f' · {len(m["asked"])} long pause(s) to ask about at close' if m['asked'] else '') + '</p>') if m and m['agent'] is not None else ''
        what = (f'PR #{fm.get("pr")} is approved — waiting for the person: <code>/varco:close</code>' if fm['status'] == 'review'
                else f'In progress since {fm.get("started", "?")[:16].replace("T", " ")} — missing: the PR approved by the reviewer, then <code>go.py ready</code>')
        return f'<section class="now"><span class="tag">{c["id"]} · in flight</span><h1>{esc(c["title"])}</h1><p>{what}</p>{so_far}</section>'
    ready = [c for c in cards if c['fm'].get('status') == 'ready']
    if ready:
        return (f'<section class="now"><span class="tag">{ready[0]["id"]} · next</span><h1>{esc(ready[0]["title"])}</h1>'
                f'<p>Ready — starts with <code>/varco:go</code></p></section>')
    return '<section class="now"><span class="tag">idle</span><h1>No card ready</h1><p>Missing: a card — <code>/varco:card</code></p></section>'


def against(rows, k, e):
    """A count against its own estimate, on the cards that carry that estimate: ('87%', 'on 5 cards') or None."""
    rs = [r for r in rows if r['time'][e] is not None]
    return (pct(sum(r['time'][k] for r in rs), sum(r['time'][e] for r in rs)), f'of its estimate, on {len(rs)} card(s)') if rs else None


def tiles(cards, rows, open_debt):
    done = [c for c in cards if c['fm'].get('status') == 'done']
    none = 'no valid time yet'
    def count(k, e):
        a = against(rows, k, e)
        return (fmt(sum(r['time'][k] for r in rows)) if rows else '—', f'{a[0]} {a[1]}' if a else 'no estimate of its own' if rows else none)
    un = sum(r['time']['unassigned'] or 0 for r in rows)
    t = [(len(done), 'cards closed', ''), (len(cards) - len(done), 'cards open', ''),
         (count('ag', 'est_ag')[0], 'agent time', count('ag', 'est_ag')[1]),
         (count('pm', 'est_pm')[0], 'person time', count('pm', 'est_pm')[1]),
         (fmt(un) if rows else '—', 'long pauses unassigned', 'asked at close, no answer' if un else ''),
         (open_debt, 'debt items open', '')]
    return '<section class="tiles">' + ''.join(f'<div><b>{n}</b><span>{l}</span><small>{s}</small></div>' for n, l, s in t) + '</section>'


def legend(rows, left):
    used = {r['time'][k] for r in rows for k in ('ag_mark', 'est_mark', 'pm_mark')}
    notes = [f'{MARKS["clock"]} wall clock, not measured by the hooks: an upper bound (for migrated cards it runs to closure, waits included)',
             f'{MARKS["rev"]} agent time estimated by the person after closure (the original stays in the card)',
             f'{MARKS["est"]} estimate revised after closure (the original stays in the card)',
             f'{MARKS["decl"]} person time declared at close, not measured (no register when the card closed)',
             f'{MARKS["old"]} person time measured before 0.9: pauses only, each cut at 10 minutes']
    out = [n for n, m in zip(notes, (MARKS['clock'], MARKS['rev'], MARKS['est'], MARKS['decl'], MARKS['old'])) if m in used]
    out.append('Agent and person are two counts that overlap: a short stretch in which the agent works and the person watches is in both. '
               'They are not added together, and neither is how long the card took')
    if any('pause_threshold' in r['fm'] for r in rows):
        out.append('Person time: measured under the thresholds written on each card, declared at close for the longer pauses. '
                   'What is declared is the person\'s word')
    if left:
        out.append(f'{len(left)} closed card(s) left out of every total: ' + '; '.join(f'{c["id"]} ({c["time"]["why"]})' for c in left))
    return '<ul class="notes">' + ''.join(f'<li>{esc(n)}</li>' for n in out) + '</ul>' if out else ''


def chart(rows):
    """Per card, two bars side by side — the agent's count and the person's — each with a dashed tick at its own
    estimate, in the bar's colour. A vertical line parts the cards closed before the rule with two thresholds from
    those closed with it (`pause_threshold` on the card): the measures on its two sides are not comparable."""
    W, H, L, R, T, B = 760, 300, 52, 16, 18, 46
    top = max(max(x for x in (r['time'][k] for k in ('ag', 'pm', 'est_ag', 'est_pm')) if x is not None) for r in rows)
    ymax = max(60, -(-top // 60) * 60)
    step = next((s for s in (30, 60, 120, 240, 480, 960) if ymax / s <= 6), ymax)
    X = lambda i: L + (W - L - R) * (i + .5) / len(rows)
    Y = lambda m: T + (H - T - B) * (1 - m / ymax)
    g = [f'<line x1="{L}" y1="{Y(m):.0f}" x2="{W - R}" y2="{Y(m):.0f}" class="grid"/>'
         f'<text x="{L - 8}" y="{Y(m) + 4:.0f}" class="ax" text-anchor="end">{fmt(m) if m else "0"}</text>' for m in range(0, ymax + 1, step)]
    g.append(f'<line x1="{L}" y1="{T}" x2="{L}" y2="{H - B}" class="axis"/><line x1="{L}" y1="{H - B}" x2="{W - R}" y2="{H - B}" class="axis"/>'
             f'<text x="14" y="{T + (H - T - B) / 2:.0f}" class="ax" transform="rotate(-90 14 {T + (H - T - B) / 2:.0f})" text-anchor="middle">hours</text>'
             f'<text x="{(L + W - R) / 2:.0f}" y="{H - 6}" class="ax" text-anchor="middle">closed cards, in the order they ran</text>')
    bw = min(26, (W - L - R) / len(rows) * .3)
    for i, r in enumerate(rows):
        t = r['time']
        # each tick overhangs its bar on the outer side only, so two equal estimates do not run into one line
        for x, k, e, cls, left, right in ((X(i) - bw - 1, 'ag', 'est_ag', 'ag', 3, 0), (X(i) + 1, 'pm', 'est_pm', 'pm', 0, 3)):
            g.append(f'<rect x="{x:.1f}" y="{Y(t[k]):.1f}" width="{bw:.1f}" height="{Y(0) - Y(t[k]):.1f}" class="{cls}"/>')
            if t[e] is not None:
                g.append(f'<line x1="{x - left:.1f}" y1="{Y(t[e]):.1f}" x2="{x + bw + right:.1f}" y2="{Y(t[e]):.1f}" class="est est-{cls}"/>')
        g.append(f'<text x="{X(i):.1f}" y="{H - B + 17}" class="ax id" text-anchor="middle">{r["id"]}{t["ag_mark"]}{t["pm_mark"]}</text>')
    first = next((i for i, r in enumerate(rows) if 'pause_threshold' in r['fm']), None)   # the first card closed with the rule
    if first:   # not None and not 0: there are cards on both sides
        x = (X(first - 1) + X(first)) / 2
        g.append(f'<line x1="{x:.1f}" y1="{T}" x2="{x:.1f}" y2="{H - B}" class="rule"/>'
                 f'<text x="{x + 5:.1f}" y="{T + 9}" class="ax rule-label">time rule 0.9</text>')
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Agent time and person time per closed card, each against its own estimate">{"".join(g)}</svg>'


def breakdown(rows):
    """Agent and person side by side, each against its own estimate. No column adds one to the other."""
    def person(t):
        parts = (f'<small> = {fmt(t["measured"])} measured + {fmt(t["declared"])} declared</small>'
                 if t.get('split') and t.get('measured') is not None and t.get('declared') is not None else '')
        un = f'<small> · {fmt(t["unassigned"])} unassigned</small>' if t.get('unassigned') else ''
        return f'{fmt(t["pm"])}{t["pm_mark"]}{parts}{un}'
    cell = lambda t: (f'<td>{fmt(t["ag"])}{t["ag_mark"]}</td><td>{fmt(t["est_ag"])}</td><td>{pct(t["ag"], t["est_ag"]) if t["est_ag"] else "—"}</td>'
                      f'<td>{person(t)}</td><td>{fmt(t["est_pm"])}</td><td>{pct(t["pm"], t["est_pm"]) if t["est_pm"] else "—"}</td>')
    head = ('<tr><th>Card</th><th>Agent</th><th>estimated</th><th>of estimate</th>'
            '<th>Person</th><th>estimated</th><th>of estimate</th></tr>')
    body = ''.join(f'<tr><td><code>{r["id"]}</code> {esc(r["title"])}</td>{cell(dict(r["time"], split="pause_threshold" in r["fm"]))}</tr>' for r in rows)
    def sums(rs):   # a count is compared with its estimate only on the cards that carry that estimate
        out = {'ag_mark': '', 'pm_mark': '', 'unassigned': sum(r['time']['unassigned'] or 0 for r in rs)}
        for k, e in (('ag', 'est_ag'), ('pm', 'est_pm')):
            every = all(r['time'][e] is not None for r in rs)
            out[k] = sum(r['time'][k] for r in rs)
            out[e] = sum(r['time'][e] for r in rs) if every else None
        return out
    total = f'<tr class="total"><td>All {len(rows)} cards</td>{cell(sums(rows))}</tr>'
    by_size = ''
    for size in SIZE:
        rs = [r for r in rows if r['fm'].get('size') == size]
        if rs:
            by_size += f'<tr class="size"><td>{size.capitalize()} cards · {len(rs)}</td>{cell(sums(rs))}</tr>'
    return f'<table class="data">{head}{body}{total}{by_size}</table>'


def detail(c):
    fm, t, out = c['fm'], c['time'], []
    est = f'estimate {fmt(t["est"])}{t["est_mark"]}' + (f' (agent {fmt(t["est_ag"])} + person {fmt(t["est_pm"])})'
                                                         if t['est_ag'] is not None and t['est_pm'] is not None else '')
    facts = [fm.get('size', '?'), f'gate {fm.get("gate", "?")}', est]
    if fm.get('status') == 'done':
        facts += [f'agent {fmt(t["ag"])}{t["ag_mark"]}']
        if 'pause_threshold' in fm:
            facts += [f'person {fmt(t["measured"])} measured', f'person {fmt(t["declared"])} declared'] + (
                [f'{fmt(t["unassigned"])} of long pauses unassigned'] if t['unassigned'] else []) + [
                f'pauses up to {fm["pause_threshold"]}, agent stretches up to {fm.get("watch_threshold", "?")}']
        else:
            facts += [f'person {fmt(t["pm"])}{t["pm_mark"]}']
        facts += [f'closed {fm.get("closed_at", "?")[:10]}']
    if fm.get('pr'): facts.append(f'PR #{fm["pr"]}')
    if fm.get('change'): facts.append(f'OpenSpec change {fm["change"]}')
    out.append('<p class="facts">' + ''.join(f'<span>{esc(f)}</span>' for f in facts) + '</p>')
    for title, key in (('Why', 'origin'), ('What changes', 'changes'), ('Constraints', 'constraints')):
        if c[key]: out.append(f'<h4>{title}</h4>' + block(c[key]))
    if c['acs']:
        passed = fm.get('status') == 'done'   # the boxes are ticked in the PR: a closed card passed them all
        out.append('<h4>Acceptance criteria</h4>' + ''.join(
            f'<p class="ac">{"✓ passed" if passed or a["done"] else "○ open"} · {esc(a["text"])} <span class="lvl">{a["level"] or "—"}</span></p>' for a in c['acs']))
        out.append(''.join(f'<p class="ac">{esc(l)}</p>' for l in c['closure']))
    if c['out']: out.append('<h4>Out of scope</h4>' + block(c['out']))
    out.append(f'<p class="path"><code>{c["path"]}</code></p>')
    return ''.join(out)


def cards_html(cards):
    groups = [('In flight', ('in_progress', 'review')), ('Ready', ('ready',)), ('Backlog', ('todo',)), ('Closed', ('done',))]
    out = ''
    for label, st in groups:
        g = [c for c in cards if c['fm'].get('status') in st]
        if label == 'Closed': g.reverse()
        if g:
            out += f'<h3>{label} · {len(g)}</h3>' + ''.join(
                f'<details class="card"><summary><code>{c["id"]}</code> {esc(c["title"])}'
                f'<span class="meta">{c["fm"].get("size", "")}{" · agent " + fmt(c["time"]["ag"]) + " · person " + fmt(c["time"]["pm"]) if c["fm"].get("status") == "done" and c["time"]["valid"] else ""}</span>'
                f'</summary>{detail(c)}</details>' for c in g)
    return out


def render(cards):
    done = sorted((c for c in cards if c['fm'].get('status') == 'done'), key=lambda c: c['fm'].get('started', ''))
    rows, left = [c for c in done if c['time']['valid']], [c for c in done if not c['time']['valid']]
    drows, open_debt = debt()
    effort = (f'<h2>Agent time and person time</h2><div class="key"><span><i class="k-ag"></i>agent</span><span><i class="k-pm"></i>person</span>'
              f'<span><i class="k-est k-est-ag"></i><i class="k-est k-est-pm"></i>estimate, each count its own</span></div>{chart(rows)}{legend(rows, left)}'
              f'<h2>Breakdown</h2>{breakdown(rows)}') if rows else f'<h2>Agent time and person time</h2><p class="muted">No closed card with a valid time yet.</p>{legend([], left)}'
    debt_html = (f'<details class="fold"><summary>{open_debt} open · {len(drows) - open_debt} closed — show the register</summary><table class="data">'
                 '<tr><th>ID</th><th>Class</th><th>Debt</th><th>State</th></tr>' + ''.join(
                     f'<tr><td><code>{r[0]}</code></td><td>{esc(r[1] if len(r) > 1 else "")}</td><td>{esc(r[3] if len(r) > 3 else "")}</td>'
                     f'<td>{esc(r[5] if len(r) > 5 else "")}</td></tr>' for r in drows) + '</table></details>') if drows else ''
    log = [l[2:].strip() for l in open(v.LOG, encoding='utf-8') if l.startswith('- 20')] if os.path.exists(v.LOG) else []
    line = lambda l: f'<p class="log">{esc(l)}</p>'
    log_html = ''.join(map(line, reversed(log[-8:]))) + (
        f'<details class="fold"><summary>{len(log) - 8} earlier lines</summary>{"".join(map(line, reversed(log[:-8])))}</details>' if len(log) > 8 else '')
    name = re.search(r'^# STATUS — (.+)$', v.read(os.path.join(v.ROOT, 'STATUS.md')), re.M) if os.path.exists(os.path.join(v.ROOT, 'STATUS.md')) else None
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(name.group(1)) if name else 'Board'} · board</title><style>{CSS}</style></head><body><main>
<header><b>{esc(name.group(1)) if name else 'Board'}</b><span>generated {datetime.datetime.now():%Y-%m-%d %H:%M}</span></header>
{now(cards)}{tiles(cards, rows, open_debt)}{effort}<h2>Cards</h2>{cards_html(cards)}<h2>Debt</h2>{debt_html or '<p class="muted">No debt recorded.</p>'}
<h2>Log</h2>{log_html}</main></body></html>"""


CSS = """:root{--ink:#1b1b19;--muted:#6f6f68;--line:#e6e5e0;--soft:#f7f7f4;--ag:#0f8a6b;--pm:#5b4fc4;--est:#9a9a92}
*{box-sizing:border-box}body{margin:0;background:#fff;color:var(--ink);font:15px/1.55 -apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:880px;margin:0 auto;padding:32px 24px 72px}header{display:flex;justify-content:space-between;color:var(--muted);font-size:13px}
header b{color:var(--ink);font-size:15px}h1{font-size:28px;line-height:1.25;margin:6px 0 6px;font-weight:650}
h2{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:44px 0 14px;font-weight:600}
h3{font-size:14px;margin:22px 0 6px;color:var(--muted);font-weight:600}h4{font-size:13px;margin:16px 0 4px;color:var(--muted)}
.now{margin-top:28px;padding:26px 28px;border:1px solid var(--line);border-radius:14px}.now p{margin:0;color:var(--muted)}
.tag{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--ag);font-weight:600}
.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-top:20px}
.tiles div{border:1px solid var(--line);border-radius:12px;padding:16px 18px;display:flex;flex-direction:column}
.tiles b{font-size:30px;font-weight:650;line-height:1.1;font-variant-numeric:tabular-nums}.tiles span{font-size:13px;margin-top:4px}
.tiles small{font-size:12px;color:var(--muted);min-height:16px}.tiles div:nth-child(3) b{color:var(--ag)}.tiles div:nth-child(4) b{color:var(--pm)}
svg{width:100%;height:auto;display:block}.grid{stroke:var(--line)}.axis{stroke:var(--est)}.ax{font-size:11px;fill:var(--muted)}.ax.id{fill:var(--ink);font-weight:600}
.ag{fill:var(--ag)}.pm{fill:var(--pm)}.est{fill:none;stroke-width:2;stroke-dasharray:4 3}.est-ag{stroke:var(--ag)}.est-pm{stroke:var(--pm)}.rule{stroke:var(--est);stroke-width:1}
.key{display:flex;gap:18px;flex-wrap:wrap;font-size:13px;color:var(--muted);margin-bottom:6px}.key i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.k-ag{background:var(--ag)}.k-pm{background:var(--pm)}.k-est{height:0!important;width:18px!important;border-radius:0!important;vertical-align:4px!important}
.k-est{border-top:2px dashed var(--ink)}.k-est-ag{border-top-color:var(--ag)}.k-est-pm{border-top-color:var(--pm)}
.notes{font-size:12.5px;color:var(--muted);padding-left:18px;margin:8px 0 0}
table.data{width:100%;border-collapse:collapse;font-size:13.5px;font-variant-numeric:tabular-nums}
.data th{text-align:left;font-weight:600;color:var(--muted);font-size:12px;border-bottom:1px solid var(--ink);padding:6px 8px 6px 0}
.data td{border-bottom:1px solid var(--line);padding:7px 8px 7px 0;vertical-align:top}.data td:nth-child(2){color:var(--ag)}.data td:nth-child(5){color:var(--pm)}.data small{color:var(--muted)}
.data .total td{border-top:1px solid var(--ink);border-bottom:0;font-weight:600}.data .size td{background:var(--soft);color:var(--muted)!important;border-bottom:2px solid #fff}
.card{border-bottom:1px solid var(--line);padding:10px 2px}.card summary{cursor:pointer;list-style:none}.card summary::-webkit-details-marker{display:none}
.card summary::before{content:"+";display:inline-block;width:16px;color:var(--muted)}.card[open] summary::before{content:"−"}
.meta{float:right;color:var(--muted);font-size:13px}.card>*:not(summary){margin-left:16px}
.facts span{display:inline-block;background:var(--soft);border-radius:6px;padding:2px 9px;margin:8px 6px 0 0;font-size:12.5px}
.ac{margin:4px 0}.lvl{color:var(--muted);font-size:12px}.path{color:var(--muted);font-size:12px}ul{margin:4px 0;padding-left:20px}p{margin:4px 0}
.fold summary{cursor:pointer;color:var(--muted);padding:8px 0}.log{font-size:13px;color:var(--muted);border-bottom:1px solid var(--line);padding:5px 0;margin:0}
.muted{color:var(--muted)}code{font-size:12.5px;font-family:ui-monospace,Menlo,monospace}
@media print{main{padding:0}details{display:block}details>*{display:block}.card summary::before{content:""}}
@media(max-width:640px){.tiles{grid-template-columns:repeat(2,1fr)}.meta{display:none}}"""


def main():
    errors, warnings = [], []
    only = next((x for x in sys.argv[1:] if re.fullmatch(r'F\d+', x)), None)
    cards = [c for f in v.cards() if (c := parse(f, errors, warnings)) and (not only or c['id'] == only)]
    if only:
        errors = [e for e in errors if os.path.basename(e.split(':')[0]).startswith(only)]
    for e in errors: print('✗', e)
    for w in warnings: print('⚠', w)
    if '--check' in sys.argv:
        print(f'{len(cards)} cards · {len(errors)} errors · {len(warnings)} warnings')
    else:
        out = os.path.join(v.ROOT, 'board.html')
        v.write(out, render(cards))
        print(f'board: {os.path.relpath(out, v.PRODUCT)} · {len(cards)} cards · {len(errors)} errors')
        if '--open' in sys.argv:
            import webbrowser; webbrowser.open('file://' + out)
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
