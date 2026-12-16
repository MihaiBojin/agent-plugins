"""Checkpoint scope is explicit; unrelated branches and worktree contents stay out of the result."""

import json
import os
import shutil
import subprocess
import sys
import unittest

from test_cli import CliCase
from test_checkpoint import CONTRACT
from test_checkpoint_pulls import github


class CheckpointScopeTest(CliCase):
    def setUp(self):
        super().setUp()
        self.git('symbolic-ref', 'HEAD', 'refs/heads/main')
        (self.repo / 'tracked.txt').write_text('original\n')
        self.git('add', 'tracked.txt')
        self.git('commit', '-qm', 'initial')
        self.initial = self.git('rev-parse', 'HEAD').strip()
        self.git('remote', 'add', 'origin', 'https://github.com/o/r.git')
        self.upstream('main')
        self.allow('gh://me/notes')
        self.reviews()

    def git(self, *args, cwd=None, input=None):
        done = subprocess.run(
            ['git', '-C', str(cwd or self.repo), '-c', 'user.name=Checkpoint Scope Test',
             '-c', 'user.email=test@example.com', '-c', 'commit.gpgsign=false',
             '-c', 'core.hooksPath=/dev/null', *args],
            input=input, capture_output=True, text=True, check=True)
        return done.stdout

    def upstream(self, branch):
        self.git('update-ref', f'refs/remotes/origin/{branch}', self.initial)
        self.git('config', f'branch.{branch}.remote', 'origin')
        self.git('config', f'branch.{branch}.merge', f'refs/heads/{branch}')

    def linked(self, branch):
        path = self.tmp / branch
        self.git('worktree', 'add', '-qb', branch, str(path), 'main')
        return path

    def reviews(self, *rows):
        replies = {'gh api repos/o/r/pulls?state=open&per_page=100': {'stdout': json.dumps(rows)}}
        replies.update({f'gh api repos/o/r/pulls/{row["number"]}': {'stdout': json.dumps(row)} for row in rows})
        self.reply(**replies)

    def checkpoint(self, *args, repo=None, **kwargs):
        return self.task('checkpoint', '--repo', str(repo or self.repo), *args, **kwargs)

    def success(self, *args, repo=None, **kwargs):
        code, out, err = self.checkpoint(*args, repo=repo, **kwargs)
        self.assertEqual(code, 0, err)
        self.assertEqual(err, '')
        self.assertEqual(out['schema_version'], 2)
        CONTRACT.validate(out)
        return out

    def assert_scope(self, out, branches, worktrees, mode='selected'):
        self.assertEqual(out['scope'], {'mode': mode, 'branches': sorted(branches),
                                        'worktrees': [str(path) for path in worktrees]})
        self.assertEqual([row['path'] for row in out['worktrees']], [str(path) for path in worktrees])

    def api_calls(self):
        return [call for call in self.hosts.calls() if call['args'][0] == 'api']

    def test_default_reports_only_the_current_branch_worktree_and_review(self):
        private = self.linked('private-project')
        (private / 'customer-secret.txt').write_text('private work')
        self.git('worktree', 'lock', str(private))
        self.git('checkout', '-qb', 'current-task')
        self.git('commit', '--allow-empty', '-qm', 'current task')
        self.upstream('current-task')
        (self.repo / 'current.txt').write_text('current work')
        self.reviews(github(1, 'current-task'), github(2, 'private-project'))

        out = self.success()

        self.assert_scope(out, ['current-task'], [self.repo])
        self.assertEqual([row['name'] for row in out['branches']], ['current-task'])
        self.assertEqual(out['dirty'], [{'path': str(self.repo), 'files': ['current.txt']}])
        self.assertEqual([row['head'] for row in out['pulls']], ['current-task'])
        self.assertNotIn('private-project', json.dumps(out))
        self.assertNotIn('customer-secret.txt', json.dumps(out))
        self.assertFalse(any(call['args'][1] == 'repos/o/r/pulls/2' for call in self.api_calls()))

    def test_fully_pushed_current_branch_is_still_named_in_scope(self):
        self.git('branch', 'unrelated-unpublished')
        out = self.success()
        self.assert_scope(out, ['main'], [self.repo])
        self.assertEqual(out['branches'], [])

    def test_repo_subdirectory_selects_its_linked_worktree_and_reuses_main_approval(self):
        linked = self.linked('current-task')
        (linked / 'sub').mkdir()
        (linked / 'sub' / 'current.txt').write_text('current work')
        (self.repo / 'main-private.txt').write_text('main work')

        out = self.success(repo=linked / 'sub')

        self.assert_scope(out, ['current-task'], [linked])
        self.assertFalse(out['worktrees'][0]['main'])
        self.assertEqual(out['tracker'], 'gh://me/notes')
        self.assertEqual(out['dirty'], [{'path': str(linked), 'files': ['sub/current.txt']}])
        self.assertNotIn('main-private.txt', json.dumps(out))

    def test_detached_default_has_no_branch_or_review_discovery(self):
        detached = self.tmp / 'detached'
        self.git('worktree', 'add', '-q', '--detach', str(detached), 'main')
        self.git('branch', 'private-project')
        (detached / 'current.txt').write_text('current work')
        self.reviews(github(2, 'private-project'))

        out = self.success(repo=detached)

        self.assert_scope(out, [], [detached])
        self.assertEqual((out['branches'], out['pulls']), ([], []))
        self.assertEqual(out['worktrees'][0]['flags'], ['detached'])
        self.assertEqual(out['dirty'], [{'path': str(detached), 'files': ['current.txt']}])
        self.assertEqual(self.api_calls(), [])

    def test_unborn_current_branch_does_not_include_other_existing_branch_tips(self):
        self.git('checkout', '--orphan', 'new-task')
        out = self.success()
        self.assert_scope(out, ['new-task'], [self.repo])
        self.assertEqual(out['branches'], [])
        self.assertEqual(out['worktrees'][0]['branch'], 'new-task')
        self.assertIsNone(out['worktrees'][0]['head_sha'])

    def test_unselected_missing_worktree_does_not_block_or_disclose_its_registration(self):
        private = self.linked('private-project')
        shutil.rmtree(private)
        out = self.success()
        self.assert_scope(out, ['main'], [self.repo])
        self.assertNotIn('private-project', json.dumps(out))
        self.assertTrue((self.repo / '.git' / 'worktrees' / 'private-project').is_dir())

    def test_default_never_runs_status_in_an_unselected_worktree(self):
        private = self.linked('private-project')
        (private / 'customer-secret.txt').write_text('private work')
        wrapper = self.tmp / 'git-wrapper'
        wrapper.mkdir()
        executable = wrapper / 'git'
        log = self.tmp / 'git-calls.jsonl'
        real_git = shutil.which('git')
        executable.write_text(
            f'#!{sys.executable}\nimport json, os, sys\n'
            f'with open({str(log)!r}, "a") as log:\n    log.write(json.dumps(sys.argv[1:]) + "\\n")\n'
            f'os.execv({real_git!r}, [{real_git!r}, *sys.argv[1:]])\n')
        executable.chmod(0o755)

        self.success(path=f'{wrapper}{os.pathsep}{self.hosts.bin}{os.pathsep}{os.environ["PATH"]}')

        calls = [json.loads(line) for line in log.read_text().splitlines()]
        statuses = [args for args in calls if 'status' in args]
        self.assertTrue(statuses)
        self.assertEqual({args[args.index('-C') + 1] for args in statuses}, {str(self.repo)})

    def test_unselected_incomplete_branch_history_is_not_counted(self):
        tree = self.git('rev-parse', 'HEAD^{tree}').strip()
        commit = (f'tree {tree}\nparent {"1" * 40}\nauthor Test <test@example.com> 1 +0000\n'
                  'committer Test <test@example.com> 1 +0000\n\nprivate incomplete history\n')
        sha = self.git('hash-object', '-t', 'commit', '-w', '--stdin', input=commit).strip()
        self.git('update-ref', 'refs/heads/private-incomplete', sha)

        out = self.success()

        self.assert_scope(out, ['main'], [self.repo])
        self.assertEqual(out['branches'], [])
        self.assertNotIn('private-incomplete', json.dumps(out))

    def test_explicit_branches_are_deduplicated_and_do_not_select_their_worktrees(self):
        linked = self.linked('zeta')
        self.git('branch', 'alpha')
        (linked / 'private.txt').write_text('other worktree')

        out = self.success('--branch', 'zeta', '--branch', 'alpha', '--branch', 'zeta', '--branch', 'main')

        self.assert_scope(out, ['alpha', 'main', 'zeta'], [self.repo])
        self.assertEqual([row['name'] for row in out['branches']], ['alpha', 'zeta'])
        self.assertEqual(out['dirty'], [])
        self.assertNotIn(str(linked), json.dumps(out))
        self.assertNotIn('private.txt', json.dumps(out))

    def test_explicit_branch_does_not_execute_or_inspect_filters_in_its_other_worktree(self):
        linked = self.linked('related-branch')
        marker, program = self.tmp / 'filter-ran', self.tmp / 'filter'
        program.write_text(f'#!{sys.executable}\nimport sys\nfrom pathlib import Path\n'
                           f'Path({str(marker)!r}).touch()\nsys.stdout.buffer.write(sys.stdin.buffer.read())\n')
        program.chmod(0o755)
        (linked / '.gitattributes').write_text('tracked.txt filter=private\n')
        (linked / 'tracked.txt').write_text('private changes\n')
        self.git('config', 'filter.private.clean', str(program))

        out = self.success('--branch', 'related-branch')

        self.assert_scope(out, ['main', 'related-branch'], [self.repo])
        self.assertEqual(out['dirty'], [])
        self.assertFalse(marker.exists())

    def test_branch_stack_members_require_explicit_selection(self):
        self.git('branch', 'bottom')
        self.upstream('bottom')
        self.git('checkout', '-qb', 'top')
        self.git('commit', '--allow-empty', '-qm', 'top')
        self.upstream('top')
        self.git('branch', 'unrelated')
        self.reviews(github(9, 'bottom'), github(2, 'top', 'bottom'), github(1, 'unrelated'))

        out = self.success()

        self.assert_scope(out, ['top'], [self.repo])
        self.assertEqual([row['head'] for row in out['pulls']], ['top'])
        self.assertEqual([row['stack_order'] for row in out['pulls']], [0])

        selected = self.success('--branch', 'bottom')

        self.assert_scope(selected, ['bottom', 'top'], [self.repo])
        self.assertEqual([row['name'] for row in selected['branches']], ['top'])
        self.assertEqual([row['head'] for row in selected['pulls']], ['bottom', 'top'])
        self.assertEqual([row['stack_order'] for row in selected['pulls']], [0, 1])

    def test_native_stack_metadata_never_expands_the_selected_branches(self):
        self.git('branch', 'bottom')
        self.git('branch', 'middle-private')
        self.git('checkout', '-qb', 'top')
        rows = [github(number, branch, stack={'id': 800, 'number': 4, 'position': position, 'size': 3})
                for position, (number, branch) in enumerate(((9, 'bottom'), (1, 'middle-private'), (2, 'top')), 1)]
        self.reviews(*rows)
        self.reply(**{'gh api repos/o/r/stacks/4': {'stdout': json.dumps({
            'id': 800, 'number': 4, 'base': {'ref': 'main'}, 'pull_requests': rows})}})

        out = self.success()

        self.assert_scope(out, ['top'], [self.repo])
        self.assertEqual([row['head'] for row in out['pulls']], ['top'])
        self.assertEqual(out['pulls'][0]['stack'], {'id': 800, 'number': 4, 'position': 3, 'size': 3})
        self.assertNotIn('middle-private', json.dumps(out))

        selected = self.success('--branch', 'bottom')

        self.assert_scope(selected, ['bottom', 'top'], [self.repo])
        self.assertEqual([row['head'] for row in selected['pulls']], ['bottom', 'top'])
        self.assertNotIn('middle-private', json.dumps(selected))

    def test_all_explicitly_includes_other_branches_dirty_worktrees_and_reviews(self):
        linked = self.linked('private-project')
        self.git('worktree', 'lock', str(linked))
        detached = self.tmp / 'detached'
        self.git('worktree', 'add', '-q', '--detach', str(detached), 'main')
        (linked / 'customer-secret.txt').write_text('private work')
        (detached / 'detached-private.txt').write_text('detached work')
        self.reviews(github(2, 'private-project'))

        out = self.success('--all')

        self.assert_scope(out, ['main', 'private-project'], [self.repo, detached, linked], mode='all')
        self.assertEqual([row['name'] for row in out['branches']], ['private-project'])
        self.assertEqual(out['dirty'], [{'path': str(detached), 'files': ['detached-private.txt']},
                                        {'path': str(linked), 'files': ['customer-secret.txt']}])
        self.assertEqual([row['head'] for row in out['pulls']], ['private-project'])
        self.assertEqual(out['worktrees'][2]['flags'], ['locked'])
        self.assertTrue(all(call['args'][call['args'].index('--method') + 1] == 'GET'
                            for call in self.api_calls()))
        self.assertFalse(any(call['args'][0] == 'issue' for call in self.hosts.calls()))

    def test_all_still_rejects_an_unreadable_worktree_without_pruning_it(self):
        missing = self.linked('missing-worktree')
        shutil.rmtree(missing)
        code, out, err = self.checkpoint('--all')
        self.assertEqual((code, out), (2, None))
        self.assertIn(str(missing), err)
        self.assertTrue((self.repo / '.git' / 'worktrees' / 'missing-worktree').is_dir())
        self.assertEqual(self.api_calls(), [])

    def test_invalid_explicit_branches_fail_without_listing_private_branches_or_reading_reviews(self):
        self.git('branch', 'private-project')
        for branch in ('does-not-exist', 'refs/heads/main', 'HEAD', 'main~1', 'origin/main'):
            with self.subTest(branch=branch):
                code, out, err = self.checkpoint('--branch', branch)
                self.assertEqual((code, out), (2, None))
                self.assertIn(branch, err)
                self.assertNotIn('private-project', err)
                self.assertEqual(self.api_calls(), [])

    def test_all_and_explicit_branch_are_mutually_exclusive(self):
        code, out, err = self.checkpoint('--all', '--branch', 'main')
        self.assertEqual((code, out), (2, None))
        self.assertIn('--all', err)
        self.assertIn('--branch', err)
        self.assertEqual(self.hosts.calls(), [])


if __name__ == '__main__':
    unittest.main()
