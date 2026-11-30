from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
from trackers import default_tracker, from_remote, internal_tracker, parse, parse_issue, project_tracker  # noqa: E402


class TrackersTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(str(parse('gh://o/r')), 'gh://o/r')
        self.assertEqual(parse('glab://g/sub/p').path, 'g/sub/p')
        for bad in ('gh://o', 'jira://x/y', 'o/r', 'gh://o/r/x', 'gh://o//r'):
            with self.assertRaises(ValueError):
                parse(bad)

    def test_unsupported_scheme_is_named(self):
        with self.assertRaisesRegex(ValueError, 'jira'):
            parse('jira://x/y')

    def test_parse_issue(self):
        self.assertEqual(parse_issue('gh://o/r#12'), (parse('gh://o/r'), 12))
        for bad in ('gh://o/r', 'gh://o/r#', 'gh://o/r#x'):
            with self.assertRaises(ValueError):
                parse_issue(bad)

    def test_from_remote(self):
        for url in ('https://github.com/o/r.git', 'git@github.com:o/r.git', 'ssh://git@github.com/o/r',
                    'https://github.com/o/r'):
            self.assertEqual(from_remote(url), parse('gh://o/r'))
        self.assertEqual(from_remote('https://gitlab.com/g/sub/p.git'), parse('glab://g/sub/p'))
        self.assertEqual(from_remote('git@gitlab.com:g/sub/p.git'), parse('glab://g/sub/p'))
        with self.assertRaisesRegex(ValueError, 'example.com'):
            from_remote('https://example.com/o/r.git')

    def test_order(self):
        cfg = {'internal_issue_tracker': 'gh://me/notes'}
        origin = 'git@github.com:o/r.git'
        self.assertEqual(default_tracker(cfg, origin), parse('gh://me/notes'))
        self.assertEqual(project_tracker(cfg, origin), parse('gh://o/r'))
        self.assertEqual(default_tracker({'issue_tracker': 'gh://o/t', **cfg}, None), parse('gh://o/t'))
        self.assertEqual(default_tracker({}, origin), parse('gh://o/r'))
        self.assertIsNone(default_tracker({}, None))
        self.assertIsNone(project_tracker(cfg, None))
        self.assertIsNone(internal_tracker({}))
        self.assertEqual(internal_tracker(cfg), parse('gh://me/notes'))

    def test_equality_ignores_case(self):
        self.assertEqual(parse('gh://O/R'), parse('gh://o/r'))
        self.assertNotEqual(parse('gh://o/r'), parse('glab://o/r'))


if __name__ == '__main__':
    unittest.main()
