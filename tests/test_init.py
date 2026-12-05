"""init.py on throwaway folders: an existing repository, an empty folder, a folder with files and no git."""
import os, subprocess, sys, tempfile, unittest

INIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'plugin', 'scripts', 'init.py')
ENV = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')


def run(*args):
    return subprocess.run([sys.executable, INIT, *args], capture_output=True, text=True, env=ENV)


def git(d, *args):
    return subprocess.run(['git', '-C', d, *args], capture_output=True, text=True, env=ENV).stdout


class Init(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_an_existing_repository_gets_varco_and_nothing_is_overwritten_or_committed(self):
        d = os.path.join(self.tmp, 'old'); os.makedirs(d)
        git(d, 'init', '-q', '-b', 'main')
        open(os.path.join(d, 'CLAUDE.md'), 'w').write('mine\n')
        git(d, 'add', '-A'); git(d, 'commit', '-qm', 'first')
        r = run(d)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(open(os.path.join(d, 'CLAUDE.md')).read(), 'mine\n')
        self.assertTrue(os.path.isdir(os.path.join(d, '.varco', '.git')))
        self.assertIn('erlangb/varco', open(os.path.join(d, '.claude', 'settings.json')).read())
        self.assertEqual(len(git(d, 'log', '--oneline').splitlines()), 1)
        self.assertNotEqual(run(d).returncode, 0)                       # a second time: .varco/ is there

    def test_an_empty_folder_becomes_a_project_with_a_first_commit(self):
        d = os.path.join(self.tmp, 'new'); os.makedirs(os.path.join(d, '.claude'))
        r = run(d, '--name', 'Acme')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('Acme', open(os.path.join(d, 'AGENTS.md')).read())
        self.assertEqual(len(git(d, 'log', '--oneline').splitlines()), 1)
        self.assertEqual(git(d, 'status', '--porcelain'), '')

    def test_a_folder_with_files_and_no_git_is_refused(self):
        d = os.path.join(self.tmp, 'loose'); os.makedirs(d)
        open(os.path.join(d, 'main.go'), 'w').write('package main\n')
        r = run(d)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(d, '.varco')))


if __name__ == '__main__':
    unittest.main()
