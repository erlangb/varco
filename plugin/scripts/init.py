#!/usr/bin/env python3
"""init.py — the hands of /varco:init: adds Varco to a project. Never overwrites a file of yours.

    init.py [project folder] [--name "Project name"]     the folder defaults to the project Claude Code is in

On a git repository: creates .varco/ (the process: STATUS, LOG, DEBT, cards, ADRs — a git repository of its own,
ignored by the product) and adds what is missing: the ignore lines, AGENTS.md, CLAUDE.md, the PR template,
.claude/settings.json. A file that is already there is left as it is, and the script prints what to add by hand.
Nothing is committed in the product: you review the changes and commit them.
On an empty folder (or one that does not exist): creates the project as a git repository, with a first commit.
A folder with files but no git repository is refused: git init it yourself first.
"""
import argparse, datetime, os, shutil, subprocess, sys

TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'template')
IGNORE = ['.varco', '.plans/', '.claude/settings.local.json']
CLAUDE_LINE = ('This is a Varco project. Work goes through three commands: `/varco:card` writes a card, '
               '`/varco:go` delivers it up to an approved PR, `/varco:close` merges it and records the times.')

p = argparse.ArgumentParser()
p.add_argument('folder', nargs='?', default=os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd()); p.add_argument('--name')
a = p.parse_args()
dest = os.path.abspath(os.path.expanduser(a.folder))
git = lambda *x, cwd=dest: subprocess.run(['git', '-C', cwd, *x], capture_output=True, text=True)

EMPTY_OK = {'.claude', '.DS_Store'}
new = not os.path.isdir(dest) or git('rev-parse', '--show-toplevel').returncode != 0
if new and os.path.isdir(dest) and set(os.listdir(dest)) - EMPTY_OK:
    sys.exit(f'✗ {dest} has files but no git repository: run git init there first, then /varco:init again')
if new:
    os.makedirs(dest, exist_ok=True)
    git('init', '-q', '-b', 'main')
    shutil.copy(os.path.join(TEMPLATE, 'gitignore'), os.path.join(dest, '.gitignore'))
if not os.path.isdir(dest):
    sys.exit(f'✗ {dest} is not a folder')
if git('rev-parse', '--show-toplevel').stdout.strip() != os.path.realpath(dest):
    sys.exit(f'✗ {dest} is not the root of a git repository')
if os.path.exists(os.path.join(dest, '.varco')):
    sys.exit(f'✗ {dest} already has .varco/')
name = a.name or os.path.basename(dest)
fill = lambda s: s.replace('{{PROJECT}}', name).replace('{{DATE}}', datetime.date.today().isoformat())
done, todo = [], []

# 1. the process: .varco/, a repository of its own
varco = os.path.join(dest, '.varco')
shutil.copytree(os.path.join(TEMPLATE, '.varco'), varco)
for root, _, files in os.walk(varco):
    for f in files:
        q = os.path.join(root, f); s = open(q, encoding='utf-8').read()
        if fill(s) != s:
            open(q, 'w', encoding='utf-8').write(fill(s))
status = os.path.join(varco, 'STATUS.md'); s = open(status, encoding='utf-8').read()
if not new:
    s = s.replace('Phase 0 — created from the Varco template.', 'Varco added to a project that already exists: say here, in two lines, where the product is today.')
    s = s.replace('1. **F01 — walking skeleton**: the thinnest slice that crosses everything, with the gate proven red', '1. **F01 — …**: the next thing the product needs, small enough to close in one sitting')
open(status, 'w', encoding='utf-8').write(s)
for x in (('init', '-q', '-b', 'main'), ('add', '-A'),
          ('-c', f'user.name={os.environ.get("GIT_AUTHOR_NAME", "varco")}', '-c', f'user.email={os.environ.get("GIT_AUTHOR_EMAIL", "varco@localhost")}',
           'commit', '-qm', 'chore: add Varco to the project')):
    git(*x, cwd=varco)
ME = ('-c', f'user.name={os.environ.get("GIT_AUTHOR_NAME", "varco")}', '-c', f'user.email={os.environ.get("GIT_AUTHOR_EMAIL", "varco@localhost")}')
done.append('.varco/ created (its own git repository, first commit made)')

# 2. the ignore lines: appended, never rewritten
gi = os.path.join(dest, '.gitignore')
have = open(gi, encoding='utf-8').read().splitlines() if os.path.exists(gi) else []
miss = [l for l in IGNORE if l not in have and l.rstrip('/') not in have]
if miss:
    with open(gi, 'a', encoding='utf-8') as f:
        f.write(('' if not have or have[-1] == '' else '\n') + '# Varco: the process is a repository of its own; plans of big cards are local\n' + '\n'.join(miss) + '\n')
    done.append(f'.gitignore: added {", ".join(miss)}')

# 3. files copied only if missing
def copy_if_missing(rel, src_rel=None, note=None):
    dst = os.path.join(dest, rel)
    if os.path.exists(dst):
        todo.append(note or f'{rel} exists: left as it is')
        return
    os.makedirs(os.path.dirname(dst) or dest, exist_ok=True)
    open(dst, 'w', encoding='utf-8').write(fill(open(os.path.join(TEMPLATE, src_rel or rel), encoding='utf-8').read()))
    done.append(f'{rel} created')

copy_if_missing('AGENTS.md', note=f'AGENTS.md exists: left as it is. Add the "Delivery" section and the zones table from {os.path.join(TEMPLATE, "AGENTS.md")}')
copy_if_missing('.github/pull_request_template.md', note='.github/pull_request_template.md exists: left as it is. A Varco PR needs one checklist item per acceptance criterion and a "Deferred" section')
claude = os.path.join(dest, 'CLAUDE.md')
if not os.path.exists(claude):
    copy_if_missing('CLAUDE.md')
elif 'Varco project' not in open(claude, encoding='utf-8').read():
    todo.append(f'CLAUDE.md exists: left as it is. Add this line to it:\n      {CLAUDE_LINE}')
settings = os.path.join(dest, '.claude', 'settings.json')
if not os.path.exists(settings):
    copy_if_missing('.claude/settings.json')
    done[-1] += ' (enables the varco plugin from erlangb/varco on GitHub)'
else:
    todo.append('.claude/settings.json exists: left as it is. Add to it the varco marketplace and plugin from erlangb/varco (README, "For a team")')

# 4. what the commands assume
if not [l for l in git('remote').stdout.split() if l == 'origin']:
    todo.append('no `origin` remote: /varco:go opens a pull request with gh, so the project needs a GitHub remote named origin')
elif not git('symbolic-ref', '--short', 'refs/remotes/origin/HEAD').stdout.strip():
    todo.append('origin/HEAD is not set, so the main branch is taken to be `main`. If it is not: git remote set-head origin -a')
if shutil.which('gh') is None:
    todo.append('gh (the GitHub CLI) is not installed: /varco:go and /varco:close need it, authenticated')
if not os.path.isdir(os.path.join(dest, '.github', 'workflows')):
    todo.append('no CI workflow: cards get gate `local` (the review is the gate). With a workflow in .github/workflows they get gate `ci`')

if new:
    git('add', '-A'); git(*ME, 'commit', '-qm', 'chore: create project (Varco)')
print(f'✓ {name} created in {dest}' if new else f'✓ Varco added to {dest}')
for d in done: print(f'  + {d}')
if todo:
    print('  To do by hand:')
    for t in todo: print(f'  · {t}')
print('  First commit made.' if new else '  Nothing was committed in your repository: review with git status, then commit.')
print('  Then write the product in .varco/STATUS.md §Product, the stack and its checks in AGENTS.md, and: /varco:card')
