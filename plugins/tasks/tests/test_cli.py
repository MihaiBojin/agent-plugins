import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fakes import Hosts, created  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'lib' / 'cli.py'
PUBLIC_URL = 'https://github.com/o/r/issues/40'
INTERNAL_URL = 'https://github.com/me/notes/issues/12'


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.home = self.tmp / 'home'
        self.home.mkdir()
        self.repo = self.tmp / 'repo'
        self.repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True)
        self.body = self.tmp / 'body.md'
        self.body.write_text('Full internal detail', encoding='utf-8')
        self.public_body = self.tmp / 'public.md'
        self.public_body.write_text('We will fix the login flow.', encoding='utf-8')
        self.hosts = Hosts(self.tmp / 'hosts', {
            'gh repo view me/notes': {'stdout': 'PRIVATE\n'},
            'gh repo view o/r': {'stdout': 'PUBLIC\n'},
            'gh issue create o/r': created(PUBLIC_URL),
            'gh issue create me/notes': created(INTERNAL_URL),
            'gh issue view o/r': {'stdout': 'Login fails\n'},
        })
        self.config = {}

    def origin(self, url='git@github.com:o/r.git'):
        subprocess.run(['git', '-C', str(self.repo), 'remote', 'add', 'origin', url], check=True)

    def user(self, text):
        (self.home / '.toolfile').write_text(text, encoding='utf-8')

    def task(self, *args, path=None):
        env = {**os.environ, 'HOME': str(self.home), 'TASK_TEST_TOOLFILE': json.dumps(self.config),
               'PYTHONPATH': str(ROOT / 'tests' / 'stub'),
               'PATH': path if path is not None else f'{self.hosts.bin}{os.pathsep}{os.environ["PATH"]}'}
        done = subprocess.run([sys.executable, '-B', str(CLI), *args], capture_output=True, text=True, env=env)
        out = json.loads(done.stdout) if done.stdout.strip() else None
        return done.returncode, out, done.stderr

    def create(self, *extra):
        return self.task('create', '--repo', str(self.repo), '--title', 'Fix login', '--body-file', str(self.body),
                         *extra)

    def public(self, *extra):
        return self.create('--internal', '--public-title', 'Login fix',
                           '--public-body-file', str(self.public_body), *extra)

    def created_in(self):
        return [call['args'][call['args'].index('-R') + 1].removeprefix('github.com/') for call in self.hosts.calls()
                if call['args'][:2] == ['issue', 'create']]

    def test_plain_uses_issue_tracker(self):
        self.config = {'issue_tracker': 'gh://o/r', 'internal_issue_tracker': 'gh://me/notes'}
        code, out, _ = self.create()
        self.assertEqual(code, 0)
        self.assertEqual(out, {'issue': 'gh://o/r#40', 'url': PUBLIC_URL})

    def test_plain_falls_back_to_internal_then_origin(self):
        self.origin()
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        self.assertEqual(self.create()[1]['issue'], 'gh://me/notes#12')
        self.config = {}
        self.assertEqual(self.create()[1]['issue'], 'gh://o/r#40')

    def test_plain_none_exits_1(self):
        code, out, err = self.create()
        self.assertEqual((code, out), (1, None))
        self.assertIn('issue_tracker', err)

    def test_internal_unset_exits_1(self):
        self.config = {'issue_tracker': 'gh://o/r'}
        code, _, err = self.create('--internal')
        self.assertEqual(code, 1)
        self.assertIn('internal_issue_tracker', err)
        self.assertEqual(self.created_in(), [])

    def test_internal_same_as_project_exits_2(self):
        self.origin('https://github.com/me/notes.git')
        self.config = {'internal_issue_tracker': 'gh://ME/notes'}
        self.assertEqual(self.create('--internal')[0], 2)
        self.assertEqual(self.created_in(), [])

    def test_internal_public_repo_exits_2(self):
        self.config = {'internal_issue_tracker': 'gh://o/r'}
        code, _, err = self.create('--internal')
        self.assertEqual(code, 2)
        self.assertIn('public', err)
        self.assertEqual(self.created_in(), [])

    def test_internal_visibility_error_exits_2(self):
        self.config = {'internal_issue_tracker': 'gh://me/other'}
        self.assertEqual(self.create('--internal')[0], 2)
        self.assertEqual(self.created_in(), [])

    def test_internal_files_internal(self):
        self.origin()
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        code, out, _ = self.create('--internal')
        self.assertEqual((code, out['issue']), (0, 'gh://me/notes#12'))

    def test_internal_with_unsupported_origin_files(self):
        self.origin('git@git.example.com:o/r.git')
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        self.assertEqual(self.create('--internal')[0], 0)

    def test_internal_refuses_the_project_repo_behind_an_ssh_port(self):
        self.origin('ssh://git@github.com:22/me/notes.git')
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        self.assertEqual(self.create('--internal')[0], 2)
        self.assertEqual(self.created_in(), [])

    def test_internal_with_unreadable_origin_exits_2(self):
        self.origin('https://github.com/me')
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        self.assertEqual(self.create('--internal')[0], 2)
        self.assertEqual(self.created_in(), [])

    def test_non_string_tracker_exits_2_without_traceback(self):
        self.config = {'internal_issue_tracker': 5}
        code, _, err = self.create('--internal')
        self.assertEqual(code, 2)
        self.assertNotIn('Traceback', err)

    def test_plain_with_unsupported_origin_names_the_host(self):
        self.origin('git@git.example.com:o/r.git')
        code, _, err = self.create()
        self.assertEqual(code, 2)
        self.assertIn('git.example.com', err)

    def test_public_copy_needs_approval_exits_3_and_files_nothing(self):
        self.origin()
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        code, out, _ = self.public()
        self.assertEqual(code, 3)
        self.assertEqual(out['approval'], {'tracker': 'gh://o/r', 'title': 'Login fix',
                                           'body': 'We will fix the login flow.'})
        self.assertEqual(self.created_in(), [])

    def test_public_copy_with_yes_files_public_first(self):
        self.origin()
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        code, out, _ = self.public('--yes')
        self.assertEqual(code, 0)
        self.assertEqual(self.created_in(), ['o/r', 'me/notes'])
        public, internal = [call['body'] for call in self.hosts.calls() if 'body' in call]
        self.assertTrue(internal.startswith(f'Public issue: {PUBLIC_URL}\n\n'))
        self.assertNotIn('notes', public)
        self.assertEqual(out, {'issue': 'gh://me/notes#12', 'url': INTERNAL_URL,
                               'public': {'issue': 'gh://o/r#40', 'url': PUBLIC_URL}})

    def test_public_copy_confirm_off_in_user_file(self):
        self.origin()
        self.user('internal_issue_tracker = "gh://me/notes"\n[tasks]\nconfirm_public_copy = false\n')
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        self.assertEqual(self.public()[0], 0)

    def test_public_copy_confirm_off_in_repo_file_is_ignored(self):
        self.origin()
        self.config = {'internal_issue_tracker': 'gh://me/notes', 'tasks': {'confirm_public_copy': False}}
        self.assertEqual(self.public()[0], 3)
        self.assertEqual(self.created_in(), [])

    def test_public_copy_without_project_tracker_exits_1(self):
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        self.assertEqual(self.public('--yes')[0], 1)
        self.assertEqual(self.created_in(), [])

    def test_public_flags_without_internal_exit_2(self):
        self.config = {'issue_tracker': 'gh://o/r'}
        code, _, _ = self.create('--public-title', 'x', '--public-body-file', str(self.public_body))
        self.assertEqual(code, 2)

    def test_internal_failure_after_public_reports_public_exits_2(self):
        self.origin()
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        self.hosts.set({**json.loads(self.hosts.replies.read_text()),
                        'gh issue create me/notes': {'code': 1, 'stderr': 'rate limited'}})
        code, out, err = self.public('--yes')
        self.assertEqual(code, 2)
        self.assertEqual(out, {'public': {'issue': 'gh://o/r#40', 'url': PUBLIC_URL}})
        self.assertIn('rate limited', err)

    def onboard(self, issue='gh://o/r#40'):
        return self.task('onboard', '--repo', str(self.repo), issue, '--body-file', str(self.body))

    def test_onboard_copies_title_and_links(self):
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        code, out, _ = self.onboard()
        self.assertEqual(code, 0)
        self.assertEqual(out, {'issue': 'gh://me/notes#12', 'url': INTERNAL_URL,
                               'public': {'issue': 'gh://o/r#40', 'url': PUBLIC_URL}})
        [call] = [call for call in self.hosts.calls() if 'body' in call]
        self.assertIn('Login fails', call['args'])
        self.assertEqual(call['body'], f'Public issue: {PUBLIC_URL}\n\nFull internal detail')

    def test_onboard_private_source_exits_2(self):
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        code, _, err = self.onboard('gh://me/notes#3')
        self.assertEqual(code, 2)
        self.assertIn('internal tracker', err)
        self.hosts.set({**json.loads(self.hosts.replies.read_text()), 'gh repo view o/r': {'stdout': 'PRIVATE\n'}})
        code, _, err = self.onboard()
        self.assertEqual(code, 2)
        self.assertIn('private', err)
        self.assertEqual(self.created_in(), [])

    def test_onboard_bad_uri_exits_2(self):
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        code, _, err = self.onboard('gh://o/r')
        self.assertEqual(code, 2)
        self.assertIn('does not name an issue', err)

    def test_onboard_no_internal_exits_1(self):
        self.assertEqual(self.onboard()[0], 1)

    def test_onboard_public_internal_tracker_exits_2(self):
        self.config = {'internal_issue_tracker': 'gh://o/other'}
        self.hosts.set({**json.loads(self.hosts.replies.read_text()), 'gh repo view o/other': {'stdout': 'PUBLIC\n'}})
        self.assertEqual(self.onboard()[0], 2)
        self.assertEqual(self.created_in(), [])

    def test_lint_warns(self):
        self.user('issue_tracker = "gh://o/r"\n')
        code, _, err = self.task('lint')
        self.assertEqual(code, 0)
        self.assertIn('internal_issue_tracker', err)
        self.assertIn('internal_issue_tracker', self.create()[2])

    def test_lint_quiet(self):
        self.assertEqual(self.task('lint'), (0, None, ''))

    def test_missing_repo_exits_2(self):
        code, _, err = self.task('create', '--repo', str(self.tmp / 'nope'), '--title', 't',
                                 '--body-file', str(self.body))
        self.assertEqual(code, 2)
        self.assertIn('nope', err)

    def test_host_missing_exits_2_without_traceback(self):
        self.config = {'issue_tracker': 'gh://o/r'}
        only_git = self.tmp / 'only-git'
        only_git.mkdir()
        (only_git / 'git').symlink_to(shutil.which('git'))
        code, _, err = self.task('create', '--repo', str(self.repo), '--title', 't', '--body-file', str(self.body),
                                 path=str(only_git))
        self.assertEqual(code, 2)
        self.assertNotIn('Traceback', err)


if __name__ == '__main__':
    unittest.main()
