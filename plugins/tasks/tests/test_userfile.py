from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
from userfile import confirm_public_copy, read  # noqa: E402


class UserfileTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.files = [Path(tmp.name) / 'claude.toml', Path(tmp.name) / 'codex.toml']

    def test_reads_top_level_keys_and_leaves_the_checkouts(self):
        self.assertEqual(read(self.files), {})
        self.files[1].write_text('default_tracker = "gh://me/b"\nconfirm_public_copy = false\n')
        self.files[0].write_text('default_tracker = "gh://me/a"\n["/x"]\ntracker = "gh://o/r"\n')
        self.assertEqual(read(self.files), {'default_tracker': 'gh://me/a', 'confirm_public_copy': False})

    def test_confirm_default_and_off(self):
        self.assertTrue(confirm_public_copy({}))
        self.assertFalse(confirm_public_copy({'confirm_public_copy': False}))

    def test_confirm_rejects_a_string(self):
        with self.assertRaises(ValueError):
            confirm_public_copy({'confirm_public_copy': 'no'})

    def test_bad_file_names_it(self):
        self.files[0].write_text('= broken')
        with self.assertRaisesRegex(ValueError, r'claude\.toml'):
            read(self.files)


if __name__ == '__main__':
    unittest.main()
