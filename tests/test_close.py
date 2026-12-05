"""close.py, board.py and measure.py on a throwaway project: a card in review with a long pause in
its register, beside a card closed with 0.8. `gh` is a stub that reports the PR as already merged."""
import datetime, json, os, re, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, '..', 'plugin', 'scripts')

OLD_CARD = """---
status: done
size: small
gate: local
estimate: 1h15
estimate_agent: 0h50
estimate_pm: 0h25
branch: flow/f01-old
started: {started}
ready_at: {ready}
agent_clock: 15h36 calendar
agent_measured: 15h36
agent_rev: 1h08
pr: 1
closed_at: {closed}
hours_pm: 0.5
pm_measured: 0h05
---
# F01 · A card closed with 0.8
"""
CARD = """---
status: review
size: small
gate: local
estimate: 0h30
estimate_agent: 0h10
estimate_pm: 0h20
branch: flow/f02-new
started: {started}
ready_at: {ready}
agent_clock: 1h30
agent_measured: 0h09
pr: 2
---
# F02 · A card with a long pause
"""


class Close(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.varco = os.path.join(self.dir, '.varco')
        os.makedirs(os.path.join(self.varco, 'cards'))
        stub = os.path.join(self.dir, 'stub'); os.makedirs(stub)
        with open(os.path.join(stub, 'gh'), 'w') as f:
            f.write('#!/bin/sh\necho \'{"state": "MERGED", "headRefName": "flow/f02-new", "headRefOid": "0"}\'\n')
        os.chmod(os.path.join(stub, 'gh'), 0o755)
        self.env = dict(os.environ, CLAUDE_PROJECT_DIR=self.dir, PATH=stub + os.pathsep + os.environ['PATH'],
                        GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')
        now = datetime.datetime.now().astimezone().replace(second=0, microsecond=0)
        self.at = lambda minutes: now - datetime.timedelta(minutes=minutes)
        iso = lambda minutes: self.at(minutes).isoformat(timespec='minutes')
        self.write('cards/F01-old.md', OLD_CARD.format(started=iso(3000), ready=iso(2900), closed=iso(2890)))
        self.write('cards/F02-new.md', CARD.format(started=iso(70), ready=iso(8)))
        self.write('STATUS.md', '# STATUS — Test\n'); self.write('LOG.md', '')
        # F02, in minutes ago: a turn of 4, a pause of 3, a turn of 5, a pause of 47, a turn of 2, a pause of 7, then
        # the turn that closes (still open: it is the one running close.py)
        rows = [(70, 'UserPromptSubmit'), (66, 'Stop'), (63, 'UserPromptSubmit'), (58, 'Stop'),
                (11, 'UserPromptSubmit'), (9, 'Stop'), (2, 'UserPromptSubmit')]
        self.write('sessions.jsonl', ''.join(json.dumps({'ts': self.at(m).astimezone(datetime.timezone.utc).isoformat(), 'event': e, 'session_id': 's'}) + '\n' for m, e in rows))
        for repo in (self.dir, self.varco):
            subprocess.run(['git', '-C', repo, 'init', '-q', '-b', 'main'], check=True)
        with open(os.path.join(self.dir, '.gitignore'), 'w') as f:
            f.write('.varco\nstub\n')

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, rel, text):
        with open(os.path.join(self.varco, rel), 'w', encoding='utf-8') as f:
            f.write(text)

    def read(self, rel):
        with open(os.path.join(self.varco, rel), encoding='utf-8') as f:
            return f.read()

    def run_script(self, script, *args):
        return subprocess.run([sys.executable, script if os.path.isabs(script) else os.path.join(SCRIPTS, script), *args],
                              env=self.env, cwd=self.dir, capture_output=True, text=True)

    def field(self, rel, k):
        m = re.search(rf'^{k}: (.+)$', self.read(rel), re.M)
        return m.group(1) if m else None

    def test_ask_shows_the_long_pause_and_changes_nothing(self):
        before = self.read('cards/F02-new.md'), self.read('sessions.jsonl')
        r = self.run_script('close.py', 'ask')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout, r'Pauses over 20m')
        self.assertRegex(r.stdout, r'  1\. .*\(47 min\)')
        self.assertIn('Other time outside the session', r.stdout)
        self.assertEqual((self.read('cards/F02-new.md'), self.read('sessions.jsonl')), before)

    def test_close_without_answers_never_blocks_and_leaves_the_pause_unassigned(self):
        r = self.run_script('close.py')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        card = 'cards/F02-new.md'
        self.assertEqual(self.field(card, 'status'), 'done')
        self.assertEqual([self.field(card, k) for k in ('agent_measured', 'person_declared', 'person_unassigned', 'pause_threshold', 'watch_threshold')],
                         ['0h11', '0h00', '0h47', '20m', '5m'])
        self.assertIn(self.field(card, 'person_measured'), ('0h23', '0h24'))   # 4+3+5+2+7, and the closing turn up to the minute of closure
        self.assertNotIn('Answer', self.read('sessions.jsonl'))

    def test_close_with_answers_keeps_them_in_the_register(self):
        r = self.run_script('close.py', '--pause', '1=15', '--other', '10')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        card = 'cards/F02-new.md'
        self.assertEqual([self.field(card, k) for k in ('person_declared', 'person_unassigned')], ['0h25', '0h00'])
        measured = self.field(card, 'person_measured')
        answers = [json.loads(l) for l in self.read('sessions.jsonl').splitlines() if '"Answer"' in l]
        self.assertEqual([(a['card'], a['kind'], a['minutes']) for a in answers], [('F02', 'pause', 15), ('F02', 'other', 10)])
        # a closed card is a photograph: a new threshold changes it only through measure.py --write
        self.write('config.yml', 'pause_threshold: 1h\nwatch_threshold: 5m\n')
        self.assertEqual(self.run_script('board.py').returncode, 0)
        self.assertEqual(self.field(card, 'person_measured'), measured)
        r = self.run_script('measure.py', 'F02', '--write')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # the 47 minutes are now measured, and the answer given for them is ignored; `other` stays
        self.assertEqual([self.field(card, k) for k in ('person_declared', 'person_unassigned', 'pause_threshold')], ['0h10', '0h00', '1h'])
        self.assertEqual(self.field(card, 'person_measured'), '1h08')   # 4+3+5+47+2+7; the closing turn never recorded its end

    def test_a_card_closed_with_08_still_opens_and_no_count_is_added_to_the_other(self):
        self.assertEqual(self.run_script('close.py').returncode, 0)
        old = self.read('cards/F01-old.md')
        r = self.run_script('board.py')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.read('cards/F01-old.md'), old)          # not touched by the board
        page = self.read('board.html')
        self.assertIn('A card closed with 0.8', page)
        self.assertIn('1h08✱', page)                                  # the 0.8 correction still wins
        self.assertNotIn('>Total<', page)
        self.assertNotIn('agent + person', page)
        self.assertNotIn('1h13', page)                                # 1h08 + 0h05: nowhere

    def adr(self, number, card, title):
        os.makedirs(os.path.join(self.varco, 'adr'), exist_ok=True)
        self.write(f'adr/{number:04d}-x.md', f'# ADR-{number:04d} — {title}\n\n**Status:** accepted · **Date:** 2026-12-04 · **Card:** {card} · note\n\n'
                                             '## Context\n\n**Card:** F02 is quoted down here, where it does not count.\n')

    def test_close_logs_the_decisions_taken_during_the_card_and_only_those(self):
        self.adr(1, 'F01', 'An old decision of another card')
        self.adr(2, 'F02', 'The ceiling stays at 1')
        self.adr(3, 'F02', 'Sources are judged where they are cited')
        self.write('adr/INDEX.md', '# ADR\n'); self.write('adr/template.md', '# ADR-NNNN — Title\n\n**Status:** proposed · **Card:** FNN\n')
        self.write('LOG.md', '- 2026-12-04 · decision · F02: sources judged where cited (ADR-0003, the person\'s decision)\n')
        r = self.run_script('close.py')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        log = self.read('LOG.md')
        self.assertRegex(log, r'(?m)^- \d{4}-\d{2}-\d{2} · decision · ADR-0002 The ceiling stays at 1 \(taken during F02\)$')
        self.assertEqual((log.count('ADR-0001'), log.count('ADR-0002'), log.count('ADR-0003')), (0, 1, 1))
        self.assertLess(log.index('ADR-0002'), log.index('· closure ·'))

    def test_the_board_reads_a_card_with_a_closure_line_under_the_criteria(self):
        card = self.read('cards/F02-new.md') + ('\n## Acceptance criteria\n\n- [ ] AC1 — Given a When b Then c `[unit]`\n'
                                                 '- [ ] AC2 — Given the rejudging When it runs Then the ceiling is back to 0 `[evidence]`\n\n'
                                                 '> Closure: AC2 changed — the ceiling stays at 1, ADR-0002\n\n## Out of scope\n\nnothing\n')
        self.write('cards/F02-new.md', card)
        r = self.run_script('board.py', '--check', 'F02')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('0 errors', r.stdout)
        self.assertEqual(self.run_script('close.py').returncode, 0)
        page = self.read('board.html')
        self.assertIn('Closure: AC2 changed — the ceiling stays at 1, ADR-0002', page)
        self.assertEqual(page.count('✓ passed'), 2)                   # the two criteria, and the closure line is not a third

    def test_the_chart_colours_each_estimate_as_its_bar_and_marks_where_the_rule_changed(self):
        self.run_script('board.py')                                    # only the 0.8 card is closed: one side
        before = self.read('board.html')
        self.assertEqual((before.count('class="est est-ag"'), before.count('class="est est-pm"')), (1, 1))
        self.assertNotIn('time rule 0.9', before)
        self.assertNotIn('class="rule"', before)
        self.assertEqual(self.run_script('close.py').returncode, 0)    # now a card closed with the rule stands beside it
        after = self.read('board.html')
        self.assertEqual((after.count('class="est est-ag"'), after.count('class="est est-pm"')), (2, 2))
        self.assertEqual((after.count('class="rule"'), after.count('>time rule 0.9<')), (1, 1))
        os.remove(os.path.join(self.varco, 'cards', 'F01-old.md'))     # every card closed with the rule: one side again
        self.run_script('board.py')
        self.assertNotIn('class="rule"', self.read('board.html'))


if __name__ == '__main__':
    unittest.main()
