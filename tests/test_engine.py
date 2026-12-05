"""The engine: with `engine: openspec` a big card is planned by an OpenSpec change that Varco only names and looks
for in two folders. A throwaway project; `gh` is a stub that reports the PR as already merged."""
import os, re, shutil, subprocess, sys, tempfile, unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'plugin', 'scripts')
CARD = """---
status: ready
size: {size}
gate: local
estimate: 1h00
branch: flow/f01-age-filter
---
# F01 · Age filter

## Acceptance criteria

- [ ] AC1 — Given a child over two When asked Then it abstains `[unit]`
"""


class Engine(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.varco = os.path.join(self.dir, '.varco')
        os.makedirs(os.path.join(self.varco, 'cards'))
        stub = os.path.join(self.dir, 'stub'); os.makedirs(stub)
        with open(os.path.join(stub, 'gh'), 'w') as f:
            f.write('#!/bin/sh\necho \'{"state": "MERGED", "headRefName": "flow/f01-age-filter", "headRefOid": "0"}\'\n')
        os.chmod(os.path.join(stub, 'gh'), 0o755)
        self.env = dict(os.environ, CLAUDE_PROJECT_DIR=self.dir, PATH=stub + os.pathsep + os.environ['PATH'],
                        GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')
        self.write('.varco/STATUS.md', '# STATUS — Test\n'); self.write('.varco/LOG.md', '')
        self.write('.gitignore', '.varco\nstub\n')
        for repo in (self.dir, self.varco):
            subprocess.run(['git', '-C', repo, 'init', '-q', '-b', 'main'], check=True)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, rel, text):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

    def card(self, size='big', engine='openspec'):
        self.write('.varco/cards/F01-age-filter.md', CARD.format(size=size))
        if engine:
            self.write('.varco/config.yml', f'engine: {engine}\n')

    def field(self, k):
        with open(os.path.join(self.varco, 'cards', 'F01-age-filter.md'), encoding='utf-8') as f:
            m = re.search(rf'^{k}: (.+)$', f.read(), re.M)
        return m.group(1) if m else None

    def run_script(self, script, *args):
        return subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args], env=self.env, cwd=self.dir, capture_output=True, text=True)

    def test_builtin_is_what_it_was(self):
        for engine in (None, 'builtin'):
            self.card(engine=engine)
            r = self.run_script('go.py')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('.plans/f01.md', r.stdout)
            self.assertNotIn('OpenSpec', r.stdout)
            self.assertIsNone(self.field('change'))

    def test_openspec_names_the_change_after_the_card(self):
        self.card(); self.write('openspec/config.yaml', '')
        r = self.run_script('go.py')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.field('change'), self.field('status')), ('f01-age-filter', 'in_progress'))
        steps = ['`openspec-propose` skill', 'do not ask the person for it again', '`reviewer` agent reviews openspec/changes/f01-age-filter/',
                 '`openspec-apply-change` skill', 'gh pr create', '`reviewer` agent reviews the branch',
                 'openspec archive f01-age-filter --yes', 'ready --pr N']
        at = [r.stdout.find(text) for text in steps]
        self.assertNotIn(-1, at, [t for t, i in zip(steps, at) if i < 0])
        self.assertEqual(at, sorted(at), 'the change is reviewed before the apply, and archived after the review of the PR')
        self.assertNotIn('.plans/f01.md', r.stdout)

    def test_the_reviewer_knows_how_to_review_an_openspec_change(self):
        with open(os.path.join(SCRIPTS, '..', 'agents', 'reviewer.md'), encoding='utf-8') as f:
            text = ' '.join(f.read().split())
        for check in ('openspec/changes/<name>/', 'every AC of the card has its scenario', 'no scenario more',
                      'different value, threshold or condition', 'the question for the person, never an approval',
                      'out of scope', '`backend` or `frontend`', '`openspec validate <name>` passes'):
            self.assertIn(check, text)

    def test_openspec_leaves_a_small_card_alone(self):
        self.card(size='small'); self.write('openspec/config.yaml', '')
        r = self.run_script('go.py')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('Small card', r.stdout)
        self.assertIsNone(self.field('change'))

    def test_openspec_needs_the_project_initialised(self):
        self.card()
        r = self.run_script('go.py')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('openspec init', r.stderr)
        self.assertEqual(self.field('status'), 'ready')           # nothing started

    def test_an_unknown_engine_is_refused(self):
        self.card(engine='superpowers')
        r = self.run_script('go.py')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('builtin, openspec', r.stderr)

    def test_ready_and_close_wait_for_the_archive(self):
        self.card(); self.write('openspec/config.yaml', '')
        self.assertEqual(self.run_script('go.py').returncode, 0)
        self.write('openspec/changes/f01-age-filter/proposal.md', 'why')
        r = self.run_script('go.py', 'ready', '--pr', '1')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('is not archived yet', r.stderr)
        self.assertEqual(self.field('status'), 'in_progress')
        # archived the way OpenSpec does it: the folder moves under archive/, the date in front
        os.makedirs(os.path.join(self.dir, 'openspec', 'changes', 'archive'))
        os.rename(os.path.join(self.dir, 'openspec', 'changes', 'f01-age-filter'), os.path.join(self.dir, 'openspec', 'changes', 'archive', '2026-12-04-f01-age-filter'))
        r = self.run_script('go.py', 'ready', '--pr', '1')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.field('status'), 'review')
        r = self.run_script('close.py')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.field('status'), 'done')

    def archive(self, tasks):
        """Starts the card and leaves its change archived, with this tasks.md (None: no file)."""
        self.card(); self.write('openspec/config.yaml', '')
        self.assertEqual(self.run_script('go.py').returncode, 0)
        self.write('openspec/changes/archive/2026-12-04-f01-age-filter/proposal.md', 'why')
        if tasks is not None:
            self.write('openspec/changes/archive/2026-12-04-f01-age-filter/tasks.md', tasks)
        return self.run_script('go.py', 'ready', '--pr', '1')

    def test_ready_refuses_an_archive_with_a_task_not_ticked(self):
        r = self.archive('## 1. Filter\n- [x] 1.1 Add the check (backend)\n- [ ] 1.2 Log the abstention (backend)\n  - [ ] 1.3 Document it\n')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('2 task(s) not ticked', r.stderr)
        self.assertIn('- [ ] 1.2 Log the abstention (backend)', r.stderr)
        self.assertIn('- [ ] 1.3 Document it', r.stderr)
        self.assertNotIn('1.1', r.stderr)
        self.assertEqual(self.field('status'), 'in_progress')

    def test_ready_passes_when_every_task_is_ticked(self):
        r = self.archive('## 1. Filter\n- [x] 1.1 Add the check (backend)\n- [X] 1.2 Log the abstention (backend)\n')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.field('status'), 'review')

    def test_ready_does_not_refuse_without_a_tasks_file_and_says_so(self):
        r = self.archive(None)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('no tasks.md in its archive', r.stdout)
        self.assertEqual(self.field('status'), 'review')

    def new_card(self, size, engine):
        if engine:
            self.write('.varco/config.yml', f'engine: {engine}\n')
        r = self.run_script('card.py', 'new', 'Age filter', '--size', size, '--agent', '10m', '--person', '20m')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.varco, 'cards', 'F01-age-filter.md'), encoding='utf-8') as f:
            return f.read()

    def test_the_short_template_is_for_a_big_card_with_openspec_only(self):
        short = self.new_card('big', 'openspec')
        self.assertEqual(re.findall(r'^(#+ .+|\*\*\w+:\*\*)', short, re.M), ['# F01 · Age filter', '**Origin:**', '## Acceptance criteria', '## Out of scope'])
        for size, engine in (('small', 'openspec'), ('big', 'builtin'), ('big', None)):
            os.remove(os.path.join(self.varco, 'cards', 'F01-age-filter.md'))
            full = self.new_card(size, engine)
            self.assertIn('## What changes', full, (size, engine))
            self.assertIn('## Read first', full, (size, engine))

    def check(self, acs, engine='openspec', extra=''):
        body = ''.join(f'- [ ] AC{i} — Given a When b Then c `[unit]`\n' for i in range(1, acs + 1))
        self.write('.varco/cards/F01-age-filter.md', '---\nstatus: ready\nsize: big\ngate: local\nestimate: 1h00\nbranch: flow/f01-age-filter\n---\n'
                   f'# F01 · Age filter\n\n**Origin:** feedback\n{extra}\n## Acceptance criteria\n\n{body}\n## Out of scope\n\nnothing\n')
        self.write('.varco/config.yml', f'engine: {engine}\n')
        return self.run_script('board.py', '--check', 'F01')

    def test_check_five_criteria_at_most_on_a_short_card(self):
        self.assertEqual(self.check(5).returncode, 0)
        r = self.check(6)
        self.assertEqual(r.returncode, 1)
        self.assertIn('6 ACs on a big card planned with OpenSpec', r.stdout)

    def test_check_the_line_limit_of_a_short_card_is_the_small_cards(self):
        r = self.check(3, extra='\n' + 'a line of story\n' * 16)      # 23 lines: fine for a big card, too many for a short one
        self.assertEqual(r.returncode, 0)
        self.assertIn('lines on a big card planned with OpenSpec', r.stdout)
        self.assertNotIn('lines on a', self.check(3).stdout)

    def test_check_leaves_the_cards_already_written_and_the_builtin_engine_alone(self):
        full = '\n## What changes\n\n1. it abstains\n' + 'a line of story\n' * 16
        r = self.check(6, extra=full)                                    # written with the full template
        self.assertEqual((r.returncode, 'lines on a' in r.stdout), (0, False), r.stdout)
        r = self.check(6, engine='builtin', extra='\n' + 'a line of story\n' * 16)
        self.assertEqual((r.returncode, 'lines on a' in r.stdout), (0, False), r.stdout)

    def test_close_refuses_a_change_that_is_not_archived_and_finds_one_on_the_cards_branch(self):
        self.card(); self.write('openspec/config.yaml', '')
        self.assertEqual(self.run_script('go.py').returncode, 0)
        with open(os.path.join(self.varco, 'cards', 'F01-age-filter.md'), encoding='utf-8') as f:
            card = f.read()
        self.write('.varco/cards/F01-age-filter.md', card.replace('status: in_progress', 'status: review\npr: 1'))
        r = self.run_script('close.py', 'ask')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('is not archived', r.stderr)
        # the archive is committed on the card's branch, and the checkout is back on main without it
        git = lambda *a: subprocess.run(['git', '-C', self.dir, *a], env=self.env, check=True, capture_output=True)
        git('add', '-A'); git('commit', '-qm', 'init'); git('checkout', '-qb', 'flow/f01-age-filter')
        self.write('openspec/changes/archive/2026-12-04-f01-age-filter/proposal.md', 'why')
        git('add', '-A'); git('commit', '-qm', 'archive'); git('checkout', '-q', 'main')
        r = self.run_script('close.py', 'ask')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
