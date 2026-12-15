"""Checkpoint reads the forge through real CLI processes; the stand-ins only answer HTTP reads."""

import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
from fakes import Hosts  # noqa: E402
import checkpoint_pulls  # noqa: E402
from hosts import HostError  # noqa: E402
from trackers import parse  # noqa: E402

SHA = 'a' * 40
OTHER = 'b' * 40


def github(number, head, base='main', repository='o/r', source=None, sha=SHA, **extra):
    return {'number': number, 'state': 'open', 'html_url': f'https://github.com/{repository}/pull/{number}',
            'head': {'ref': head, 'sha': sha, 'repo': {'full_name': source or repository}},
            'base': {'ref': base, 'repo': {'full_name': repository}}, 'stack': None, **extra}


def gitlab(number, head, base='main', project=10, source=10, repository='g/sub/p', **extra):
    return {'iid': number, 'state': 'opened', 'web_url': f'https://gitlab.com/{repository}/-/merge_requests/{number}',
            'source_branch': head, 'target_branch': base, 'sha': SHA,
            'source_project_id': source, 'target_project_id': project, **extra}


class CheckpointPullsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.hosts = Hosts(tmp.name, {})
        path = os.environ['PATH']
        os.environ['PATH'] = str(self.hosts.bin)
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.replies = {}

    def reply(self, command, value):
        self.replies[command] = {'stdout': json.dumps(value)}

    def gh(self, rows, repository='o/r', pages=None):
        command = f'gh api repos/{repository}/pulls?state=open&per_page=100'
        if pages is None:
            self.reply(command, rows)
        else:
            self.replies[command] = {'stdout': '\n'.join(json.dumps(page) for page in pages)}
        for row in rows:
            self.reply(f'gh api repos/{repository}/pulls/{row["number"]}', row)

    def glab(self, rows, repository='g/sub/p', project=10):
        path = repository.replace('/', '%2F')
        self.reply(f'glab api projects/{path}',
                   {'id': project, 'path_with_namespace': repository, 'web_url': f'https://gitlab.com/{repository}'})
        self.reply(f'glab api projects/{path}/merge_requests?state=opened&scope=all&per_page=100', rows)

    def collect(self, branches, repositories=('gh://o/r',)):
        self.hosts.set(self.replies)
        rows, self.warnings = checkpoint_pulls.collect([parse(repo) for repo in repositories], set(branches))
        return rows

    def assert_reads(self):
        for call in self.hosts.calls():
            args = call['args']
            self.assertEqual(args[0], 'api')
            self.assertEqual(args[args.index('--method') + 1], 'GET')
            self.assertEqual(args[args.index('--hostname') + 1],
                             'github.com' if call['prog'] == 'gh' else 'gitlab.com')
            self.assertTrue(call['stdin_null'])
            if call['prog'] == 'gh':
                self.assertIn('X-GitHub-Api-Version: 2026-03-10', args)

    def test_no_repositories_returns_no_pulls_without_a_host_call(self):
        self.assertEqual(self.collect({'main'}, ()), [])
        self.assertEqual(self.hosts.calls(), [])

    def test_no_selected_branches_does_not_query_any_forge(self):
        self.assertEqual(self.collect(set(), ('gh://o/r', 'glab://g/sub/p')), [])
        self.assertEqual(self.hosts.calls(), [])

    def test_unselected_review_payloads_are_not_validated_or_returned(self):
        self.gh([github(1, 'selected'), github(99, 'private-branch', sha=None,
                                              html_url='https://private.example/review')])
        rows = self.collect({'selected'})
        self.assertEqual([row['number'] for row in rows], [1])
        self.assertNotIn('private', json.dumps(rows))
        self.assertEqual([call['args'][1] for call in self.hosts.calls()],
                         ['repos/o/r/pulls?state=open&per_page=100', 'repos/o/r/pulls/1'])

    def test_unselected_ancestor_payload_is_not_needed_to_order_selected_reviews(self):
        self.gh([github(1, 'top', 'middle'), github(2, 'middle', 'bottom', sha=None, html_url=None),
                 github(9, 'bottom')])
        self.assertEqual([row['number'] for row in self.collect({'top', 'bottom'})], [9, 1])

    def test_unreadable_ancestor_identity_fails_without_exposing_its_review_number(self):
        ancestor = github(199, 'middle')
        ancestor['base']['ref'] = None
        self.gh([github(1, 'selected', 'middle'), ancestor])
        with self.assertRaises(HostError) as failed:
            self.collect({'selected'})
        self.assertNotIn('199', str(failed.exception))
        self.assertNotIn('middle', str(failed.exception))

    def test_ambiguous_unselected_ancestor_warns_without_disclosing_it(self):
        self.gh([github(1, 'selected', 'middle'), github(199, 'middle', 'bottom'),
                 github(2, 'bottom'), github(3, 'bottom', 'release')])
        self.assertEqual([row['number'] for row in self.collect({'selected'})], [1])
        self.assertEqual(len(self.warnings), 1)
        self.assertNotIn('199', self.warnings[0])
        self.assertNotIn('https://', self.warnings[0])

    def test_branch_stack_is_bottom_first_and_keeps_drafts_and_host_sha(self):
        self.gh([github(2, 'top', 'bottom', sha=OTHER, draft=True), github(9, 'bottom'),
                 github(1, 'not-local')])
        rows = self.collect({'top', 'bottom'})
        self.assertEqual(rows, [
            {'repository': 'gh://o/r', 'number': 9, 'url': 'https://github.com/o/r/pull/9', 'base': 'main',
             'head': 'bottom', 'head_sha': SHA, 'head_repository': 'gh://o/r', 'stack_order': 0, 'stack': None},
            {'repository': 'gh://o/r', 'number': 2, 'url': 'https://github.com/o/r/pull/2', 'base': 'bottom',
             'head': 'top', 'head_sha': OTHER, 'head_repository': 'gh://o/r', 'stack_order': 1, 'stack': None}])
        self.assert_reads()

    def test_pagination_collects_every_array_and_requests_all_pages(self):
        first, second = github(1, 'one'), github(2, 'two')
        self.gh([first, second], pages=[[first], [second], []])
        self.assertEqual([row['number'] for row in self.collect({'one', 'two'})], [1, 2])
        self.assertIn('--paginate', self.hosts.calls()[0]['args'])

    def test_forks_match_repository_and_branch_not_branch_alone(self):
        self.gh([github(1, 'feature', source='unrelated/fork'), github(2, 'feature', source='me/fork'),
                 github(3, 'feature-other')])
        self.gh([], 'me/fork')
        rows = self.collect({'feature'}, ('gh://o/r', 'gh://me/fork'))
        self.assertEqual([row['number'] for row in rows], [2])
        self.assertEqual(rows[0]['head_repository'], 'gh://me/fork')

    def test_closed_requests_are_not_reported(self):
        self.gh([github(1, 'feature', state='closed')])
        self.assertEqual(self.collect({'feature'}), [])

    def test_native_stack_metadata_orders_local_members_across_nonlocal_members(self):
        lower = github(19, 'bottom', stack={'id': 800, 'number': 4, 'position': 1, 'size': 3})
        middle = github(1, 'nonlocal', stack={'id': 800, 'number': 4, 'position': 2, 'size': 3})
        upper = github(2, 'top', stack={'id': 800, 'number': 4, 'position': 3, 'size': 3})
        listed = [copy.deepcopy(upper), copy.deepcopy(lower)]
        for row in listed:
            row.pop('stack')  # The list endpoint need not expose native metadata.
        self.gh(listed)
        self.reply('gh api repos/o/r/pulls/19', lower)
        self.reply('gh api repos/o/r/pulls/2', upper)
        rows = self.collect({'bottom', 'top'})
        self.assertEqual([row['number'] for row in rows], [19, 2])
        self.assertEqual([row['stack']['position'] for row in rows], [1, 3])
        self.assertEqual([row['stack_order'] for row in rows], [0, 1])
        self.assertFalse(any('stacks/' in call['args'][1] for call in self.hosts.calls()))
        self.assert_reads()

    def test_native_stack_membership_does_not_expand_selected_heads(self):
        lower = github(19, 'private-sibling', stack={'id': 800, 'number': 4, 'position': 1, 'size': 2})
        upper = github(2, 'selected', stack={'id': 800, 'number': 4, 'position': 2, 'size': 2})
        self.gh([upper, lower])
        rows = self.collect({'selected'})
        self.assertEqual([row['number'] for row in rows], [2])
        self.assertEqual(rows[0]['stack_order'], 0)
        self.assertEqual(rows[0]['stack'], {'id': 800, 'number': 4, 'position': 2, 'size': 2})
        self.assertNotIn('private-sibling', json.dumps(rows))
        self.assertNotIn('repos/o/r/pulls/19', [call['args'][1] for call in self.hosts.calls()])
        self.assert_reads()

    def test_branch_cycles_fail(self):
        self.gh([github(1, 'a', 'b'), github(2, 'b', 'a')])
        with self.assertRaises(HostError):
            self.collect({'a', 'b'})

    def test_ambiguous_parent_requests_warn_and_keep_every_review(self):
        self.gh([github(1, 'a'), github(2, 'a', 'release'), github(3, 'b', 'a')])
        self.assertEqual([row['number'] for row in self.collect({'a', 'b'})], [1, 2, 3])
        self.assertEqual(len(self.warnings), 1)

    def test_contradictory_native_and_branch_order_fails(self):
        lower = github(8, 'bottom', 'top', stack={'id': 800, 'number': 4, 'position': 1, 'size': 2})
        upper = github(2, 'top', stack={'id': 800, 'number': 4, 'position': 2, 'size': 2})
        self.gh([upper, lower])
        with self.assertRaises(HostError):
            self.collect({'bottom', 'top'})

    def test_cross_repository_branch_names_do_not_make_false_edges(self):
        self.gh([github(1, 'top', 'bottom'), github(7, 'bottom', source='me/fork')])
        self.gh([], 'me/fork')
        rows = self.collect({'top', 'bottom'}, ('gh://o/r', 'gh://me/fork'))
        self.assertEqual([row['number'] for row in rows], [1, 7])

    def test_stable_order_is_independent_of_host_order_and_remote_order(self):
        self.gh([github(7, 'seven'), github(2, 'two')])
        self.gh([github(1, 'other', repository='z/project')], 'z/project')
        first = self.collect({'seven', 'two', 'other'}, ('gh://z/project', 'gh://o/r'))
        self.gh([github(2, 'two'), github(7, 'seven')])
        self.assertEqual(first, self.collect({'seven', 'two', 'other'}, ('gh://o/r', 'gh://z/project')))

    def test_host_failure_and_malformed_pages_do_not_mean_no_pulls(self):
        command = 'gh api repos/o/r/pulls?state=open&per_page=100'
        for answer in ({'code': 1, 'stderr': 'not logged in'}, {'stdout': ''}, {'stdout': '{}'},
                       {'stdout': '[{}]'}, {'stdout': '[]\nnot JSON'}, {'stdout': '[[{}]]'}):
            with self.subTest(answer=answer):
                self.replies[command] = answer
                with self.assertRaises(HostError):
                    self.collect({'feature'})

    def test_missing_fields_fail(self):
        original = github(1, 'feature')
        bad = []
        row = copy.deepcopy(original)
        del row['head']['sha']
        bad.append(row)
        row = copy.deepcopy(original)
        row['number'] = True
        bad.append(row)
        row = copy.deepcopy(original)
        row['html_url'] = None
        bad.append(row)
        for row in bad:
            with self.subTest(row=row):
                self.gh([row])
                with self.assertRaises(HostError):
                    self.collect({'feature'})

    def test_duplicate_pagination_rows_fail_instead_of_hiding_inconsistent_snapshot(self):
        row = github(1, 'feature')
        self.gh([row], pages=[[row], [row]])
        with self.assertRaises(HostError):
            self.collect({'feature'})

    def test_native_stack_boolean_identity_is_malformed(self):
        self.gh([github(1, 'feature', stack={'id': True, 'number': True, 'position': 1, 'size': 1})])
        with self.assertRaises(HostError):
            self.collect({'feature'})

    def test_branch_stack_orders_through_a_nonlocal_ancestor(self):
        self.gh([github(1, 'top', 'middle'), github(2, 'middle', 'bottom'), github(9, 'bottom')])
        self.assertEqual([row['number'] for row in self.collect({'top', 'bottom'})], [9, 1])

    def test_gitlab_pagination_collects_every_array(self):
        self.glab([])
        command = 'glab api projects/g%2Fsub%2Fp/merge_requests?state=opened&scope=all&per_page=100'
        self.replies[command] = {'stdout': json.dumps([gitlab(1, 'one')]) + json.dumps([gitlab(2, 'two')])}
        self.assertEqual([row['number'] for row in self.collect({'one', 'two'}, ('glab://g/sub/p',))], [1, 2])

    def test_gitlab_nested_project_and_branch_stack(self):
        self.glab([gitlab(1, 'top', 'bottom', draft=True), gitlab(9, 'bottom')])
        rows = self.collect({'bottom', 'top'}, ('glab://g/sub/p',))
        self.assertEqual([row['number'] for row in rows], [9, 1])
        self.assertEqual(rows[0], {'repository': 'glab://g/sub/p', 'number': 9,
                                  'url': 'https://gitlab.com/g/sub/p/-/merge_requests/9', 'base': 'main',
                                  'head': 'bottom', 'head_sha': SHA, 'head_repository': 'glab://g/sub/p',
                                  'stack_order': 0, 'stack': None})
        self.assertIn('--paginate', self.hosts.calls()[-1]['args'])
        self.assert_reads()

    def test_gitlab_unselected_payload_does_not_expand_or_block_selected_reviews(self):
        self.glab([gitlab(1, 'selected'), gitlab(99, 'private-branch', sha=None,
                                               web_url='https://private.example/review')])
        rows = self.collect({'selected'}, ('glab://g/sub/p',))
        self.assertEqual([row['number'] for row in rows], [1])
        self.assertNotIn('private', json.dumps(rows))

    def test_gitlab_selected_sha_and_url_are_required(self):
        for invalid in ({'sha': None}, {'web_url': None}):
            with self.subTest(invalid=invalid):
                self.glab([gitlab(1, 'selected', **invalid)])
                with self.assertRaises(HostError):
                    self.collect({'selected'}, ('glab://g/sub/p',))

    def test_gitlab_unreadable_dependency_identity_does_not_disclose_its_number(self):
        self.glab([gitlab(1, 'selected', 'middle'), gitlab(199, 'middle', target_branch=None)])
        with self.assertRaises(HostError) as failed:
            self.collect({'selected'}, ('glab://g/sub/p',))
        self.assertNotIn('199', str(failed.exception))
        self.assertNotIn('middle', str(failed.exception))

    def test_gitlab_fork_ids_are_resolved_against_configured_projects(self):
        self.glab([gitlab(1, 'feature', source=90), gitlab(2, 'feature', source=20)])
        self.glab([], 'me/fork', 20)
        rows = self.collect({'feature'}, ('glab://g/sub/p', 'glab://me/fork'))
        self.assertEqual([row['number'] for row in rows], [2])
        self.assertEqual(rows[0]['head_repository'], 'glab://me/fork')


if __name__ == '__main__':
    unittest.main()
