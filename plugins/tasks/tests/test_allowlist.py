import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
import allowlist  # noqa: E402
from trackers import parse  # noqa: E402


class AllowlistTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.claude = self.tmp / 'home' / '.claude' / 'tasks.toml'
        self.codex = self.tmp / 'home' / '.codex' / 'tasks.toml'
        for file in (self.claude, self.codex):
            file.parent.mkdir(parents=True)
        self.files = [self.claude, self.codex]

    def test_files_follow_home_and_codex_home(self):
        home = self.tmp / 'home'
        saved = os.environ.pop('CODEX_HOME', None)
        self.addCleanup(lambda: saved is None or os.environ.__setitem__('CODEX_HOME', saved))
        self.assertEqual(allowlist.files(home), self.files)
        os.environ['CODEX_HOME'] = str(self.tmp / 'cx')
        self.addCleanup(os.environ.pop, 'CODEX_HOME', None)
        self.assertEqual(allowlist.files(home)[1], self.tmp / 'cx' / 'tasks.toml')

    def test_no_files_and_no_entry(self):
        self.assertIsNone(allowlist.read('/repo', self.files))
        self.claude.write_text('["/other"]\ntracker = "gh://o/r"\n')
        self.assertIsNone(allowlist.read('/repo', self.files))

    def test_one_entry(self):
        self.claude.write_text('["/repo"]\ntracker = "gh://me/notes"\napproved_mirrors = ["gh://o/r"]\n')
        entry = allowlist.read('/repo', self.files)
        self.assertEqual(entry.tracker, parse('gh://me/notes'))
        self.assertEqual(entry.allowed(), [parse('gh://me/notes'), parse('gh://o/r')])

    def test_legacy_and_approved_mirrors_join_across_files(self):
        self.claude.write_text('["/repo"]\ntracker = "gh://me/notes"\nmirrors = ["gh://o/r"]\n')
        self.codex.write_text('["/repo"]\ntracker = "gh://ME/notes"\napproved_mirrors = ["glab://g/p"]\n')
        self.assertEqual(allowlist.read('/repo', self.files).mirrors, [parse('gh://o/r'), parse('glab://g/p')])

    def test_empty_approved_mirrors_overrides_legacy_key(self):
        self.claude.write_text('["/repo"]\ntracker = "gh://me/notes"\nmirrors = ["gh://o/r"]\napproved_mirrors = []\n')
        self.assertEqual(allowlist.read('/repo', self.files).allowed(), [parse('gh://me/notes')])

    def test_two_trackers_name_both_files(self):
        self.claude.write_text('["/repo"]\ntracker = "gh://me/notes"\n')
        self.codex.write_text('["/repo"]\ntracker = "gh://o/r"\n')
        with self.assertRaisesRegex(ValueError, r'\.claude.*\.codex'):
            allowlist.read('/repo', self.files)

    def test_bad_values_name_the_file(self):
        for text in ('["/repo"]\ntracker = "o/r"\n', '["/repo"]\napproved_mirrors = ["gh://o/r"]\n',
                     '["/repo"]\ntracker = "gh://o/r"\napproved_mirrors = "gh://o/r"\n',
                     '["/repo"]\ntracker = "gh://o/r"\nmirrors = "gh://o/r"\n', '"/repo" = 3\n', '= broken'):
            self.claude.write_text(text)
            with self.assertRaisesRegex(ValueError, r'\.claude', msg=text):
                allowlist.read('/repo', self.files)

    def test_key_of_a_worktree_is_the_main_checkout(self):
        main = self.tmp / 'main'
        subprocess.run(['git', 'init', '-q', str(main)], check=True)
        subprocess.run(['git', '-C', str(main), '-c', 'user.name=t', '-c', 'user.email=t@example.com',
                        '-c', 'commit.gpgsign=false', 'commit', '-q', '--allow-empty', '-m', 'x'], check=True)
        linked = self.tmp / 'linked'
        subprocess.run(['git', '-C', str(main), 'worktree', 'add', '-q', str(linked)], check=True)
        (linked / 'sub').mkdir()
        self.assertEqual(allowlist.key(main), str(main))
        self.assertEqual(allowlist.key(linked / 'sub'), str(main))

    def test_key_outside_a_repository_is_the_directory(self):
        plain = self.tmp / 'plain'
        plain.mkdir()
        self.assertEqual(allowlist.key(plain), str(plain))


if __name__ == '__main__':
    unittest.main()
