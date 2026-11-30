import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
from fakes import Hosts, created  # noqa: E402
from hosts import HostError, create, title, visibility  # noqa: E402
from trackers import parse  # noqa: E402


class HostsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.hosts = Hosts(tmp.name, {})
        path = os.environ['PATH']
        os.environ['PATH'] = str(self.hosts.bin)
        self.addCleanup(os.environ.__setitem__, 'PATH', path)

    def test_create_passes_body_verbatim(self):
        self.hosts.set({'gh issue create o/r': created('https://github.com/o/r/issues/7')})
        body = 'a "b" `c` $(d)\nline2'
        self.assertEqual(create(parse('gh://o/r'), 'T', body), ('gh://o/r#7', 'https://github.com/o/r/issues/7'))
        [call] = self.hosts.calls()
        self.assertEqual(call['body'], body)
        self.assertIn('T', call['args'])

    def test_glab_create(self):
        self.hosts.set({'glab issue create g/sub/p': created('https://gitlab.com/g/sub/p/-/issues/3')})
        self.assertEqual(create(parse('glab://g/sub/p'), 'T', 'B')[0], 'glab://g/sub/p#3')
        self.assertIn('--yes', self.hosts.calls()[0]['args'])

    def test_visibility_lowercases(self):
        self.hosts.set({'gh repo view o/r': {'stdout': 'PRIVATE\n'}})
        self.assertEqual(visibility(parse('gh://o/r')), 'private')

    def test_glab_visibility(self):
        self.hosts.set({'glab api projects/g%2Fsub%2Fp': {'stdout': '{"visibility": "internal"}'}})
        self.assertEqual(visibility(parse('glab://g/sub/p')), 'internal')

    def test_title(self):
        self.hosts.set({'gh issue view o/r': {'stdout': 'Fix it\n'},
                        'glab issue view g/p': {'stdout': '{"title": "Fix that"}'}})
        self.assertEqual(title(parse('gh://o/r'), 5), 'Fix it')
        self.assertEqual(title(parse('glab://g/p'), 5), 'Fix that')

    def test_hosts_are_pinned(self):
        self.hosts.set({'gh repo view o/r': {'stdout': 'PRIVATE\n'},
                        'gh issue create o/r': created('https://github.com/o/r/issues/7'),
                        'glab api projects/g%2Fp': {'stdout': '{"visibility": "private"}'},
                        'glab issue create g/p': created('https://gitlab.com/g/p/-/issues/3')})
        visibility(parse('gh://o/r'))
        create(parse('gh://o/r'), 'T', 'B')
        visibility(parse('glab://g/p'))
        create(parse('glab://g/p'), 'T', 'B')
        gh_view, gh_create, glab_api, glab_create = [call['args'] for call in self.hosts.calls()]
        self.assertIn('github.com/o/r', gh_view)
        self.assertEqual(gh_create[gh_create.index('-R') + 1], 'github.com/o/r')
        self.assertEqual(glab_api[glab_api.index('--hostname') + 1], 'gitlab.com')
        self.assertEqual(glab_create[glab_create.index('-R') + 1], 'https://gitlab.com/g/p')

    def test_glab_visibility_without_the_field_is_a_host_error(self):
        for reply in ('{"message": "403"}', '[]', 'not json'):
            self.hosts.set({'glab api projects/g%2Fp': {'stdout': reply}})
            with self.assertRaises(HostError):
                visibility(parse('glab://g/p'))

    def test_failure_raises_host_error(self):
        self.hosts.set({'gh repo view o/r': {'code': 1, 'stderr': 'not logged in'}})
        with self.assertRaisesRegex(HostError, 'not logged in'):
            visibility(parse('gh://o/r'))

    def test_missing_executable(self):
        os.environ['PATH'] = ''
        with self.assertRaisesRegex(HostError, 'gh'):
            visibility(parse('gh://o/r'))


if __name__ == '__main__':
    unittest.main()
