"""What the Varco scripts share: where the project is, cards, frontmatter, LOG, the process commit.

A Varco project is a product repository with `.varco/` inside it: the process (cards, STATUS, LOG,
DEBT, ADRs), a git repository of its own that the product ignores. Every command runs from the
product folder; in a worktree `.varco` is a symlink back to the main checkout.
"""
import os, re, sys, glob, json, subprocess, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timing


def find_project():
    """The product folder: CLAUDE_PROJECT_DIR, or the cwd and its parents, the first one holding `.varco/`.
    In a git worktree `.varco` is missing (it is ignored): link it back to the main checkout."""
    start = os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd()
    p = os.path.abspath(start)
    while True:
        if os.path.isdir(os.path.join(p, '.varco')):
            return p
        common = subprocess.run(['git', '-C', p, 'rev-parse', '--git-common-dir'], capture_output=True, text=True).stdout.strip()
        if common:
            main = os.path.dirname(os.path.realpath(common if os.path.isabs(common) else os.path.join(p, common)))
            top = subprocess.run(['git', '-C', p, 'rev-parse', '--show-toplevel'], capture_output=True, text=True).stdout.strip()
            if top and main != top and os.path.isdir(os.path.join(main, '.varco')):
                os.symlink(os.path.join(main, '.varco'), os.path.join(top, '.varco'))
                print(f'· .varco linked back to the main checkout ({main})')
                return top
        if os.path.dirname(p) == p:
            sys.exit(f'✗ no Varco project in {start} or above (no .varco/). Add it with bin/varco-init.py')
        p = os.path.dirname(p)


PRODUCT = find_project()
ROOT = os.path.realpath(os.path.join(PRODUCT, '.varco'))
CARDS = os.path.join(ROOT, 'cards')
LOG = os.path.join(ROOT, 'LOG.md')
SESSIONS = os.path.join(ROOT, 'sessions.jsonl')   # the register: written by the plugin's hook (and by close.py, the answers), never rewritten


def main_branch():
    """The product's main branch: what origin/HEAD points at; `main` when it is not set."""
    ref = subprocess.run(['git', '-C', PRODUCT, 'symbolic-ref', '--short', 'refs/remotes/origin/HEAD'], capture_output=True, text=True).stdout.strip()
    return ref.split('/', 1)[1] if '/' in ref else 'main'


def cards(status=None):
    return sorted(f for f in glob.glob(os.path.join(CARDS, 'F*.md')) if status is None or field(read(f), 'status') in status)


def cid_of(path):
    return os.path.basename(path).split('-')[0].removesuffix('.md')


def read(path):
    return open(path, encoding='utf-8').read()


def write(path, s):
    open(path, 'w', encoding='utf-8').write(s)


def field(s, k, default=None):
    m = re.search(rf'^{k}: (.+)$', s, re.M)
    return m.group(1).strip() if m else default


def set_field(s, k, v):
    if re.search(rf'^{k}:', s, re.M):
        return re.sub(rf'^{k}: .*$', f'{k}: {v}', s, count=1, flags=re.M)
    return s.replace('\n---\n', f'\n{k}: {v}\n---\n', 1)


def title_of(s):
    m = re.search(r'^# F\d+ · (.+)$', s, re.M)
    return m.group(1).strip() if m else ''


def live():
    """The card in flight (WIP=1): in_progress or review."""
    return cards(('in_progress', 'review'))


def now():
    return datetime.datetime.now().astimezone()


def iso(t):
    return t.isoformat(timespec='minutes')


def parse_time(s):
    t = datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
    return t if t.tzinfo else t.astimezone()


def hm(minutes):
    return f'{minutes // 60}h{minutes % 60:02d}'


def log(kind, text):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(f'- {datetime.date.today().isoformat()} · {kind} · {text}\n')


def decisions(cid):
    """The ADRs taken for this card that the LOG does not cite yet: [(ADR-NNNN, title)]. A decision taken in the middle
    of /varco:go has its ADR but no LOG line, because the dev does not write the LOG: close.py adds it. An ADR belongs
    to a card when its heading says `**Card:** <id>`; the others are history and are left alone."""
    logged = read(LOG) if os.path.exists(LOG) else ''
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, 'adr', '[0-9]*.md'))):
        head = read(path).split('\n## ', 1)[0]
        title = re.search(r'^# (ADR-\d+)\s*[—–-]\s*(.+)$', head, re.M)
        card = re.search(r'\*\*Card:\*\*\s*(F\d+)\b', head)
        if title and card and card.group(1) == cid and not re.search(rf'\b{title.group(1)}\b', logged):
            out.append((title.group(1), title.group(2).strip()))
    return out


def commit(msg):
    """The process is always committed: every script that changes state ends here (and pushes, if there is a remote)."""
    git = lambda *a: subprocess.run(['git', '-C', ROOT, *a], capture_output=True, text=True)
    git('add', '-A')
    if git('diff', '--cached', '--quiet').returncode == 0:
        return
    git('commit', '-qm', f'docs: {msg}')
    if git('remote', 'get-url', 'origin').returncode == 0 and git('push', '-q', 'origin', 'HEAD:main').returncode != 0:
        print('⚠ process push failed: retry with git -C .varco push origin HEAD:main')


def config():
    """`.varco/config.yml`, two lines at most; without the file the defaults hold.
        pause_threshold: 20m   # a pause up to this is your time; a longer one is asked about at close
        watch_threshold: 5m    # an agent stretch up to this is also your time
        engine: builtin        # builtin | openspec — who plans a big card; the measure is the same with either"""
    cfg = {'pause_threshold': timing.PAUSE, 'watch_threshold': timing.WATCH, 'engine': 'builtin'}
    path = os.path.join(ROOT, 'config.yml')
    if os.path.exists(path):
        for k, val in re.findall(r'^(\w+):\s*([^#\n]*)', read(path), re.M):
            val = val.strip().strip('\'"')
            if k in ('pause_threshold', 'watch_threshold'):
                if timing.seconds(val) is None:
                    sys.exit(f'✗ .varco/config.yml: {k}: {val} is not a duration (20m, 1h, 1h30)')
                cfg[k] = timing.seconds(val)
            elif k in cfg and val:
                cfg[k] = val
    if cfg['engine'] not in ENGINES:
        sys.exit(f'✗ .varco/config.yml: engine: {cfg["engine"]} — it is one of {", ".join(ENGINES)}')
    return cfg


def open_tasks(name):
    """The unticked tasks of an archived OpenSpec change, from its tasks.md in the checkout: (found, [task lines]).
    `openspec archive --yes` archives with tasks still open, so `go ready` looks. found is False without a tasks.md."""
    files = sorted(glob.glob(os.path.join(PRODUCT, OPENSPEC, 'archive', f'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-{name}', 'tasks.md')))
    if not files:
        return False, []
    return True, [m.group(1).strip() for m in re.finditer(r'^\s*[-*] \[ \] (.*)$', read(files[-1]), re.M)]


ENGINES = ('builtin', 'openspec')
OPENSPEC = os.path.join('openspec', 'changes')


def change_state(name, branch=None):
    """Where an OpenSpec change is: 'archived' (openspec/changes/archive/YYYY-MM-DD-<name>/), 'open'
    (openspec/changes/<name>/) or None. Varco reads these two folders and nothing else of OpenSpec. The checkout is
    looked at first, then the card's branch, local and on origin: at close the product may be on another branch."""
    archived = re.compile(rf'^openspec/changes/archive/\d{{4}}-\d{{2}}-\d{{2}}-{re.escape(name)}/')
    opened = f'openspec/changes/{name}/'
    paths = [os.path.relpath(os.path.join(d, f), PRODUCT).replace(os.sep, '/') for d, _, fs in os.walk(os.path.join(PRODUCT, OPENSPEC)) for f in fs]
    for ref in [None] + ([branch, f'origin/{branch}'] if branch else []):
        if ref:
            paths = subprocess.run(['git', '-C', PRODUCT, 'ls-tree', '-r', '--name-only', ref, '--', 'openspec/changes'],
                                   capture_output=True, text=True).stdout.splitlines()
        if any(archived.match(p) for p in paths):
            return 'archived'
        if any(p.startswith(opened) for p in paths):
            return 'open'
    return None


def dur(secs):
    """A threshold as it is written in the config and on the card: 20m, 1h, 1h30."""
    m = timing.minutes(secs)
    return f'{m}m' if m < 60 else f'{m // 60}h' + (f'{m % 60:02d}' if m % 60 else '')


def span(a, b):
    """'26 Nov 18:35–19:22 (47 min)' · '26 Nov 19:34 – 27 Nov 11:31 (15h57)', in local time."""
    a, b = a.astimezone(), b.astimezone()
    secs = (b - a).total_seconds()
    took = f'{timing.minutes(secs)} min' if secs < 3600 else timing.hm(secs)
    day = lambda t: f'{t.day} {t:%b %H:%M}'
    return f'{day(a)}–{b:%H:%M} ({took})' if a.date() == b.date() else f'{day(a)} – {day(b)} ({took})'


def windows(path, s, now=None):
    """Which part of the register belongs to a card: the attribution is by time, the register carries no card.
    Agent: from `started` to `ready_at` (to now while in progress). Person: from the previous closure (writing this
    card included) to this one (to now while open); without a previous closure with a time of day (a migrated
    card has a date only), from this card's start. Returns (agent_window or None, person_window or None)."""
    get = lambda k: parse_time(field(s, k)) if 'T' in (field(s, k) or '') else None
    started, end = get('started'), get('closed_at') or now
    if not started or not end:
        return None, None
    prev = [parse_time(x) for f in cards(('done',)) if f != path and 'T' in (x := field(read(f), 'closed_at') or '')]
    prev = [t for t in prev if t <= started]
    return (started, get('ready_at') or end), (max(prev) if prev else started, end)


def measure(path, s, now=None, cfg=None):
    """The card's times from the register, under the rule in timing.py and the thresholds in force. The one
    function behind `go ready`, `close`, the board's card in flight and `measure.py`. None without a register."""
    agent, person = windows(path, s, now)
    if not os.path.exists(SESSIONS) or not person:
        return None
    cfg = cfg or config()
    return timing.measure(timing.load(SESSIONS), agent, person, cfg['pause_threshold'], cfg['watch_threshold'], cid_of(path), now)


def answer(card, kind, minutes, start=None):
    """The person's answer for one stretch, appended to the register so that it survives a new computation.
    kind: pause · agent · other. The register is only ever appended to: the last answer for a stretch wins."""
    row = {'ts': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), 'event': 'Answer',
           'card': card, 'kind': kind, 'minutes': int(minutes)}
    if start:
        row['start'] = start.astimezone(datetime.timezone.utc).isoformat()
    with open(SESSIONS, 'a', encoding='utf-8') as f:
        f.write(json.dumps(row) + '\n')


def snapshot(s, m):
    """Writes a measure on the card: the photograph, with the thresholds it was taken with beside the numbers.
    When the person corrected an agent stretch, the uncorrected figure stays in `agent_raw`."""
    rows = [('agent_measured', timing.hm(m['agent']) if m['agent'] is not None else None),
            ('agent_raw', timing.hm(m['agent_raw']) if m['agent'] is not None and m['agent'] != m['agent_raw'] else None),
            ('person_measured', timing.hm(m['person_measured'])), ('person_declared', timing.hm(m['person_declared'])),
            ('person_unassigned', timing.hm(m['person_unassigned'])),
            ('pause_threshold', dur(m['pause_threshold'])), ('watch_threshold', dur(m['watch_threshold']))]
    for k, val in rows:
        if val is not None:
            s = set_field(s, k, val)
    return s


def next_step(text):
    print(f'\n→ next: {text}')
