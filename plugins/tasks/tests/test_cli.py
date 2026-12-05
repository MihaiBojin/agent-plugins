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
NOTES_URL = 'https://github.com/me/notes/issues/12'
SIGNATURE = 'by [tasks](https://github.com/MihaiBojin/agent-plugins/tree/main/plugins/tasks)'


def issue(body='', state='OPEN', title='Login fails', comments=()):
    return {'stdout': json.dumps({'title': title, 'body': body, 'state': state,
                                  'comments': [{'body': text} for text in comments]})}


class CliCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.home = self.tmp / 'home'
        (self.home / '.claude').mkdir(parents=True)
        self.repo = self.tmp / 'repo'
        self.repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True)
        self.body = self.tmp / 'body.md'
        self.body.write_bytes(b'Full detail\r\nsecond line\n')
        self.replies = {
            'gh repo view me/notes': {'stdout': 'PRIVATE\n'},
            'gh repo view o/r': {'stdout': 'PUBLIC\n'},
            'gh repo view o/site': {'stdout': 'PUBLIC\n'},
            'gh issue create o/r': created(PUBLIC_URL),
            'gh issue create me/notes': created(NOTES_URL),
            'gh issue edit': {}, 'gh issue comment': {}, 'gh issue close': {},
        }
        self.hosts = Hosts(self.tmp / 'hosts', self.replies)
        self.config = {}

    def reply(self, **replies):
        self.replies.update(replies)
        self.hosts.set(self.replies)

    def allow(self, tracker, *mirrors, file='.claude'):
        (self.home / file).mkdir(exist_ok=True)
        (self.home / file / 'tasks.toml').write_text(
            f'["{self.repo}"]\ntracker = "{tracker}"\nmirrors = {json.dumps(list(mirrors))}\n', encoding='utf-8')

    def task(self, *args, path=None):
        env = {**os.environ, 'HOME': str(self.home), 'TASK_TEST_TOOLFILE': json.dumps(self.config),
               'PYTHONPATH': str(ROOT / 'tests' / 'stub'),
               'PATH': path if path is not None else f'{self.hosts.bin}{os.pathsep}{os.environ["PATH"]}'}
        env.pop('CODEX_HOME', None)
        done = subprocess.run([sys.executable, '-B', str(CLI), *args], capture_output=True, text=True, env=env)
        out = json.loads(done.stdout) if done.stdout.strip() else None
        return done.returncode, out, done.stderr

    def calls(self, *verb):
        """The calls of one kind, as (repository, number or None, body or None)."""
        found = []
        for call in self.hosts.calls():
            args = call['args']
            if tuple(args[:2]) == verb:
                number = int(args[2]) if args[2].isdigit() else None
                found.append((args[args.index('-R') + 1].removeprefix('github.com/'), number, call.get('body')))
        return found


class CreateTest(CliCase):
    def create(self, *extra):
        return self.task('create', '--repo', str(self.repo), '--title', 'Fix login', '--body-file', str(self.body),
                         *extra)

    def proposal(self):
        code, out, _ = self.create()
        self.assertEqual(code, 3)
        self.assertEqual(self.calls('issue', 'create'), [])
        self.assertEqual(out['allow']['path'], str(self.repo))
        return out['allow']['tracker'], out['allow']['visibility']

    def test_no_entry_proposes_the_closest_tracker_and_files_nothing(self):
        self.assertEqual(self.proposal(), (None, None))
        subprocess.run(['git', '-C', str(self.repo), 'remote', 'add', 'origin', 'git@github.com:o/r.git'], check=True)
        self.assertEqual(self.proposal(), ('gh://o/r', 'public'))
        self.config = {'internal_issue_tracker': 'gh://me/notes'}
        self.assertEqual(self.proposal(), ('gh://me/notes', 'private'))
        self.config = {'issue_tracker': 'gh://o/site', 'internal_issue_tracker': 'gh://me/notes'}
        self.assertEqual(self.proposal(), ('gh://o/site', 'public'))

    def test_proposal_without_a_host_answer_has_no_visibility(self):
        self.config = {'issue_tracker': 'gh://x/unknown'}
        self.assertEqual(self.proposal(), ('gh://x/unknown', None))

    def test_proposal_with_an_origin_on_another_host_is_null(self):
        subprocess.run(['git', '-C', str(self.repo), 'remote', 'add', 'origin', 'git@example.com:o/r.git'], check=True)
        self.assertEqual(self.proposal(), (None, None))

    def test_entry_decides_whatever_toolfile_says(self):
        self.config = {'issue_tracker': 'gh://o/r'}
        self.allow('gh://me/notes')
        code, out, _ = self.create()
        self.assertEqual((code, out), (0, {'issue': 'gh://me/notes#12', 'url': NOTES_URL}))
        self.assertEqual(self.calls('issue', 'create'), [('me/notes', None, 'Full detail\r\nsecond line\n')])

    def test_entry_in_the_codex_file_counts(self):
        self.allow('gh://me/notes', file='.codex')
        self.assertEqual(self.create()[0], 0)

    def test_entry_applies_in_a_subdirectory(self):
        self.allow('gh://me/notes')
        (self.repo / 'sub').mkdir()
        code, _, _ = self.task('create', '--repo', str(self.repo / 'sub'), '--title', 't',
                               '--body-file', str(self.body))
        self.assertEqual(code, 0)

    def test_two_files_with_different_trackers_exit_2(self):
        self.allow('gh://me/notes')
        self.allow('gh://o/r', file='.codex')
        code, out, err = self.create()
        self.assertEqual((code, out), (2, None))
        self.assertIn('different trackers', err)
        self.assertNotIn('Traceback', err)

    def test_internal_flag_is_gone(self):
        self.allow('gh://me/notes')
        self.assertEqual(self.create('--internal')[0], 2)
        self.assertEqual(self.calls('issue', 'create'), [])

    def test_lint_warns(self):
        (self.home / '.toolfile').write_text('issue_tracker = "gh://o/r"\n', encoding='utf-8')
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
        self.allow('gh://o/r')
        only_git = self.tmp / 'only-git'
        only_git.mkdir()
        (only_git / 'git').symlink_to(shutil.which('git'))
        code, _, err = self.task('create', '--repo', str(self.repo), '--title', 't', '--body-file', str(self.body),
                                 path=str(only_git))
        self.assertEqual(code, 2)
        self.assertNotIn('Traceback', err)


class MirrorTest(CliCase):
    def mirror(self, original, to, *extra):
        return self.task('mirror', '--repo', str(self.repo), original, '--to', to, '--body-file', str(self.body),
                         *extra)

    def test_no_entry_exits_3_with_the_create_proposal(self):
        code, out, _ = self.mirror('gh://o/r#40', 'gh://me/notes')
        self.assertEqual(code, 3)
        self.assertIn('tracker', out['allow'])

    def test_target_off_the_allowlist_exits_3(self):
        self.allow('gh://me/notes')
        code, out, _ = self.mirror('gh://me/notes#12', 'gh://o/r')
        self.assertEqual(code, 3)
        self.assertEqual(out, {'allow': {'path': str(self.repo), 'mirror': 'gh://o/r', 'visibility': 'public'}})
        self.assertEqual(self.hosts.calls()[-1]['args'][:2], ['repo', 'view'])

    def test_target_in_the_same_tracker_exits_2(self):
        self.allow('gh://me/notes')
        self.assertEqual(self.mirror('gh://me/notes#12', 'gh://ME/notes')[0], 2)

    def test_existing_copy_exits_2(self):
        self.allow('gh://me/notes', 'gh://o/r')
        self.reply(**{'gh issue view me/notes#12': issue('Mirrored-by: o/r#40\n\nx')})
        code, _, err = self.mirror('gh://me/notes#12', 'gh://o/r', '--yes')
        self.assertEqual(code, 2)
        self.assertIn('o/r#40', err)
        self.assertEqual(self.calls('issue', 'create'), [])

    def test_public_to_private_names_the_original_in_the_copy_only(self):
        self.allow('gh://me/notes', 'gh://o/r')
        self.reply(**{'gh issue view o/r#40': issue('Public text')})
        code, out, _ = self.mirror('gh://o/r#40', 'gh://me/notes')
        self.assertEqual((code, out), (0, {'issue': 'gh://me/notes#12', 'url': NOTES_URL, 'mirrored_by': False}))
        self.assertEqual(self.calls('issue', 'create'),
                         [('me/notes', None, 'Mirrors: o/r#40\n\nFull detail\r\nsecond line\n')])
        self.assertEqual(self.calls('issue', 'edit'), [])
        create = [call['args'] for call in self.hosts.calls() if call['args'][:2] == ['issue', 'create']][0]
        self.assertEqual(create[create.index('--title') + 1], 'Login fails')

    def test_public_to_public_names_both(self):
        self.allow('gh://o/site', 'gh://o/r')
        self.reply(**{'gh issue view o/site#5': issue('Site text\r\n')})
        code, out, _ = self.mirror('gh://o/site#5', 'gh://o/r', '--title', 'Tracking')
        self.assertEqual((code, out['mirrored_by']), (0, True))
        self.assertEqual(self.calls('issue', 'edit'), [('o/site', 5, 'Mirrored-by: o/r#40\n\nSite text\r\n')])

    def test_public_original_off_the_allowlist_is_not_edited(self):
        self.allow('gh://o/r')
        self.reply(**{'gh issue view o/site#5': issue('Site text')})
        code, out, _ = self.mirror('gh://o/site#5', 'gh://o/r')
        self.assertEqual((code, out['mirrored_by']), (0, False))
        self.assertEqual(self.calls('issue', 'edit'), [])

    def test_private_to_public_waits_for_approval_of_the_exact_body(self):
        self.allow('gh://me/notes', 'gh://o/r')
        self.reply(**{'gh issue view me/notes#12': issue('Secret detail')})
        code, out, _ = self.mirror('gh://me/notes#12', 'gh://o/r', '--title', 'Login fix')
        self.assertEqual(code, 3)
        self.assertEqual(out, {'approval': {'tracker': 'gh://o/r', 'title': 'Login fix',
                                            'body': 'Full detail\r\nsecond line\n'}})
        self.assertEqual(self.calls('issue', 'create'), [])

    def test_private_to_public_with_yes_keeps_the_private_name_out(self):
        self.allow('gh://me/notes', 'gh://o/r')
        self.reply(**{'gh issue view me/notes#12': issue('Secret detail')})
        code, out, _ = self.mirror('gh://me/notes#12', 'gh://o/r', '--title', 'Login fix', '--yes')
        self.assertEqual((code, out), (0, {'issue': 'gh://o/r#40', 'url': PUBLIC_URL, 'mirrored_by': True}))
        self.assertEqual(self.calls('issue', 'create'), [('o/r', None, 'Full detail\r\nsecond line\n')])
        self.assertEqual(self.calls('issue', 'edit'), [('me/notes', 12, 'Mirrored-by: o/r#40\n\nSecret detail')])

    def test_confirm_off_in_the_user_file_skips_the_approval(self):
        self.allow('gh://me/notes', 'gh://o/r')
        (self.home / '.toolfile').write_text('[tasks]\nconfirm_public_copy = false\n', encoding='utf-8')
        self.reply(**{'gh issue view me/notes#12': issue('Secret detail')})
        self.assertEqual(self.mirror('gh://me/notes#12', 'gh://o/r')[0], 0)

    def test_unknown_visibility_counts_as_private_original_and_public_target(self):
        self.allow('gh://x/a', 'gh://x/b')
        self.reply(**{'gh issue view x/a#1': issue('Detail')})
        code, out, _ = self.mirror('gh://x/a#1', 'gh://x/b')
        self.assertEqual(code, 3)
        self.assertIn('approval', out)

    def test_private_original_off_the_allowlist_exits_2_before_filing(self):
        self.allow('gh://o/r')
        self.reply(**{'gh issue view me/notes#12': issue('Secret detail')})
        code, _, err = self.mirror('gh://me/notes#12', 'gh://o/r', '--yes')
        self.assertEqual(code, 2)
        self.assertIn('me/notes', err)
        self.assertEqual(self.calls('issue', 'create'), [])

    def test_failed_edit_with_a_mirrors_line_is_a_warning(self):
        self.allow('gh://o/site', 'gh://o/r')
        self.reply(**{'gh issue view o/site#5': issue('Site text'),
                      'gh issue edit': {'code': 1, 'stderr': 'no rights'}})
        code, out, err = self.mirror('gh://o/site#5', 'gh://o/r')
        self.assertEqual((code, out), (0, {'issue': 'gh://o/r#40', 'url': PUBLIC_URL, 'mirrored_by': False}))
        self.assertIn('no rights', err)

    def test_failed_edit_without_a_mirrors_line_exits_2_and_names_the_copy(self):
        self.allow('gh://me/notes', 'gh://o/r')
        self.reply(**{'gh issue view me/notes#12': issue('Secret detail'),
                      'gh issue edit': {'code': 1, 'stderr': 'no rights'}})
        code, out, err = self.mirror('gh://me/notes#12', 'gh://o/r', '--yes')
        self.assertEqual(code, 2)
        self.assertEqual(out, {'issue': 'gh://o/r#40', 'url': PUBLIC_URL, 'add': 'Mirrored-by: o/r#40'})
        self.assertIn('me/notes#12', err)

    def test_across_hosts_the_line_is_a_url(self):
        self.allow('gh://o/r', 'glab://g/p')
        self.reply(**{'glab issue view g/p#3': {'stdout': json.dumps(
                          {'title': 'T', 'description': 'Text', 'state': 'opened'})},
                      'glab api projects/g%2Fp/issues/3/notes?per_page=100': {'stdout': '[]'},
                      'glab api projects/g%2Fp': {'stdout': '{"visibility": "public"}'},
                      'glab issue update g/p#3': {}})
        self.assertEqual(self.mirror('glab://g/p#3', 'gh://o/r')[0], 0)
        self.assertEqual(self.calls('issue', 'create')[0][2].splitlines()[0],
                         'Mirrors: https://gitlab.com/g/p/-/issues/3')
        update = [call for call in self.hosts.calls() if call['args'][:2] == ['issue', 'update']][0]
        self.assertEqual(update['body'], f'Mirrored-by: {PUBLIC_URL}\n\nText')

    def test_bad_issue_exits_2(self):
        self.allow('gh://me/notes', 'gh://o/r')
        code, _, err = self.mirror('o/r#40', 'gh://me/notes')
        self.assertEqual(code, 2)
        self.assertNotIn('Traceback', err)


class SyncTest(CliCase):
    def setUp(self):
        super().setUp()
        self.allow('gh://me/notes', 'gh://o/r', 'gh://o/site')

    def sync(self, *start):
        code, out, err = self.task('sync', '--repo', str(self.repo), *start)
        self.assertEqual(code, 0, err)
        return out

    def test_closed_original_closes_its_copy_with_a_signed_comment_first(self):
        self.reply(**{'gh issue view o/r#40': issue('Mirrors: me/notes#12\n\nx'),
                      'gh issue view me/notes#12': issue('detail', 'CLOSED')})
        out = self.sync('gh://o/r#40')
        self.assertEqual(out, {'checked': 2, 'closed': ['gh://o/r#40'], 'skipped': [], 'mismatched': []})
        changes = [call['args'][1] for call in self.hosts.calls() if call['args'][1] in ('comment', 'close')]
        self.assertEqual(changes, ['comment', 'close'])
        [(repo, number, text)] = self.calls('issue', 'comment')
        self.assertEqual((repo, number), ('o/r', 40))
        self.assertEqual(text.splitlines()[0], 'Closing because me/notes#12 is closed.')
        self.assertIn(SIGNATURE, text)
        self.assertRegex(text, r'Processed with [a-z ]+ by \[tasks\]')

    def test_pair_known_only_from_mirrored_by_closes_without_naming_the_private_issue(self):
        self.reply(**{'gh issue view me/notes#12': issue('Mirrored-by: o/r#40\n\ndetail', 'CLOSED'),
                      'gh issue view o/r#40': issue('summary')})
        self.assertEqual(self.sync('gh://me/notes#12')['closed'], ['gh://o/r#40'])
        text = self.calls('issue', 'comment')[0][2]
        self.assertNotIn('me/notes', text)
        self.assertEqual(text.splitlines()[0], 'Closing because the issue this one mirrors is closed.')

    def test_mirrored_by_claim_from_a_public_issue_closes_nothing(self):
        self.reply(**{'gh issue view o/r#66': issue('Mirrored-by: me/notes#12\n\nspam', 'CLOSED'),
                      'gh issue view me/notes#12': issue('detail')})
        out = self.sync('gh://o/r#66')
        self.assertEqual((out['closed'], out['mismatched']), ([], []))
        self.assertEqual(self.calls('issue', 'close'), [])

    def test_chain_closes_in_one_run(self):
        self.reply(**{'gh issue view me/notes#1': issue('', 'CLOSED'),
                      'gh issue view o/r#2': issue('Mirrors: o/site#9\nMirrors: me/notes#1\n'),
                      'gh issue view o/site#9': issue('', 'CLOSED'),
                      'gh issue view o/site#3': issue('Mirrors: o/r#2\n')})
        out = self.sync('gh://o/site#3')
        self.assertEqual((out['checked'], out['closed']), (4, ['gh://o/r#2', 'gh://o/site#3']))

    def test_loop_ends_and_reads_each_issue_once(self):
        self.reply(**{'gh issue view me/notes#1': issue('Mirrors: o/r#2\nMirrored-by: o/r#2\n'),
                      'gh issue view o/r#2': issue('Mirrors: me/notes#1\n')})
        out = self.sync('gh://me/notes#1')
        self.assertEqual((out['checked'], out['closed']), (2, []))
        self.assertEqual(len(self.calls('issue', 'view')), 2)

    def test_one_open_original_keeps_the_copy_open(self):
        self.reply(**{'gh issue view o/r#2': issue('Mirrors: me/notes#1\nMirrors: o/site#9\n'),
                      'gh issue view me/notes#1': issue('', 'CLOSED'), 'gh issue view o/site#9': issue('')})
        out = self.sync('gh://o/r#2')
        self.assertEqual((out['closed'], out['mismatched']), ([], []))

    def test_unreadable_original_is_skipped_and_closes_nothing(self):
        self.reply(**{'gh issue view o/r#2': issue('Mirrors: x/gone#1\n')})
        out = self.sync('gh://o/r#2')
        self.assertEqual((out['closed'], out['skipped']), ([], ['gh://x/gone#1']))

    def test_copy_off_the_allowlist_stays_open(self):
        self.reply(**{'gh issue view x/other#2': issue('Mirrors: me/notes#1\n'),
                      'gh issue view me/notes#1': issue('', 'CLOSED')})
        out = self.sync('gh://x/other#2')
        self.assertEqual(out['closed'], [])
        self.assertEqual(out['mismatched'], [{'issue': 'gh://x/other#2',
                                              'problem': 'open while its original is closed; '
                                                         'gh://x/other is not on the allowlist'}])
        self.assertEqual(self.calls('issue', 'close'), [])

    def test_reopened_copy_is_reported_and_not_closed_again(self):
        self.reply(**{'gh issue view o/r#40': issue('Mirrors: me/notes#12\n', comments=['hello', f'x\n\n{SIGNATURE}.']),
                      'gh issue view me/notes#12': issue('', 'CLOSED')})
        out = self.sync('gh://o/r#40')
        self.assertEqual(out['closed'], [])
        self.assertEqual(out['mismatched'], [{'issue': 'gh://o/r#40', 'problem': 'reopened after task closed it'}])
        self.assertEqual(self.calls('issue', 'comment') + self.calls('issue', 'close'), [])

    def test_closed_copy_with_an_open_original_is_reported(self):
        self.reply(**{'gh issue view o/r#40': issue('Mirrors: me/notes#12\n', 'CLOSED'),
                      'gh issue view me/notes#12': issue('')})
        self.assertEqual(self.sync('gh://o/r#40')['mismatched'],
                         [{'issue': 'gh://o/r#40', 'problem': 'closed while gh://me/notes#12 is open'}])

    def test_failed_close_exits_2(self):
        self.reply(**{'gh issue view o/r#40': issue('Mirrors: me/notes#12\n'),
                      'gh issue view me/notes#12': issue('', 'CLOSED'),
                      'gh issue close': {'code': 1, 'stderr': 'no rights'}})
        code, _, err = self.task('sync', '--repo', str(self.repo), 'gh://o/r#40')
        self.assertEqual(code, 2)
        self.assertIn('no rights', err)

    def test_without_an_issue_the_walk_starts_from_every_allowed_tracker(self):
        self.reply(**{'gh issue list me/notes': {'stdout': json.dumps(
                          [{'number': 12, 'body': 'Mirrored-by: o/r#40\n'}, {'number': 13, 'body': 'plain'}])},
                      'gh issue list o/r': {'stdout': '[]'},
                      'gh issue list o/site': {'stdout': json.dumps([{'number': 3, 'body': 'Mirrors: o/r#40\n'}])},
                      'gh issue view me/notes#12': issue('Mirrored-by: o/r#40\n', 'CLOSED'),
                      'gh issue view o/r#40': issue('summary'),
                      'gh issue view o/site#3': issue('Mirrors: o/r#40\n')})
        out = self.sync()
        self.assertEqual((out['checked'], out['closed']), (3, ['gh://o/r#40', 'gh://o/site#3']))

    def test_no_entry_exits_3(self):
        (self.home / '.claude' / 'tasks.toml').unlink()
        self.assertEqual(self.task('sync', '--repo', str(self.repo))[0], 3)


if __name__ == '__main__':
    unittest.main()
