from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
from userfile import confirm_public_copy, read, warnings  # noqa: E402


class UserfileTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_warns_on_issue_tracker(self):
        (self.home / '.toolfile').write_text('issue_tracker = "gh://o/r"\n')
        [warning] = warnings(read(self.home))
        self.assertIn('issue_tracker', warning)
        self.assertIn('internal_issue_tracker', warning)

    def test_quiet_without_it(self):
        self.assertEqual(warnings(read(self.home)), [])
        (self.home / '.toolfile').write_text('internal_issue_tracker = "gh://me/notes"\n')
        self.assertEqual(warnings(read(self.home)), [])

    def test_confirm_default_and_off(self):
        self.assertTrue(confirm_public_copy({}))
        self.assertFalse(confirm_public_copy({'tasks': {'confirm_public_copy': False}}))

    def test_confirm_rejects_a_string(self):
        with self.assertRaises(ValueError):
            confirm_public_copy({'tasks': {'confirm_public_copy': 'no'}})

    def test_confirm_rejects_a_tasks_value_that_is_not_a_table(self):
        with self.assertRaises(ValueError):
            confirm_public_copy({'tasks': 'x'})

    def test_bad_file_names_it(self):
        (self.home / '.toolfile').write_text('= broken')
        with self.assertRaisesRegex(ValueError, r'\.toolfile'):
            read(self.home)


if __name__ == '__main__':
    unittest.main()
