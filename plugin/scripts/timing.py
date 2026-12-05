"""timing.py — the time rule, computed from the hooks' register. Pure functions: no project, no clock of its own.

The rule:
1. The agent has its own count: the time it works, its subagents included. It never enters the person's.
2. Two thresholds give the person their time: a pause before a message of theirs, up to the pause threshold; a
   stretch in which the agent works and they watch, up to the watch threshold.
3. A longer pause the register cannot tell: the person is asked at close, and trusted. A longer agent stretch is
   not the person's time and is not asked about (they can declare it as other time).
4. The two counts overlap and are never added together.
5. Time is counted per card, not per session: a minute counts once.

The register is the datum; every number here is derived from it and can be computed again.
"""
import json, datetime

IDLE_AUTO = 3      # seconds: a shorter pause is the harness going on alone
LONG = 3600        # seconds: an agent stretch longer than this is listed at close, to keep or correct
PAUSE = 1200       # seconds, default pause_threshold: a pause up to this is the person's time; beyond, they are asked
WATCH = 300        # seconds, default watch_threshold: an agent stretch up to this is also the person's time
HAND_TAGS = {'pasted_content'}   # tags a hand-written message can open with


def parse_time(s):
    t = datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
    return t if t.tzinfo else t.astimezone()


def load(path):
    """The register's rows, each with its time in `t`, in time order. Unreadable lines are skipped."""
    out = []
    try:
        with open(path, encoding='utf-8') as f:
            lines = f.readlines()
    except OSError:
        return out
    for line in lines:
        try:
            e = json.loads(line); e['t'] = parse_time(e['ts'])
        except (ValueError, KeyError, TypeError):
            continue
        out.append(e)
    return sorted(out, key=lambda e: e['t'])


def seconds(x):
    """'20m' · '1h' · '1h30' · '90s' → seconds; None if unreadable."""
    x = str(x or '').strip()
    h, _, rest = x.partition('h') if 'h' in x else ('', '', x)
    try:
        if h != '' and (rest == '' or rest.isdigit()):
            return int(h) * 3600 + int(rest or 0) * 60
        if x.endswith('m'):
            return int(float(x[:-1]) * 60)
        if x.endswith('s'):
            return int(float(x[:-1]))
    except ValueError:
        pass
    return None


def minutes(secs):
    return int(round(secs / 60))


def hm(secs):
    m = minutes(secs)
    return f'{m // 60}h{m % 60:02d}'


def length(span):
    return (span[1] - span[0]).total_seconds()


def merged(spans):
    """The union of the spans, as a sorted list of spans that do not touch."""
    out = []
    for a, b in sorted((s[0], s[1]) for s in spans):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def total(spans):
    return sum(length(s) for s in merged(spans))


def clip(spans, start, end):
    return [(max(s[0], start), min(s[1], end)) for s in spans if s[1] > start and s[0] < end]


def minus(spans, holes):
    """What is left of the spans once the holes are taken out. A hole of no length splits nothing."""
    holes, out = [h for h in merged(holes) if h[1] > h[0]], []
    for a, b in merged(spans):
        cur = a
        for x, y in holes:
            if y <= cur or x >= b:
                continue
            if x > cur:
                out.append((cur, x))
            cur = max(cur, y)
        if cur < b:
            out.append((cur, b))
    return out


def stretches(evs, now=None):
    """The agent's stretches and the person's pauses, session by session.

    A stretch starts at a message and ends at its Stop; when the next message in the session is automatic, the
    wait and the turn that follows belong to the same stretch. A pause runs from the end of a stretch to the
    next message written by hand.

    A question to the person inside a turn (AskUserQuestion, from its PreToolUse to its PostToolUse) is a pause
    too: the stretch ends where the question appears and a new one starts at the answer.

    Which messages are automatic (the harness resuming the agent when a background subagent reports back):
    - rows written since 0.9.1 carry `tag`, the name of the tag the message opens with: a message that opens with
      a tag is the harness's, except the tags in HAND_TAGS, which wrap what the person pasted;
    - older rows have no such field. Heuristic: automatic when it arrives within IDLE_AUTO seconds after a
      SubagentStop of the same session. Only a SubagentStop with an agent type counts: Claude Code also runs
      agents of its own (prompt suggestions) that stop, with an empty type, a second after every turn.

    A stretch that never records its end is closed at the last event recorded in its session and marked open.
    The one exception is the caller: with `now`, the open stretch of the session that wrote the register's last
    event (heuristic: the turn running this script) runs to `now`.

    Returns (stretches, pauses): [(start, end, session, open)], [(start, end, session)].
    """
    hook = [e for e in evs if e.get('session_id') and e.get('event') != 'Answer']
    caller = hook[-1]['session_id'] if hook and now else None
    by = {}
    for e in hook:
        by.setdefault(e['session_id'], []).append(e)
    out, pauses = [], []
    for sid, rows in by.items():
        cur, running, stop, asked = None, False, None, None   # asked: since when a question waits for the person
        subs = [e['t'] for e in rows if e['event'] == 'SubagentStop' and e.get('agent_type')]   # row order within one second is not reliable
        for e in rows:
            if e['event'] == 'PreToolUse' and e.get('tool') == 'AskUserQuestion':
                if running and cur and asked is None:
                    out.append((cur[0], e['t'], sid, False))
                    cur, asked = None, e['t']
            elif asked is not None and e['event'] in ('PostToolUse', 'PostToolUseFailure', 'UserPromptSubmit', 'Stop', 'SessionEnd'):
                if e['event'] not in ('Stop', 'SessionEnd') and (e['t'] - asked).total_seconds() >= IDLE_AUTO:
                    pauses.append((asked, e['t'], sid))   # answered: in the dialog, or by writing over it
                asked = None
                if e['event'] in ('Stop', 'SessionEnd'):
                    running, stop = False, e['t'] if e['event'] == 'Stop' else None
                else:
                    cur = [e['t'], e['t']]
            elif e['event'] == 'UserPromptSubmit':
                if not running:
                    if 'tag' in e:
                        manual = not e['tag'] or e['tag'] in HAND_TAGS
                    else:
                        manual = not any(0 <= (e['t'] - t).total_seconds() <= IDLE_AUTO for t in subs)
                    if not (cur and stop is not None and not manual):   # otherwise an automatic wait: the stretch goes on
                        if cur:
                            out.append((cur[0], cur[1], sid, False))
                        if stop is not None and manual and (e['t'] - stop).total_seconds() >= IDLE_AUTO:
                            pauses.append((stop, e['t'], sid))
                        cur = [e['t'], e['t']]
                    running = True
                stop = None
            elif e['event'] == 'Stop':
                if running and cur:
                    cur[1], running = e['t'], False
                stop = e['t']
            elif e['event'] == 'SessionEnd' and running and cur:   # the session closed under a turn: the agent stopped there
                cur[1], running, stop = e['t'], False, None
        if cur:
            if running:
                cur[1] = max(now, rows[-1]['t']) if sid == caller else rows[-1]['t']
            out.append((cur[0], cur[1], sid, running and sid != caller))
    return sorted(out), sorted(pauses)


def subagents(evs):
    """Each subagent run from its start to its stop: [(start, end, session)]. It may go on in the background after the
    turn that launched it has ended. An agent_id is reused when a subagent is resumed, so runs are paired in order:
    a start, then the next stop of the same id. Only a safe pair counts: a second start while the id is still open
    discards both (which start the stop belongs to cannot be told), and a run with no start or no stop is dropped."""
    opened, out = {}, []
    for e in evs:
        k = e.get('agent_id')
        if e.get('event') == 'SubagentStart':
            opened[k] = None if k in opened else (e['t'], e.get('session_id'))
        elif e.get('event') == 'SubagentStop' and k in opened:
            run = opened.pop(k)
            if run:
                out.append((run[0], e['t'], run[1]))
    return sorted(out)


def answers(evs, card):
    """What the person answered at close for this card, from the register: {(kind, start): minutes}. The file is
    only ever appended to, so for the same stretch the last answer wins. `other` has no start."""
    out = {}
    for e in evs:
        if e.get('event') == 'Answer' and e.get('card') == card:
            try:
                key = (e['kind'], parse_time(e['start']) if e.get('start') else None)
                out[key] = max(0, int(e['minutes']))
            except (KeyError, ValueError, TypeError):
                continue
    return out


def measure(evs, agent_window, person_window, pause=PAUSE, watch=WATCH, card=None, now=None):
    """The card's times under the rule. Windows are (start, end); `agent_window` may be None (card not started).

    agent            seconds the agent worked in its window: the union of its stretches and of its subagents' safe
                     runs, corrections applied
    agent_raw        the same without the person's corrections
    guard            stretches over LONG or left open, to keep or correct: [(start, end, open, covered, minutes or
                     None)]. `covered` is the part of the stretch in which a subagent was running: a subagent always
                     counts, so a correction never brings the stretch below it
    person_measured  seconds: the union, across sessions, of the pauses up to `pause` and the agent stretches up to
                     `watch`
    asked            what is left of the longer pauses once what is already the person's time and the longer agent
                     stretches of other sessions are taken out, where still over `pause`: [(start, end, minutes or None)]
    person_declared  seconds the person answered for those, plus `other`
    person_unassigned seconds of asked pauses with no answer
    Agent and person are two counts: nothing here adds one to the other.
    """
    sts, pauses = stretches(evs, now)
    given = answers(evs, card) if card else {}
    res = {'pause_threshold': pause, 'watch_threshold': watch}

    res['guard'], res['agent'], res['agent_raw'] = [], None, None
    if agent_window:
        a0, a1 = agent_window
        subs = clip(subagents(evs), a0, a1)
        inside = [s for s in sts if (s[1] > a0 and s[0] < a1) or (s[3] and a0 <= s[0] < a1)]
        kept, fixed = [], 0
        for s in inside:
            part = clip([s], a0, a1)
            if not (s[3] or total(part) > LONG):   # the guard is for stretches only
                kept.append(s); continue
            covered = total(clip(subs, part[0][0], part[0][1])) if part else 0
            mins = given.get(('agent', s[0]))
            res['guard'].append((s[0], s[1], s[3], covered, mins))
            if mins is None:
                kept.append(s)
            else:   # the person's figure replaces the stretch; what its subagents covered stays in the union
                fixed += max(0, mins * 60 - covered)
        res['agent_raw'] = total(clip(inside, a0, a1) + subs)
        res['agent'] = total(clip(kept, a0, a1) + subs) + fixed

    p0, p1 = person_window
    short = [p for p in pauses if length(p) <= pause] + [s for s in sts if length(s) <= watch and not s[3]]
    long_pauses = [p for p in pauses if length(p) > pause]
    long_agent = [s for s in sts if length(s) > watch or s[3]]
    res['person_measured'] = total(clip(short, p0, p1))
    left = minus(clip(long_pauses, p0, p1), clip(short, p0, p1) + clip(long_agent, p0, p1))
    res['asked'], declared, unassigned = [], given.get(('other', None), 0) * 60, 0
    for a, b in left:
        if (b - a).total_seconds() <= pause:
            continue
        got = [m for (kind, start), m in given.items() if kind == 'pause' and start is not None and a <= start < b]
        mins = min(sum(got), minutes((b - a).total_seconds())) if got else None
        res['asked'].append((a, b, mins))
        if mins is None:
            unassigned += (b - a).total_seconds()
        else:
            declared += mins * 60
    res['person_declared'], res['person_unassigned'] = declared, unassigned
    return res
