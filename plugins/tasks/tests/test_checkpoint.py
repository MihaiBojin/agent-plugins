"""Checkpoint regressions use real Git repositories and the existing fake forges."""

import errno
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

from test_cli import CliCase
from test_checkpoint_pulls import github

PLUGIN = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((PLUGIN / 'checkpoint.schema.json').read_text(encoding='utf-8'))
CONTRACT = Draft202012Validator(SCHEMA)


class CheckpointTest(CliCase):
    def setUp(self):
        super().setUp()
        self.git('symbolic-ref', 'HEAD', 'refs/heads/main')
        (self.repo / 'tracked.txt').write_text('original\n')
        self.git('add', 'tracked.txt')
        self.git('commit', '-qm', 'initial')
        self.initial = self.git('rev-parse', 'HEAD').strip()
        self.git('remote', 'add', 'origin', 'https://github.com/o/r.git')
        self.upstream('main', self.initial)
        self.allow('gh://me/notes')
        self.reply(**{'gh api repos/o/r/pulls?state=open&per_page=100': {'stdout': '[]'}})

    def git(self, *args, cwd=None, check=True):
        done = subprocess.run(
            ['git', '-C', str(cwd or self.repo), '-c', 'user.name=Checkpoint Test',
             '-c', 'user.email=test@example.com', '-c', 'commit.gpgsign=false', '-c', 'tag.gpgsign=false',
             '-c', 'core.hooksPath=/dev/null', *args],
            capture_output=True, text=True, check=check)
        return done.stdout

    def upstream(self, name, sha=None):
        if sha:
            self.git('update-ref', f'refs/remotes/origin/{name}', sha)
        self.git('config', f'branch.{name}.remote', 'origin')
        self.git('config', f'branch.{name}.merge', f'refs/heads/{name}')

    def commit(self, message):
        self.git('commit', '--allow-empty', '-qm', message)
        return self.git('rev-parse', 'HEAD').strip()

    def checkpoint(self, repo=None, *flags, **kwargs):
        return self.task('checkpoint', '--repo', str(repo or self.repo), *flags, **kwargs)

    def success(self, repo=None, *flags, **kwargs):
        code, out, err = self.checkpoint(repo, *flags, **kwargs)
        self.assertEqual(code, 0, err)
        self.assertEqual(err, '')
        CONTRACT.validate(out)
        return out

    def snapshot(self):
        """Contents and mtimes, including Git indexes, refs, logs and worktree admin files."""
        return {str(path.relative_to(self.tmp)): (path.stat().st_mtime_ns,
                hashlib.sha256(path.read_bytes()).hexdigest())
                for root in (self.repo, self.home, self.tmp / 'linked') if root.exists()
                for path in root.rglob('*') if path.is_file()}

    def test_checkpoint_reuses_the_approved_tracker_and_returns_a_versioned_contract(self):
        self.config = {'issue_tracker': 'gh://o/site'}
        out = self.success()
        self.assertEqual(set(out), {'schema_version', 'scope', 'branches', 'dirty', 'pulls', 'worktrees',
                                    'tracker', 'visibility', 'warnings'})
        self.assertEqual(out['schema_version'], 1)
        self.assertEqual(out['scope'], {'mode': 'selected', 'branches': ['main'], 'worktrees': [str(self.repo)]})
        self.assertEqual((out['tracker'], out['visibility']), ('gh://me/notes', 'private'))
        self.assertEqual((out['branches'], out['dirty'], out['pulls'], out['warnings']), ([], [], [], []))
        self.assertEqual(out['worktrees'], [{'path': str(self.repo), 'branch': 'main',
                                            'head_sha': self.initial, 'main': True, 'flags': []}])
        self.assertTrue(all(call['stdin_null'] for call in self.hosts.calls()))
        self.assertFalse(any(call['args'][0] == 'issue' for call in self.hosts.calls()))

    def test_documented_json_example_matches_the_contract(self):
        Draft202012Validator.check_schema(SCHEMA)
        document = (PLUGIN / 'checkpoint.md').read_text(encoding='utf-8')
        example = re.search(r'```json\n(.*?)\n```', document, re.DOTALL)
        self.assertIsNotNone(example)
        CONTRACT.validate(json.loads(example[1]))

    def test_pushed_stack_base_and_unpushed_top_are_both_in_the_checkpoint(self):
        self.git('branch', 'bottom')
        self.upstream('bottom', self.initial)
        self.git('checkout', '-qb', 'top', 'bottom')
        local = self.commit('top is ahead of its review')
        self.upstream('top', self.initial)
        bottom, top = github(19, 'bottom', sha=self.initial), github(2, 'top', 'bottom', sha=self.initial)
        foreign = github(1, 'bottom', source='unrelated/fork')
        self.reply(**{
            'gh api repos/o/r/pulls?state=open&per_page=100': {'stdout': json.dumps([top, foreign, bottom])},
            'gh api repos/o/r/pulls/19': {'stdout': json.dumps(bottom)},
            'gh api repos/o/r/pulls/2': {'stdout': json.dumps(top)},
        })
        out = self.success(None, '--branch', 'bottom')
        self.assertEqual([row['name'] for row in out['branches']], ['top'])
        self.assertEqual(out['branches'][0]['head_sha'], local)
        self.assertEqual([row['number'] for row in out['pulls']], [19, 2])
        self.assertEqual(out['pulls'][1]['head_sha'], self.initial)
        self.assertEqual([row['stack_order'] for row in out['pulls']], [0, 1])

    def test_missing_approval_uses_the_create_proposal_before_pr_discovery(self):
        (self.home / '.claude' / 'tasks.toml').unlink()
        before = self.snapshot()
        code, out, err = self.checkpoint()
        self.assertEqual(code, 3, err)
        self.assertEqual(out, {'allow': {'path': str(self.repo), 'tracker': 'gh://o/r', 'visibility': 'public'}})
        self.assertEqual(self.snapshot(), before)
        self.assertTrue(all(call['args'][:2] == ['repo', 'view'] for call in self.hosts.calls()))

    def test_conflicting_approvals_fail_without_pr_discovery(self):
        self.allow('gh://o/r', file='.codex')
        code, out, err = self.checkpoint()
        self.assertEqual((code, out), (2, None))
        self.assertIn('different trackers', err)
        self.assertEqual(self.hosts.calls(), [])

    def test_public_tracker_is_readable_without_public_copy_approval(self):
        self.allow('gh://o/r')
        self.assertEqual(self.success()['visibility'], 'public')

    def test_unknown_visibility_is_null_and_never_assumed_private(self):
        self.reply(**{'gh repo view me/notes': {'code': 1, 'stderr': 'offline'}})
        self.assertIsNone(self.success()['visibility'])

    def test_ahead_diverged_untracked_and_missing_upstream_branches(self):
        heads = {}
        for name in ('ahead', 'diverged', 'no-upstream', 'gone', 'behind', 'equal'):
            self.git('checkout', '-qb', name, 'main')
            heads[name] = self.commit(name) if name not in ('behind', 'equal') else self.initial
            if name != 'no-upstream':
                self.upstream(name, None if name == 'gone' else self.initial)
        self.git('checkout', '-q', 'ahead')
        heads['ahead'] = self.commit('ahead twice')
        self.git('update-ref', 'refs/remotes/origin/behind', heads['ahead'])
        self.git('update-ref', 'refs/remotes/origin/diverged', heads['ahead'])
        self.git('checkout', '-q', 'main')
        out = self.success(None, '--all')
        self.assertEqual([row['name'] for row in out['branches']], ['ahead', 'diverged', 'gone', 'no-upstream'])
        for row in out['branches']:
            name = row['name']
            self.assertEqual(row['head_sha'], heads[name])
            self.assertEqual(row['commits'], {'ahead': 2, 'diverged': 1, 'gone': None, 'no-upstream': 2}[name])
            self.assertEqual(row['upstream_status'], {'gone': 'missing', 'no-upstream': 'none'}.get(name, 'present'))
            self.assertEqual(row['upstream'], None if name == 'no-upstream' else f'refs/remotes/origin/{name}')

    def test_branch_and_tag_collisions_do_not_change_counts(self):
        self.git('checkout', '-qb', 'topic')
        sha = self.commit('topic')
        self.upstream('topic', self.initial)
        self.git('tag', 'topic', self.initial)
        self.git('tag', 'origin/topic', sha)
        self.assertEqual(self.success()['branches'][0]['commits'], 1)

    def test_unicode_line_separator_in_branch_name_is_not_a_record_boundary(self):
        name = 'topic\u2028next'
        self.git('branch', name)
        self.assertEqual(self.success(None, '--branch', name)['branches'][0]['name'], name)

    def test_dirty_names_include_renames_nested_untracked_and_staged_files(self):
        (self.repo / 'old.txt').write_text('renamed\n')
        (self.repo / '.gitignore').write_text('ignored/\n')
        self.git('add', '.')
        self.commit('tracked inputs')
        self.git('mv', 'old.txt', 'new\nname.txt')
        (self.repo / 'tracked.txt').write_text('DO-NOT-PRINT-THIS-CONTENT\n')
        (self.repo / 'staged.txt').write_text('staged')
        self.git('add', 'staged.txt')
        for name in ('untracked/deep/file.txt', 'space name.txt', 'tab\tand-é.txt', '.env', 'ignored/secret'):
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('DO-NOT-PRINT-THIS-CONTENT')
        self.git('config', 'status.showUntrackedFiles', 'no')
        out = self.success()
        self.assertEqual(out['dirty'], [{'path': str(self.repo), 'files': sorted([
            '.env', 'new\nname.txt', 'old.txt', 'space name.txt', 'staged.txt', 'tab\tand-é.txt',
            'tracked.txt', 'untracked/deep/file.txt'])}])
        self.assertNotIn('DO-NOT-PRINT-THIS-CONTENT', json.dumps(out))

    @unittest.skipIf(os.name == 'nt', 'requires POSIX byte filenames')
    def test_non_utf8_filename_round_trips_in_json(self):
        raw = os.fsencode(self.repo) + b'/file-\xff'
        try:
            file = open(raw, 'wb')
        except OSError as error:
            if error.errno == errno.EILSEQ:
                self.skipTest('filesystem rejects non-UTF-8 filenames')
            raise
        with file:
            file.write(b'x')
        names = self.success()['dirty'][0]['files']
        self.assertEqual([os.fsencode(name) for name in names], [b'file-\xff'])

    def test_ignored_only_worktree_is_not_dirty(self):
        (self.repo / '.git' / 'info' / 'exclude').write_text('ignored\n')
        (self.repo / 'ignored').write_text('local-only')
        self.assertEqual(self.success()['dirty'], [])

    def test_linked_detached_and_locked_worktrees_share_approval(self):
        linked = self.tmp / 'linked'
        detached = self.tmp / 'detached\nworktree'
        self.git('worktree', 'add', '-qb', 'linked', str(linked), 'main')
        self.git('worktree', 'lock', str(linked))
        self.git('worktree', 'add', '-q', '--detach', str(detached), 'main')
        (linked / 'sub').mkdir()
        (linked / 'sub' / 'work.txt').write_text('work')
        (detached / 'loose.txt').write_text('loose')
        out = self.success(linked / 'sub', '--all')
        by_path = {row['path']: row for row in out['worktrees']}
        self.assertEqual(len(by_path), 3)
        self.assertEqual((by_path[str(linked)]['branch'], by_path[str(linked)]['flags']), ('linked', ['locked']))
        self.assertEqual((by_path[str(detached)]['branch'], by_path[str(detached)]['flags']), (None, ['detached']))
        self.assertEqual(out['worktrees'][0]['path'], str(self.repo))
        self.assertEqual(out['dirty'], [{'path': str(detached), 'files': ['loose.txt']},
                                        {'path': str(linked), 'files': ['sub/work.txt']}])

    def test_conflicted_paths_are_reported_without_reading_patch_contents(self):
        self.git('checkout', '-qb', 'other')
        (self.repo / 'tracked.txt').write_text('other\n')
        self.git('commit', '-qam', 'other')
        self.git('checkout', '-q', 'main')
        (self.repo / 'tracked.txt').write_text('main\n')
        self.git('commit', '-qam', 'main')
        self.git('merge', 'other', check=False)
        self.assertEqual(self.success()['dirty'], [{'path': str(self.repo), 'files': ['tracked.txt']}])

    def test_unborn_worktree_has_no_fake_commit_or_branch_tip(self):
        self.git('checkout', '--orphan', 'unborn')
        self.git('update-ref', '-d', 'refs/heads/main')
        self.git('update-ref', '-d', 'refs/remotes/origin/main')
        out = self.success()
        self.assertEqual(out['branches'], [])
        self.assertEqual(out['worktrees'][0]['branch'], 'unborn')
        self.assertIsNone(out['worktrees'][0]['head_sha'])
        self.assertEqual(out['dirty'][0]['files'], ['tracked.txt'])

    def test_no_supported_code_remote_reports_the_discovery_limit(self):
        self.git('remote', 'set-url', 'origin', '/srv/git/private.git')
        out = self.success()
        self.assertEqual(out['pulls'], [])
        self.assertTrue(out['warnings'])
        self.assertNotIn('/srv/git/private.git', json.dumps(out))
        self.assertTrue(all(call['args'][:2] == ['repo', 'view'] for call in self.hosts.calls()))

    def test_no_remotes_reports_the_discovery_limit(self):
        self.git('remote', 'remove', 'origin')
        out = self.success()
        self.assertEqual(out['pulls'], [])
        self.assertTrue(out['warnings'])

    def test_stale_worktree_is_flagged_prunable_without_status_or_pruning(self):
        linked = self.tmp / 'linked'
        self.git('worktree', 'add', '-qb', 'linked', str(linked), 'main')
        shutil.rmtree(linked)
        before = self.snapshot()
        out = self.success(None, '--all')
        stale = [row for row in out['worktrees'] if row['path'] == str(linked)]
        self.assertEqual(len(stale), 1)
        self.assertIn('prunable', stale[0]['flags'])
        self.assertNotIn(str(linked), [row['path'] for row in out['dirty']])
        self.assertEqual(self.snapshot(), before)

    def test_shallow_history_is_refused_without_fetching(self):
        (self.repo / '.git' / 'shallow').write_text(self.initial + '\n')
        before = self.snapshot()
        code, out, err = self.checkpoint()
        self.assertEqual((code, out), (2, None))
        self.assertIn('shallow', err)
        self.assertEqual(self.snapshot(), before)

    def test_failed_pr_discovery_does_not_claim_an_empty_success(self):
        self.reply(**{'gh api repos/o/r/pulls?state=open&per_page=100': {'code': 1, 'stderr': 'offline'}})
        code, out, err = self.checkpoint()
        self.assertEqual((code, out), (2, None))
        self.assertIn('offline', err)
        self.assertNotIn('Traceback', err)

    def test_checkpoint_writes_no_git_config_index_refs_audit_or_worktree_files(self):
        linked = self.tmp / 'linked'
        self.git('worktree', 'add', '-qb', 'linked', str(linked), 'main')
        (linked / 'untracked').write_text('x')
        # A stat-only change makes an ordinary git status refresh the index.
        path = self.repo / 'tracked.txt'
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10_000_000_000))
        before = self.snapshot()
        self.success(None, '--all')
        self.assertEqual(self.snapshot(), before)

    def test_status_does_not_run_a_configured_fsmonitor_program(self):
        marker = self.tmp / 'fsmonitor-ran'
        monitor = self.tmp / 'monitor'
        monitor.write_text(f'#!{sys.executable}\nfrom pathlib import Path\nPath({str(marker)!r}).touch()\n')
        monitor.chmod(0o755)
        self.git('config', 'core.fsmonitor', str(monitor))
        self.success()
        self.assertFalse(marker.exists())

    def filter_program(self):
        marker, program = self.tmp / 'filter-ran', self.tmp / 'filter-program'
        program.write_text(f'#!{sys.executable}\nimport sys\nfrom pathlib import Path\n'
                           f'Path({str(marker)!r}).touch()\nsys.stdout.buffer.write(sys.stdin.buffer.read())\n')
        program.chmod(0o755)
        return marker, program

    def test_external_clean_and_process_filters_are_refused_before_execution(self):
        marker, program = self.filter_program()
        (self.repo / '.gitattributes').write_text('tracked.txt filter=checkpoint-test\n')
        path = self.repo / 'tracked.txt'
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10_000_000_000))
        for kind in ('clean', 'process'):
            with self.subTest(kind=kind):
                if kind == 'process':
                    # A process filter must fail its handshake promptly if accidentally run.
                    program.write_text(f'#!{sys.executable}\nfrom pathlib import Path\n'
                                       f'Path({str(marker)!r}).touch()\n')
                self.git('config', f'filter.checkpoint-test.{kind}', str(program))
                try:
                    code, out, err = self.checkpoint()
                    self.assertEqual((code, out), (2, None))
                    self.assertIn('filter', err)
                    self.assertNotIn('Traceback', err)
                    self.assertFalse(marker.exists())
                finally:
                    self.git('config', '--unset', f'filter.checkpoint-test.{kind}')
                    marker.unlink(missing_ok=True)

    def test_unused_or_disabled_external_filters_do_not_block_checkpoint(self):
        marker, program = self.filter_program()
        self.git('config', 'filter.checkpoint-test.clean', str(program))
        self.success()
        (self.repo / '.gitattributes').write_text('tracked.txt filter=checkpoint-test\n')
        self.git('config', '--add', 'filter.checkpoint-test.clean', '')
        self.success()
        self.assertFalse(marker.exists())

    def test_git_lfs_filter_does_not_block_checkpoint(self):
        (self.repo / '.gitattributes').write_text('tracked.txt filter=lfs\n')
        self.git('config', 'filter.lfs.clean', 'cat')
        self.success()

    def test_external_filter_in_an_initialized_submodule_is_also_refused(self):
        marker, program = self.filter_program()
        source = self.tmp / 'source'
        source.mkdir()
        self.git('init', '-q', cwd=source)
        (source / 'tracked.txt').write_text('submodule\n')
        (source / '.gitattributes').write_text('tracked.txt filter=checkpoint-test\n')
        self.git('add', '.', cwd=source)
        self.git('commit', '-qm', 'submodule', cwd=source)
        self.git('-c', 'protocol.file.allow=always', 'submodule', 'add', '-q', str(source), 'module')
        self.git('commit', '-qam', 'add submodule')
        module = self.repo / 'module'
        self.git('config', 'filter.checkpoint-test.clean', str(program), cwd=module)
        path = module / 'tracked.txt'
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10_000_000_000))
        code, out, err = self.checkpoint()
        self.assertEqual((code, out), (2, None))
        self.assertIn('filter', err)
        self.assertFalse(marker.exists())

    def test_git_environment_overrides_are_refused_before_tracker_lookup(self):
        other = self.tmp / 'other'
        other.mkdir()
        self.git('init', '-q', cwd=other)
        self.git('commit', '--allow-empty', '-qm', 'other', cwd=other)
        for name, value in (('GIT_DIR', str(other / '.git')), ('GIT_INDEX_FILE', str(other / '.git' / 'index')),
                            ('GIT_COMMON_DIR', str(other / '.git')), ('GIT_SHALLOW_FILE', str(other / 'shallow'))):
            with self.subTest(name=name), patch.dict(os.environ, {name: value}):
                code, out, err = self.checkpoint()
                self.assertEqual((code, out), (2, None))
                self.assertIn(name, err)
                self.assertEqual(self.hosts.calls(), [])

    def test_partial_clone_reuses_worktrees_offline_git_version_guard(self):
        self.git('config', 'remote.origin.promisor', 'true')
        wrapper = self.tmp / 'git-version'
        wrapper.mkdir()
        executable = wrapper / 'git'
        real_git = shutil.which('git')
        for version, expected in (('2.43.0', 2), ('2.43.4', 0)):
            with self.subTest(version=version):
                executable.write_text(f'#!{sys.executable}\nimport os, sys\n'
                                      f'if "--version" in sys.argv:\n    print("git version {version}")\n'
                                      f'else:\n    os.execv({real_git!r}, [{real_git!r}, *sys.argv[1:]])\n')
                executable.chmod(0o755)
                code, out, err = self.checkpoint(path=f'{wrapper}{os.pathsep}{self.hosts.bin}'
                                                    f'{os.pathsep}{os.environ["PATH"]}')
                self.assertEqual(code, expected, err)
                if expected:
                    self.assertIsNone(out)
                    self.assertIn('partial clone', err)


if __name__ == '__main__':
    unittest.main()
