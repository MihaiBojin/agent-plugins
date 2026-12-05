from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
from links import add, parse  # noqa: E402
import trackers  # noqa: E402

GH = trackers.parse('gh://o/r')
GLAB = trackers.parse('glab://g/p')


class RefTest(unittest.TestCase):
    def test_ref_is_short_on_the_same_host(self):
        self.assertEqual(trackers.ref(trackers.parse('gh://me/notes'), 12, GH), 'me/notes#12')
        self.assertEqual(trackers.ref(trackers.parse('glab://g/sub/q'), 3, GLAB), 'g/sub/q#3')

    def test_ref_is_a_url_across_hosts(self):
        self.assertEqual(trackers.ref(GLAB, 3, GH), 'https://gitlab.com/g/p/-/issues/3')
        self.assertEqual(trackers.ref(GH, 4, GLAB), 'https://github.com/o/r/issues/4')

    def test_parse_ref_reads_the_three_forms(self):
        self.assertEqual(trackers.parse_ref('me/notes#12', GH), (trackers.parse('gh://me/notes'), 12))
        self.assertEqual(trackers.parse_ref('g/sub/q#3', GLAB), (trackers.parse('glab://g/sub/q'), 3))
        self.assertEqual(trackers.parse_ref('https://github.com/o/r/issues/4', GLAB), (GH, 4))
        self.assertEqual(trackers.parse_ref('https://gitlab.com/g/p/-/issues/3', GH), (GLAB, 3))
        self.assertEqual(trackers.parse_ref('glab://g/p#3', GH), (GLAB, 3))

    def test_parse_ref_rejects_other_text(self):
        for bad in ('see above', 'o/r', 'https://example.com/o/r/issues/4', '#4', 'o#4'):
            with self.assertRaises(ValueError, msg=bad):
                trackers.parse_ref(bad, GH)


class LinksTest(unittest.TestCase):
    def test_parse_reads_several_lines_of_each_kind(self):
        body = 'Mirrors: a/b#1\nMirrored-by: c/d#2\nMirrors: https://gitlab.com/g/p/-/issues/3\n\nText'
        mirrors, mirrored_by = parse(body, GH)
        self.assertEqual(mirrors, [(trackers.parse('gh://a/b'), 1), (GLAB, 3)])
        self.assertEqual(mirrored_by, [(trackers.parse('gh://c/d'), 2)])

    def test_parse_reads_crlf_and_skips_a_bad_value(self):
        self.assertEqual(parse('Mirrors: a/b#1\r\nMirrors: nothing\r\n\r\nText', GH),
                         ([(trackers.parse('gh://a/b'), 1)], []))

    def test_parse_ignores_lines_below_the_block(self):
        self.assertEqual(parse('Intro\nMirrors: a/b#1\n', GH), ([], []))
        self.assertEqual(parse('Mirrors: a/b#1\n\nMirrors: c/d#2\n', GH), ([(trackers.parse('gh://a/b'), 1)], []))

    def test_only_a_line_feed_ends_a_line(self):
        self.assertEqual(parse('Intro\x0cMirrors: a/b#1\n', GH), ([], []))
        self.assertEqual(parse('Mirrors: a/b#1\u2028Mirrors: c/d#2\n', GH), ([], []))

    def test_add_starts_a_block(self):
        self.assertEqual(add('Text\r\nmore', 'Mirrors', 'a/b#1'), 'Mirrors: a/b#1\n\nText\r\nmore')
        self.assertEqual(add('', 'Mirrors', 'a/b#1'), 'Mirrors: a/b#1\n\n')

    def test_add_extends_a_block_and_keeps_the_rest(self):
        self.assertEqual(add('Mirrors: a/b#1\r\n\r\nText\r\n', 'Mirrored-by: x'.split(':')[0], 'c/d#2'),
                         'Mirrors: a/b#1\r\nMirrored-by: c/d#2\n\r\nText\r\n')
        self.assertEqual(add('Mirrors: a/b#1', 'Mirrors', 'c/d#2'), 'Mirrors: a/b#1\nMirrors: c/d#2\n')

    def test_add_twice_changes_nothing(self):
        once = add('Text', 'Mirrors', 'a/b#1')
        self.assertEqual(add(once, 'Mirrors', 'a/b#1'), once)


if __name__ == '__main__':
    unittest.main()
