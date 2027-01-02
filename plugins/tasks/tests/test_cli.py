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


def issue(body='', state='OPEN', title='Login fails', comments=(), mine=True):
    return {'stdout': json.dumps({'title': title, 'body': body, 'state': state,
                                  'comments': [{'body': text, 'viewerDidAuthor': mine}
                                               for text in comments]})}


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

    def reply(self, **replies):
        self.replies.update(replies)
        self.hosts.set(self.replies)

    def defaults(self, text):
        (self.home / '.claude' / 'tasks.toml').write_text(text, encoding='utf-8')

    def allow(self, tracker, *mirrors, file='.claude'):
        (self.home / file).mkdir(exist_ok=True)
        (self.home / file / 'tasks.toml').write_text(
            f'["{self.repo}"]\ntracker = "{tracker}"\napproved_mirrors = {json.dumps(list(mirrors))}\n', encoding='utf-8')

    def task(self, *args, path=None):
        env = {**os.environ, 'HOME': str(self.home),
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

    def test_no_entry_offers_origin_alongside_the_default_and_files_nothing(self):
        self.assertEqual(self.proposal(), (None, None))
        subprocess.run(['git', '-C', str(self.repo), 'remote', 'add', 'origin', 'git@github.com:o/r.git'], check=True)
        self.assertEqual(self.proposal(), ('gh://o/r', 'public'))
        self.defaults('default_tracker = "gh://me/notes"\n')
        (self.repo / '.toolfile').write_text('issue_tracker = "gh://o/site"\n', encoding='utf-8')
        code, out, err = self.create()
        self.assertEqual(code, 3, err)
        self.assertEqual(out['allow'], {
            'path': str(self.repo), 'tracker': 'gh://me/notes', 'visibility': 'private',
            'origin': {'tracker': 'gh://o/r', 'visibility': 'public'},
        })
        self.assertEqual(self.calls('issue', 'create'), [])

    def test_matching_default_and_origin_appear_once(self):
        self.defaults('default_tracker = "gh://O/R"\n')
        subprocess.run(['git', '-C', str(self.repo), 'remote', 'add', 'origin', 'https://github.com/o/r.git'],
                       check=True)
        code, out, err = self.create()
        self.assertEqual(code, 3, err)
        self.assertNotIn('origin', out['allow'])
        self.assertEqual(out['allow']['tracker'], 'gh://O/R')
        self.assertEqual(len(self.hosts.calls()), 1)

    def test_gitlab_origin_remains_a_choice_when_visibility_is_unknown(self):
        self.defaults('default_tracker = "gh://me/notes"\n')
        subprocess.run(['git', '-C', str(self.repo), 'remote', 'add', 'origin', 'git@gitlab.com:g/p.git'], check=True)
        code, out, err = self.create()
        self.assertEqual(code, 3, err)
        self.assertEqual(out['allow']['origin'], {'tracker': 'glab://g/p', 'visibility': None})

    def test_proposal_without_a_host_answer_has_no_visibility(self):
        self.defaults('default_tracker = "gh://x/unknown"\n')
        self.assertEqual(self.proposal(), ('gh://x/unknown', None))

    def test_proposal_with_an_origin_on_another_host_or_a_path_is_null(self):
        subprocess.run(['git', '-C', str(self.repo), 'remote', 'add', 'origin', 'git@example.com:o/r.git'], check=True)
        self.assertEqual(self.proposal(), (None, None))
        subprocess.run(['git', '-C', str(self.repo), 'remote', 'set-url', 'origin', '/srv/git/x.git'], check=True)
        self.assertEqual(self.proposal(), (None, None))

    def test_entry_decides_whatever_the_default_says(self):
        self.allow('gh://me/notes')
        entry = (self.home / '.claude' / 'tasks.toml').read_text(encoding='utf-8')
        self.defaults('default_tracker = "gh://o/r"\n' + entry)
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

    def created_with(self):
        return [call['args'] for call in self.hosts.calls() if call['args'][:2] == ['issue', 'create']]

    def test_type_labels_the_issue_and_marks_a_uat_title(self):
        self.allow('gh://me/notes')
        self.reply(**{'gh issue edit': {}})
        code, out, err = self.create('--type', 'uat', '--breaking')
        self.assertEqual((code, out['labels']), (0, ['task:uat', 'breaking']), err)
        self.assertIn('[UAT] Fix login', self.created_with()[0])
        edit = [call['args'] for call in self.hosts.calls() if call['args'][:2] == ['issue', 'edit']]
        self.assertEqual(edit[0][-2:], ['--add-label', 'task:uat,breaking'])

    def test_type_keeps_a_title_that_has_the_mark_and_leaves_a_feature_title_alone(self):
        self.allow('gh://me/notes')
        self.reply(**{'gh issue edit': {}})
        self.task('create', '--repo', str(self.repo), '--title', '[test] Login', '--body-file', str(self.body),
                  '--type', 'test')
        self.create('--type', 'feature')
        self.assertEqual([args[args.index('--title') + 1] for args in self.created_with()],
                         ['[test] Login', 'Fix login'])

    def test_refused_label_leaves_the_issue_filed_and_warns(self):
        self.allow('gh://me/notes')
        self.reply(**{'gh issue edit': {'code': 1, 'stderr': 'no'}, 'gh label create': {'code': 1, 'stderr': 'no'}})
        code, out, err = self.create('--type', 'bug')
        self.assertEqual((code, out), (0, {'issue': 'gh://me/notes#12', 'url': NOTES_URL, 'labels': []}))
        self.assertIn('filed without the labels task:bug', err)

    def test_closed_closes_the_issue_it_filed(self):
        self.allow('gh://me/notes')
        code, out, err = self.create('--closed')
        self.assertEqual((code, out), (0, {'issue': 'gh://me/notes#12', 'url': NOTES_URL}), err)
        self.assertEqual(self.calls('issue', 'close'), [('me/notes', 12, None)])

    def test_failed_close_exits_2_and_names_the_open_issue(self):
        self.allow('gh://me/notes')
        self.reply(**{'gh issue close': {'code': 1, 'stderr': 'boom'}})
        code, out, err = self.create('--closed')
        self.assertEqual((code, out), (2, {'issue': 'gh://me/notes#12', 'url': NOTES_URL}))
        self.assertIn('open', err)

    def test_parent_in_the_tracker_files_a_sub_issue(self):
        self.allow('gh://me/notes')
        code, out, err = self.create('--parent', 'gh://me/notes#7')
        self.assertEqual((code, out['parent']), (0, 'gh://me/notes#7'), err)
        args = self.created_with()[0]
        self.assertEqual(args[args.index('--parent') + 1], '7')

    def test_parent_in_another_tracker_files_the_issue_alone(self):
        self.allow('gh://me/notes')
        code, out, err = self.create('--parent', 'gh://o/r#7')
        self.assertEqual((code, out['parent']), (0, None), err)
        self.assertNotIn('--parent', self.created_with()[0])
        self.assertIn('gh://o/r#7', err)

    def test_parent_on_gitlab_files_the_issue_alone(self):
        self.allow('glab://g/p')
        self.reply(**{'glab issue create g/p': created('https://gitlab.com/g/p/-/issues/3')})
        code, out, err = self.create('--parent', 'glab://g/p#7')
        self.assertEqual((code, out['parent']), (0, None), err)
        self.assertNotIn('--parent', self.created_with()[0])

    def test_minimum_visibility_accepts_the_trackers_that_meet_it(self):
        self.reply(**{'gh repo view me/team': {'stdout': 'INTERNAL\n'},
                      'gh issue create me/team': created('https://github.com/me/team/issues/9')})
        for flag, tracker in (('--private', 'me/notes'), ('--internal', 'me/notes'), ('--internal', 'me/team')):
            self.allow(f'gh://{tracker}')
            code, out, err = self.create(flag)
            self.assertEqual(code, 0, err)
            self.assertNotIn('redirected_from', out)
            self.assertEqual(self.calls('issue', 'create')[-1][0], tracker)

    def test_minimum_visibility_refuses_the_trackers_below_it(self):
        self.reply(**{'gh repo view me/team': {'stdout': 'INTERNAL\n'}})
        for flag, tracker in (('--private', 'me/team'), ('--private', 'o/r'), ('--internal', 'o/r'),
                              ('--private', 'x/unknown'), ('--internal', 'x/unknown')):
            self.allow(f'gh://{tracker}')
            code, out, err = self.create(flag, '--yes')
            self.assertEqual((code, out), (2, None), (flag, tracker))
            self.assertIn(flag, err)
            self.assertIn(f'gh://{tracker}', err)
        self.assertEqual(self.created_with(), [])

    def test_private_and_internal_exclude_each_other(self):
        self.allow('gh://me/notes')
        self.assertEqual(self.create('--private', '--internal')[0], 2)
        self.assertEqual(self.created_with(), [])

    def with_default(self, default, tracker):
        self.allow(tracker)
        entry = (self.home / '.claude' / 'tasks.toml').read_text(encoding='utf-8')
        self.defaults(f'default_tracker = "{default}"\n' + entry)

    def test_a_default_tracker_that_meets_the_minimum_waits_for_approval(self):
        self.with_default('gh://me/notes', 'gh://o/r')
        code, out, err = self.create('--private')
        self.assertEqual(code, 3, err)
        self.assertEqual(out, {'approval': {
            'tracker': 'gh://me/notes', 'visibility': 'private', 'title': 'Fix login',
            'instead_of': {'tracker': 'gh://o/r', 'visibility': 'public'}}})
        self.assertIn('gh://o/r is PUBLIC', err)
        self.assertEqual(self.created_with(), [])

    def test_yes_files_in_the_default_tracker_without_the_parent_of_the_first(self):
        self.with_default('gh://me/notes', 'gh://o/r')
        code, out, err = self.create('--private', '--yes', '--closed', '--parent', 'gh://o/r#7')
        self.assertEqual((code, out), (0, {'issue': 'gh://me/notes#12', 'url': NOTES_URL,
                                           'redirected_from': 'gh://o/r', 'parent': None}), err)
        self.assertNotIn('--parent', self.created_with()[0])
        self.assertEqual(self.calls('issue', 'close'), [('me/notes', 12, None)])

    def test_neither_tracker_meets_the_minimum(self):
        self.with_default('gh://o/site', 'gh://o/r')
        code, out, err = self.create('--private', '--yes')
        self.assertEqual((code, out), (2, None))
        self.assertIn('gh://o/r is PUBLIC', err)
        self.assertIn('gh://o/site is PUBLIC', err)
        self.assertEqual(self.created_with(), [])

    def test_yes_alone_changes_no_tracker(self):
        self.with_default('gh://me/notes', 'gh://o/r')
        self.assertEqual(self.create('--yes')[1], {'issue': 'gh://o/r#40', 'url': PUBLIC_URL})

    def test_to_waits_for_approval_and_states_the_visibility(self):
        for to, seen in (('gh://me/notes', 'private'), ('gh://o/r', 'public')):
            with self.subTest(to=to):
                code, out, err = self.create('--to', to)
                self.assertEqual((code, out), (3, {'approval': {
                    'tracker': to, 'visibility': seen, 'title': 'Fix login'}}), err)
        self.assertIn('gh://o/r is PUBLIC', err)
        self.assertEqual(self.created_with(), [])

    def test_to_with_yes_files_there_whatever_the_checkout_approves(self):
        for approve in (lambda: None, lambda: self.allow('gh://o/r')):
            approve()
            code, out, err = self.create('--to', 'gh://me/notes', '--yes', '--parent', 'gh://me/notes#7')
            self.assertEqual((code, out), (0, {'issue': 'gh://me/notes#12', 'url': NOTES_URL,
                                               'parent': 'gh://me/notes#7'}), err)

    def test_to_the_approved_tracker_needs_no_second_approval(self):
        self.allow('gh://o/r')
        self.assertEqual(self.create('--to', 'gh://o/r')[0], 0)

    def test_to_a_tracker_below_the_minimum_files_nothing(self):
        self.with_default('gh://me/notes', 'gh://me/notes')
        code, out, err = self.create('--to', 'gh://o/r', '--private', '--yes')
        self.assertEqual((code, out), (2, None))
        self.assertIn('does not meet --private', err)
        self.assertEqual(self.created_with(), [])

    def test_missing_approval_names_each_choice_with_its_visibility(self):
        subprocess.run(['git', '-C', str(self.repo), 'remote', 'add', 'origin', 'git@github.com:o/r.git'], check=True)
        self.defaults('default_tracker = "gh://me/notes"\n')
        code, _, err = self.create('--yes')
        self.assertEqual(code, 3)
        self.assertIn('gh://me/notes is private', err)
        self.assertIn('gh://o/r is PUBLIC', err)
        self.assertNotIn('--private', err)
        err = self.create('--private')[2]
        self.assertIn('gh://o/r is PUBLIC: anyone can read an issue filed there, and it does not meet --private', err)
        self.assertNotIn('gh://me/notes is private, and it does not', err)
        self.assertEqual(self.created_with(), [])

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
        code, out, err = self.mirror('gh://me/notes#12', 'gh://o/r')
        self.assertEqual(code, 3)
        self.assertIn('approved_mirrors', err)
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
        entry = (self.home / '.claude' / 'tasks.toml').read_text(encoding='utf-8')
        self.defaults('confirm_public_copy = false\n' + entry)
        self.reply(**{'gh issue view me/notes#12': issue('Secret detail')})
        self.assertEqual(self.mirror('gh://me/notes#12', 'gh://o/r')[0], 0)

    def test_unknown_visibility_on_both_sides_exits_2_before_filing(self):
        self.allow('gh://x/a', 'gh://x/b')
        self.reply(**{'gh issue view x/a#1': issue('Detail')})
        code, _, err = self.mirror('gh://x/a#1', 'gh://x/b', '--yes')
        self.assertEqual(code, 2)
        self.assertIn('visibility', err)
        self.assertEqual(self.calls('issue', 'create'), [])

    def test_unknown_original_with_a_public_target_waits_for_approval(self):
        self.allow('gh://x/a', 'gh://o/r')
        self.reply(**{'gh issue view x/a#1': issue('Detail')})
        code, out, _ = self.mirror('gh://x/a#1', 'gh://o/r')
        self.assertEqual(code, 3)
        self.assertIn('approval', out)

    def test_unknown_target_is_never_named_in_a_public_original(self):
        self.allow('gh://o/site', 'gh://x/b')
        self.reply(**{'gh issue view o/site#5': issue('Site text'),
                      'gh issue create x/b': created('https://github.com/x/b/issues/2')})
        code, out, _ = self.mirror('gh://o/site#5', 'gh://x/b')
        self.assertEqual((code, out['mirrored_by']), (0, False))
        self.assertEqual(self.calls('issue', 'edit'), [])

    def test_write_back_reads_the_original_again_before_it_edits(self):
        self.allow('gh://o/site', 'gh://o/r')
        self.reply(**{'gh issue view o/site#5': issue('Site text')})
        self.mirror('gh://o/site#5', 'gh://o/r')
        kinds = [call['args'][1] for call in self.hosts.calls() if call['args'][0] == 'issue']
        self.assertEqual(kinds, ['view', 'create', 'view', 'edit'])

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
        self.reply(**{'gh issue view me/notes#12': issue('Mirrors: o/r#40\n\nx'),
                      'gh issue view o/r#40': issue('public text', 'CLOSED')})
        out = self.sync('gh://me/notes#12')
        self.assertEqual(out, {'checked': 2, 'closed': ['gh://me/notes#12'], 'skipped': [], 'mismatched': []})
        changes = [call['args'][1] for call in self.hosts.calls() if call['args'][1] in ('comment', 'close')]
        self.assertEqual(changes, ['comment', 'close'])
        [(repo, number, text)] = self.calls('issue', 'comment')
        self.assertEqual((repo, number), ('me/notes', 12))
        self.assertEqual(text.splitlines()[0], 'Closing because o/r#40 is closed.')
        self.assertIn(SIGNATURE, text)
        self.assertRegex(text, r'<sub>Processed with (care|patience|caffeine|mild stubbornness) by \[tasks\]\(\S+\)\.</sub>$')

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

    def test_a_public_issue_that_names_a_private_original_is_not_followed(self):
        self.reply(**{'gh issue view o/r#66': issue('Mirrors: me/notes#12\n\nspam'),
                      'gh issue view me/notes#12': issue('detail', 'CLOSED')})
        out = self.sync('gh://o/r#66')
        self.assertEqual((out['closed'], out['mismatched']), ([], []))
        self.assertEqual(self.calls('issue', 'comment') + self.calls('issue', 'close'), [])

    def test_claim_from_a_private_tracker_off_the_allowlist_closes_nothing(self):
        self.reply(**{'gh repo view evil/priv': {'stdout': 'PRIVATE\n'},
                      'gh issue view evil/priv#1': issue('Mirrored-by: o/site#5\n', 'CLOSED'),
                      'gh issue view o/site#5': issue('victim')})
        out = self.sync('gh://evil/priv#1')
        self.assertEqual((out['closed'], out['mismatched']), ([], []))

    def test_claim_from_an_internal_tracker_closes_nothing(self):
        self.reply(**{'gh repo view me/notes': {'stdout': 'INTERNAL\n'},
                      'gh issue view me/notes#12': issue('Mirrored-by: o/r#40\n', 'CLOSED'),
                      'gh issue view o/r#40': issue('victim')})
        self.assertEqual(self.sync('gh://me/notes#12')['closed'], [])

    def test_signature_in_a_comment_by_somebody_else_does_not_block_the_close(self):
        self.reply(**{'gh issue view me/notes#12': issue('Mirrors: o/r#40\n', comments=[f'x {SIGNATURE}.'], mine=False),
                      'gh issue view o/r#40': issue('', 'CLOSED')})
        self.assertEqual(self.sync('gh://me/notes#12')['closed'], ['gh://me/notes#12'])

    def test_tracker_that_cannot_be_listed_is_skipped(self):
        self.reply(**{'gh issue list me/notes': {'stdout': json.dumps([{'number': 12, 'body': 'Mirrors: o/r#40\n'}])},
                      'gh issue list o/r': {'code': 1, 'stderr': 'down'}, 'gh issue list o/site': {'stdout': '[]'},
                      'gh issue view me/notes#12': issue('Mirrors: o/r#40\n'),
                      'gh issue view o/r#40': issue('', 'CLOSED')})
        out = self.sync()
        self.assertEqual((out['closed'], out['skipped']), (['gh://me/notes#12'], ['gh://o/r']))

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

    def test_copy_off_the_allowlist_stays_open_and_unreported(self):
        self.reply(**{'gh repo view x/other': {'stdout': 'PRIVATE\n'},
                      'gh issue view x/other#2': issue('Mirrors: o/r#40\n'),
                      'gh issue view o/r#40': issue('', 'CLOSED')})
        out = self.sync('gh://x/other#2')
        self.assertEqual((out['closed'], out['mismatched']), ([], []))
        self.assertEqual(self.calls('issue', 'close'), [])

    def test_reopened_copy_is_reported_and_not_closed_again(self):
        self.reply(**{'gh issue view me/notes#12': issue('Mirrors: o/r#40\n', comments=['hello', f'x\n\n{SIGNATURE}.']),
                      'gh issue view o/r#40': issue('', 'CLOSED')})
        out = self.sync('gh://me/notes#12')
        self.assertEqual(out['closed'], [])
        self.assertEqual([found['issue'] for found in out['mismatched']], ['gh://me/notes#12'])
        self.assertIn('reopened after task closed it', out['mismatched'][0]['problem'])
        self.assertEqual(self.calls('issue', 'comment') + self.calls('issue', 'close'), [])

    def test_closed_copy_with_an_open_original_is_reported(self):
        self.reply(**{'gh issue view me/notes#12': issue('Mirrors: o/r#40\n', 'CLOSED'),
                      'gh issue view o/r#40': issue('')})
        self.assertEqual(self.sync('gh://me/notes#12')['mismatched'],
                         [{'issue': 'gh://me/notes#12', 'problem': 'closed while gh://o/r#40 is open'}])

    def test_failed_close_is_reported_and_the_run_goes_on(self):
        self.reply(**{'gh issue view me/notes#12': issue('Mirrors: o/r#40\n'),
                      'gh issue view o/site#3': issue('Mirrors: o/r#40\n'),
                      'gh issue view o/r#40': issue('Mirrored-by: me/notes#12\nMirrored-by: o/site#3\n', 'CLOSED'),
                      'gh issue close me/notes': {'code': 1, 'stderr': 'no rights'}})
        out = self.sync('gh://o/r#40')
        self.assertEqual(out['closed'], ['gh://o/site#3'])
        self.assertEqual([found['issue'] for found in out['mismatched']], ['gh://me/notes#12'])
        self.assertIn('no rights', out['mismatched'][0]['problem'])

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
