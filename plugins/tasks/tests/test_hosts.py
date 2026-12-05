import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
from fakes import Hosts, created  # noqa: E402
import hosts  # noqa: E402
from hosts import HostError, create, visibility  # noqa: E402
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

    def test_issue_reads_title_body_state_and_comments(self):
        self.hosts.set({
            'gh issue view o/r#5': {'stdout': json.dumps(
                {'title': 'Fix it', 'body': 'a\r\nb', 'state': 'OPEN',
                 'comments': [{'body': 'first', 'viewerDidAuthor': False}]})},
            'glab issue view g/p#6': {'stdout': json.dumps(
                {'title': 'Fix that', 'description': None, 'state': 'closed'})},
            'glab api projects/g%2Fp/issues/6/notes?per_page=100': {'stdout': json.dumps([{'body': 'note'}])}})
        self.assertEqual(hosts.issue(parse('gh://o/r'), 5),
                         {'title': 'Fix it', 'body': 'a\r\nb', 'state': 'open',
                          'comments': [{'body': 'first', 'mine': False}]})
        self.assertEqual(hosts.issue(parse('glab://g/p'), 6),
                         {'title': 'Fix that', 'body': '', 'state': 'closed',
                          'comments': [{'body': 'note', 'mine': True}]})
        self.assertEqual(self.hosts.calls()[-1]['args'][-2:], ['--hostname', 'gitlab.com'])

    def test_issue_with_a_bad_reply_is_a_host_error(self):
        self.hosts.set({'gh issue view o/r#5': {'stdout': '{"title": "x"}'}})
        with self.assertRaises(HostError):
            hosts.issue(parse('gh://o/r'), 5)

    def test_bodies_keep_their_line_endings(self):
        self.hosts.set({'gh issue create o/r': created('https://github.com/o/r/issues/7'), 'gh issue edit o/r#7': {},
                        'gh issue comment o/r#7': {}, 'glab issue update g/p#3': {}})
        create(parse('gh://o/r'), 'T', 'a\r\nb\n')
        hosts.edit_body(parse('gh://o/r'), 7, 'c\r\nd')
        hosts.comment(parse('gh://o/r'), 7, 'e\r\nf')
        hosts.edit_body(parse('glab://g/p'), 3, 'g\r\nh')
        self.assertEqual([call['body'] for call in self.hosts.calls()], ['a\r\nb\n', 'c\r\nd', 'e\r\nf', 'g\r\nh'])

    def test_comment_close_and_linked_name_the_host(self):
        self.hosts.set({
            'gh issue comment o/r#7': {}, 'gh issue close o/r#7': {}, 'glab issue note g/p#3': {},
            'glab issue close g/p#3': {},
            'gh issue list o/r': {'stdout': json.dumps([{'number': 1, 'body': 'Mirrors: a/b#2\n\nx'},
                                                        {'number': 2, 'body': 'plain'}, {'number': 3, 'body': None}])},
            'glab issue list g/p': {'stdout': json.dumps([{'iid': 4, 'description': 'Mirrored-by: g/q#1'}])}})
        hosts.comment(parse('gh://o/r'), 7, 'c')
        hosts.close(parse('gh://o/r'), 7)
        hosts.comment(parse('glab://g/p'), 3, 'c')
        hosts.close(parse('glab://g/p'), 3)
        self.assertEqual(hosts.linked(parse('gh://o/r')), [1])
        self.assertEqual(hosts.linked(parse('glab://g/p')), [4])
        gh_list, glab_list = [call['args'] for call in self.hosts.calls()[-2:]]
        self.assertEqual(gh_list[gh_list.index('--state') + 1], 'all')
        self.assertIn('--all', glab_list)
        for call in self.hosts.calls():
            repo = call['args'][call['args'].index('-R') + 1]
            self.assertIn(repo, ('github.com/o/r', 'https://gitlab.com/g/p'))
        self.assertEqual(self.hosts.calls()[2]['args'][-2:], ['-m', 'c'])

    def test_a_hung_call_is_a_host_error(self):
        self.hosts.set({'gh repo view o/r': {'stdout': 'PRIVATE\n', 'sleep': 2}})
        self.addCleanup(setattr, hosts, 'TIMEOUT', hosts.TIMEOUT)
        hosts.TIMEOUT = 0.5
        with self.assertRaisesRegex(HostError, 'no answer'):
            visibility(parse('gh://o/r'))

    def test_calls_get_no_stdin(self):
        self.hosts.set({'gh repo view o/r': {'stdout': 'PRIVATE\n'}})
        visibility(parse('gh://o/r'))
        self.assertTrue(self.hosts.calls()[0]['stdin_null'])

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
