import concurrent.futures
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'lib' / 'cli.py'


class DialogueTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'state'
        self.work = Path(self.tmp.name) / 'work'
        self.work.mkdir()
        self.home = Path(self.tmp.name) / 'home'
        self.home.mkdir()
        # The machine's own ~/.dialogue.toml must not reach a test.
        self.env = dict(os.environ, DIALOGUE_STATE_DIR=str(self.root), PYTHONDONTWRITEBYTECODE='1',
                        HOME=str(self.home))
        self.configure(enabled=True)

    def configure(self, directory=None, text=None, **keys):
        """Write .dialogue.toml from keys; a dict value becomes a table."""
        lines = [f'{key} = {json.dumps(value)}' for key, value in keys.items() if not isinstance(value, dict)]
        for key, value in keys.items():
            if isinstance(value, dict):
                lines += [f'[{key}]', *(f'{k} = {json.dumps(v)}' for k, v in value.items())]
        path = (directory or self.work) / '.dialogue.toml'
        path.write_text(text if text is not None else '\n'.join(lines) + '\n')
        return path

    def run_cli(self, *args, session='a', client='codex', payload=None, ok=True, cwd=None, stdin=None):
        cmd = [sys.executable, str(CLI), '--client', client, '--session', session, *args]
        result = subprocess.run(cmd, env=self.env, input=stdin if stdin is not None else json.dumps(payload) if payload else None,
                                capture_output=True, text=True, cwd=cwd or self.work)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def session_path(self, session='a', client='codex'):
        return self.root / 'sessions' / client / f'{session}.json'

    def state(self, **kwargs):
        return json.loads(self.session_path(**kwargs).read_text())

    def hook_context(self, payload, client='codex', cwd=None):
        """What both SessionStart hook parts inject, joined, or '' when neither prints."""
        parts = []
        for args in (('hook',), ('hook', '--part', 'threads')):
            output = self.run_cli(*args, client=client, payload=payload, cwd=cwd).stdout
            if output:
                parts.append(json.loads(output)['hookSpecificOutput']['additionalContext'])
        return '\n\n'.join(parts)

    def test_without_a_config_dialogue_is_off_and_threads_still_work(self):
        (self.work / '.dialogue.toml').unlink()
        self.assertEqual(self.hook_context({'session_id': 'a', 'source': 'startup'}), '')
        self.assertIn('Dialogue is off here', self.run_cli('render').stdout)
        self.run_cli('thread', 'open', 'Kept')
        self.configure(enabled=False)
        self.assertEqual(self.hook_context({'session_id': 'a', 'source': 'startup'}), '')
        self.configure(enabled=True)
        self.assertIn('### 1/ Kept', self.hook_context({'session_id': 'a', 'source': 'startup'}))

    def test_the_nearest_config_upward_applies_and_a_bad_one_is_reported(self):
        nested = self.work / 'a' / 'b'
        nested.mkdir(parents=True)
        self.assertIn('by ' + str(self.work.resolve() / '.dialogue.toml'), self.run_cli('render', cwd=nested).stdout)
        self.configure(self.work / 'a', comms='plain', enabled=True)
        self.assertIn('Communication profile is plain', self.run_cli('render', cwd=nested).stdout)
        for text, error in (('enabled = "yes"\n', 'enabled must be true or false'),
                            ('colour = "red"\n', 'unknown key: colour'),
                            ('comms = "loud"\n', 'comms must be one of'),
                            ('[guidelines]\nnope = true\n', 'guidelines must map'),
                            ('enabled = \n', 'cannot read')):
            with self.subTest(text=text):
                self.configure(text=text)
                context = self.hook_context({'session_id': 'a', 'source': 'startup', 'cwd': str(self.work)})
                self.assertIn(error, context)
                self.assertIn('Dialogue is off until the file is fixed', context)
                self.assertNotIn('Thread protocol', context)

    def test_the_user_file_supplies_the_keys_the_nearest_file_leaves_out(self):
        user = self.configure(self.home, enabled=True, comms='plain', style='ste', guidelines={'bluf': True})
        self.configure(comms='efficient', guidelines={'tables': True})
        text = self.run_cli('render').stdout
        self.assertIn(f'by {self.work.resolve() / ".dialogue.toml"}', text)
        self.assertIn(f'{user.resolve()} supplies the keys', text)
        self.assertIn('Communication profile: efficient', text)
        for line in ('- BLUF:', '- Tables for comparisons:', 'ste-inspired'):
            self.assertIn(line, text)

    def test_the_user_file_applies_alone_and_a_bad_one_turns_dialogue_off(self):
        (self.work / '.dialogue.toml').unlink()
        user = self.configure(self.home, enabled=True)
        self.assertIn(f'by {user.resolve()}', self.run_cli('render').stdout)
        self.configure(enabled=True)
        self.configure(self.home, text='colour = "red"\n')
        context = self.hook_context({'session_id': 'a', 'source': 'startup', 'cwd': str(self.work)})
        self.assertIn(f'cannot read {user.resolve()}: unknown key: colour', context)
        self.assertNotIn('Thread protocol', context)

    def test_help_lists_every_key_and_value_and_writes_nothing(self):
        text = self.run_cli('help').stdout
        for expected in ('| enabled | false |', '| comms | "pyramid" | pyramid, direct, plain, efficient |',
                         '| style | "plain" | plain, ste |', '| signals | "off" | off, intent, full |',
                         '| decisions | false |', '| decisions_to | "repo" | repo, tracker |',
                         '- bluf (structure):', '- ste: '):
            self.assertIn(expected, text)
        self.assertNotIn('sbar', text)
        self.assertFalse(self.root.exists())

    def test_help_lists_the_markers_of_the_readme_and_the_policy(self):
        def rows(text):
            table = text.split('| Marker', 1)[1].split('\n\n', 1)[0]
            return re.findall(r'^\| (`.*?) +\| (.*?) +\|$', table, re.M)

        def shapes(text):
            """Markers without their thread number, their text or the optional slash."""
            found = {re.sub(r'\d+', 'N', marker.split()[0]) for marker in re.findall(r'`([^`]+)`', text)}
            return {re.sub(r'^(N?\+|Na)/$', r'\1', marker) for marker in found}

        helped = rows(self.run_cli('help').stdout)
        self.assertTrue(helped)
        self.assertEqual(helped, rows((ROOT / 'README.md').read_text(encoding='utf-8')))
        policy = (ROOT / 'policy' / 'threads.md').read_text(encoding='utf-8')
        documented = [line.split(':', 1)[0] for line in policy.splitlines() if line.startswith('- `')]
        self.assertEqual(shapes(' '.join(marker for marker, _ in helped)), shapes(' '.join(documented)))

    def test_preflight_creates_the_home_file_once_and_warns_when_it_is_off(self):
        path = self.home / '.dialogue.toml'
        self.assertIn('Created', self.run_cli('preflight').stdout)
        self.assertIn('enabled = true', path.read_text())
        self.assertIn('Nothing changed', self.run_cli('preflight').stdout)
        for text, warning in (('enabled = false\n', 'does not set enabled = true'),
                              ('comms = "plain"\n', 'does not set enabled = true'),
                              ('enabled = \n', 'cannot read')):
            with self.subTest(text=text):
                path.write_text(text)
                output = self.run_cli('preflight').stdout
                self.assertIn('WARNING', output)
                self.assertIn(warning, output)
                self.assertEqual(path.read_text(), text)

    @unittest.skipIf(os.name == 'nt' or (hasattr(os, 'geteuid') and os.geteuid() == 0),
                     'requires POSIX file permissions for a non-root user')
    def test_denied_state_writes_explain_codex_permission_and_preserve_records(self):
        self.root = Path(self.tmp.name) / 'dialogue state'
        self.env['DIALOGUE_STATE_DIR'] = str(self.root)
        self.env['CODEX_HOME'] = str(Path(self.tmp.name) / 'codex home')
        self.run_cli('thread', 'open', 'Saved')
        saved = self.session_path().read_bytes()
        lock = self.root / '.lock'
        lock.chmod(0o400)
        self.addCleanup(lock.chmod, 0o600)
        result = self.run_cli('thread', 'open', 'Denied', ok=False)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, '')
        for text in (str(lock), 'sandbox_workspace_write.writable_roots', str(self.root),
                     str(Path(self.env['CODEX_HOME']) / 'config.toml'), 'restart'):
            self.assertIn(text, result.stderr)
        self.assertEqual(self.session_path().read_bytes(), saved)
        result = self.run_cli('thread', 'open', 'Denied', client='claude', ok=False)
        self.assertIn(str(lock), result.stderr)
        self.assertNotIn('sandbox_workspace_write', result.stderr)

    def test_hook_restores_each_client_and_compaction(self):
        for client in ('codex', 'claude'):
            self.run_cli('thread', 'open', 'Choose storage', '--body', 'Need a portable runtime', client=client)
            for source in ('startup', 'resume', 'compact'):
                context = self.hook_context({'session_id': 'a', 'source': source}, client=client)
                self.assertIn('Choose storage', context)
                self.assertIn('Need a portable runtime', context)
                self.assertIn(f'{client} session a', context)

    def test_export_prints_every_thread_settled_first(self):
        self.assertEqual(self.run_cli('thread', 'export').stdout, 'No threads.\n')
        self.run_cli('thread', 'open', 'Storage', '--body', 'SQLite needs a migration.', '--context', 'lib/store.py')
        self.run_cli('thread', 'open', 'Retries')
        self.run_cli('thread', 'option', '1', 'Use JSON', '--recommended')
        self.run_cli('thread', 'option', '2', 'Three attempts')
        self.run_cli('thread', 'choose', '1', 'a')
        self.assertEqual(self.run_cli('thread', 'export').stdout, (
            '# Decisions\n\n## Settled\n\n### 1/ Storage\n\nOutcome: chose 1a/ Use JSON\n\n'
            'Context: lib/store.py\n\nSQLite needs a migration.\n\n'
            '## Open\n\n### 2/ Retries\n\n2a/ Three attempts\n'))

    def test_a_chosen_thread_is_recorded_when_decisions_is_on(self):
        repo = self.work / 'repo'
        repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        self.run_cli('thread', 'open', 'Storage: JSON or SQLite?', '--body', 'SQLite needs a migration.')
        self.run_cli('thread', 'option', '1', 'Use JSON', '--recommended')
        self.run_cli('thread', 'option', '1', 'Use SQLite')
        self.assertEqual(self.run_cli('thread', 'choose', '1', 'a', cwd=repo).stdout.count('\n'), 1)
        self.assertFalse((repo / '.decisions').exists())
        self.configure(enabled=True, decisions=True)
        self.run_cli('thread', 'reopen', '1')
        self.run_cli('thread', 'option', '1', 'Use TOML')
        self.assertIn('Not recorded: decisions is on, but this directory is not in a git repository',
                      self.run_cli('thread', 'choose', '1', 'c').stdout)
        self.run_cli('thread', 'reopen', '1')
        self.run_cli('thread', 'option', '1', 'Use YAML')
        output = self.run_cli('thread', 'choose', '1', 'd', cwd=repo).stdout
        [path] = (repo / '.decisions').glob('*/a/001-storage-json-or-sqlite.md')
        self.assertIn(f'Recorded: .decisions/{path.parts[-3]}/a/001-storage-json-or-sqlite.md', output)
        self.assertEqual(path.read_text(), (
            f'---\nref: {path.parts[-3]}/a/001\n---\n\n# Storage: JSON or SQLite?\n\n'
            'a: Use YAML\nalt: (recommended) Use JSON\nalt: Use SQLite\nalt: Use TOML\n\nSQLite needs a migration.\n'))
        path.write_text(path.read_text().replace('---\n\n', 'issue-key: o/r#1\n---\n\n', 1))
        self.run_cli('thread', 'reopen', '1')
        self.run_cli('thread', 'update', '1', '--title', 'Storage')
        self.run_cli('thread', 'option', '1', 'Use CSV')
        self.run_cli('thread', 'choose', '1', 'e', cwd=repo)
        [path] = (repo / '.decisions').glob('*/a/001-*.md')
        self.assertEqual(path.name, '001-storage.md')
        self.assertTrue(path.read_text().startswith(f'---\nref: {path.parts[-3]}/a/001\nissue-key: o/r#1\n---\n'))
        self.configure(text='decisions = 1\n')
        self.run_cli('thread', 'open', 'Retries')
        self.run_cli('thread', 'option', '2', 'Three attempts')
        self.assertIn('Not recorded: cannot read', self.run_cli('thread', 'choose', '2', 'a', cwd=repo).stdout)
        self.assertEqual(self.state()['threads']['2']['status'], 'closed')

    def fake_task(self, code=0, stdout='{"issue": "gh://o/r#7", "url": "https://github.com/o/r/issues/7"}', stderr=''):
        """Put a fake tasks plugin on PATH. It logs its arguments and the body file, then answers as told.
        Its manifest keeps an installed tasks plugin from running in its place."""
        manifest = Path(self.tmp.name) / '.claude-plugin' / 'plugin.json'
        manifest.parent.mkdir(exist_ok=True)
        manifest.write_text('{"name": "tasks"}')
        bin_dir = Path(self.tmp.name) / 'bin'
        bin_dir.mkdir(exist_ok=True)
        self.task_log = Path(self.tmp.name) / 'task.jsonl'
        script = bin_dir / 'task'
        script.write_text(
            f'#!{sys.executable}\nimport json, sys\nfrom pathlib import Path\nargs = sys.argv[1:]\n'
            f'body = Path(args[args.index("--body-file") + 1]).read_text()\n'
            f'open({str(self.task_log)!r}, "a").write(json.dumps({{"args": args, "body": body}}) + "\\n")\n'
            f'sys.stdout.write({stdout!r})\nsys.stderr.write({stderr!r})\nsys.exit({code})\n')
        script.chmod(0o755)
        self.env['PATH'] = f'{bin_dir}{os.pathsep}{os.environ["PATH"]}'

    def task_calls(self):
        return [json.loads(line) for line in self.task_log.read_text().splitlines()] if self.task_log.exists() else []

    def test_thread_parent_records_the_issue_the_session_works_on(self):
        self.assertEqual(self.run_cli('thread', 'parent').stdout, 'Parent: none\n')
        self.assertEqual(self.run_cli('thread', 'parent', 'gh://o/r#3').stdout, 'Parent: gh://o/r#3\n')
        self.assertEqual(self.run_cli('thread', 'parent').stdout, 'Parent: gh://o/r#3\n')
        self.assertIn('gh://owner/repo#12', self.run_cli('thread', 'parent', 'o/r#3', ok=False).stderr)
        self.run_cli('thread', 'open', 'Kept')
        self.assertEqual(self.state()['task'], 'gh://o/r#3')

    def decide(self, *choose, stdin=None):
        self.run_cli('thread', 'open', 'Storage: JSON or SQLite?', '--body', 'SQLite needs a migration.')
        self.run_cli('thread', 'option', '1', 'Use JSON', '--recommended')
        self.run_cli('thread', 'option', '1', 'Use SQLite')
        return self.run_cli('thread', 'choose', '1', *choose, stdin=stdin).stdout

    def test_a_chosen_thread_is_filed_closed_and_private_under_the_parent(self):
        self.configure(enabled=True, decisions=True, decisions_to='tracker')
        self.assertIn('thread parent ISSUE', self.run_cli('render').stdout)
        self.fake_task(stdout='{"issue": "gh://o/r#7", "url": "u", "parent": "gh://o/r#3"}')
        self.run_cli('thread', 'parent', 'gh://o/r#3')
        self.assertIn('Recorded: gh://o/r#7\n', self.decide('b', '--why', stdin='Two writers.\n'))
        [call] = self.task_calls()
        self.assertEqual(call['args'][3:5], ['--title', 'decision: Storage: JSON or SQLite?'])
        self.assertEqual(call['args'][7:], ['--closed', '--private', '--parent', 'gh://o/r#3'])
        self.assertEqual(call['body'], (
            'a: Use SQLite\nwhy: Two writers.\nalt: (recommended) Use JSON\n\nSQLite needs a migration.\n\n'
            'From dialogue session a, thread 1.\n'))
        self.assertFalse((self.work / '.decisions').exists())
        self.fake_task(stdout='{"issue": "gh://o/r#8", "url": "u", "parent": null}')
        self.run_cli('thread', 'reopen', '1')
        self.run_cli('thread', 'option', '1', 'Use TOML')
        self.assertIn('Recorded: gh://o/r#8, filed alone because gh://o/r#3 is not in that tracker',
                      self.run_cli('thread', 'choose', '1', 'c').stdout)
        self.assertIn('\n\nReplaces: gh://o/r#7\n\n', self.task_calls()[-1]['body'])

    def test_a_decision_that_is_not_filed_says_so_and_the_choice_stands(self):
        self.configure(enabled=True, decisions=True, decisions_to='tracker')
        self.fake_task(code=2, stderr='task: --private files nothing: gh://o/r is public\n')
        output = self.decide('a')
        self.assertIn('Not recorded: task create failed: task: --private files nothing: gh://o/r is public', output)
        self.assertNotIn('--parent', self.task_calls()[0]['args'])
        self.assertEqual(self.state()['threads']['1']['status'], 'closed')
        self.assertNotIn('decision', self.state()['threads']['1'])

    def test_a_decision_that_only_another_tracker_can_hold_is_not_filed_there(self):
        self.configure(enabled=True, decisions=True, decisions_to='tracker')
        self.fake_task(code=3, stdout=json.dumps({'approval': {
            'tracker': 'gh://me/notes', 'visibility': 'private', 'title': 't',
            'instead_of': {'tracker': 'gh://o/r', 'visibility': 'public'}}}))
        output = self.decide('a')
        self.assertIn('Not recorded: gh://o/r is public, and gh://me/notes is not approved in its place', output)
        self.assertNotIn('no tracker is approved', output)
        self.assertEqual(len(self.task_calls()), 1)
        self.assertNotIn('--yes', self.task_calls()[0]['args'])
        self.assertEqual(self.state()['threads']['1']['status'], 'closed')

    def waiting(self, tracker, visibility='public'):
        """A fake task that waits for approval until it gets --yes."""
        self.fake_task(code=3, stdout=json.dumps({'approval': {
            'tracker': tracker, 'visibility': visibility, 'title': 't'}}))
        script = Path(self.tmp.name) / 'bin' / 'task'
        script.write_text(script.read_text().replace(
            'sys.stdout.write(', 'if "--yes" in args:\n    print(json.dumps({"issue": "' + tracker + '#7", "parent": "p"}))\n    sys.exit(0)\n'
            'sys.stdout.write(', 1))

    def test_a_decision_for_the_projects_own_repository_waits_too(self):
        subprocess.run(['git', 'init', '-q', str(self.work)], check=True)
        subprocess.run(['git', '-C', str(self.work), 'remote', 'add', 'origin', 'git@github.com:o/r.git'], check=True)
        self.configure(enabled=True, decisions=True, decisions_to='tracker', tracker='o/r')
        self.waiting('gh://o/r')
        self.assertIn('Create task in o/r? yes/no', self.decide('a'))
        self.assertEqual([call['args'][7:] for call in self.task_calls()], [['--closed', '--to', 'gh://o/r']])

    def test_a_decision_for_a_tracker_that_is_not_trusted_waits_for_a_yes(self):
        self.configure(enabled=True, decisions=True, decisions_to='tracker', tracker='me/notes')
        self.waiting('gh://me/notes')
        self.run_cli('thread', 'parent', 'gh://me/notes#123')
        output = self.decide('a')
        self.assertIn('Create task in me/notes#123? yes/no', output)
        self.assertIn('me/notes is public', output)
        self.assertIn('To skip this confirmation, add "me/notes" to trusted_repos in ~/.dialogue.toml', output)
        self.assertIn('thread record 1 --yes', output)
        self.assertEqual(len(self.task_calls()), 1)
        self.assertEqual(self.state()['threads']['1']['status'], 'closed')
        self.assertIn('Create task in', self.run_cli('thread', 'record', '1').stdout)
        self.assertEqual(self.run_cli('thread', 'record', '1', '--yes').stdout, 'Recorded: gh://me/notes#7\n')
        self.assertIn('nothing to record', self.run_cli('thread', 'record', '1', '--yes', ok=False).stderr)

    def test_a_trusted_tracker_is_filed_in_without_a_question(self):
        self.configure(enabled=True, decisions=True, decisions_to='tracker', tracker='Me/Notes')
        self.configure(self.home, trusted_repos=['me/notes'])
        self.waiting('gh://Me/Notes')
        self.assertIn('Recorded: gh://Me/Notes#7', self.decide('a'))
        self.assertEqual(len(self.task_calls()), 1)

    def test_a_repository_file_cannot_trust_a_tracker_or_name_a_bad_one(self):
        for keys, error in (({'trusted_repos': ['me/notes']}, 'only ~/.dialogue.toml'),
                            ({'tracker': 'notes'}, 'tracker must'), ({'tracker': 'gh://a/b/c'}, 'tracker must'),
                            ({'tracker': 7}, 'tracker must'), ({'tracker': 'https://x.y/z'}, 'tracker must')):
            with self.subTest(keys=keys):
                self.configure(enabled=True, **keys)
                self.assertIn(error, self.run_cli('render').stdout)
        self.configure()
        self.configure(self.home, trusted_repos='me/notes')
        self.assertIn('trusted_repos must', self.run_cli('render').stdout)

    def test_a_thread_filed_as_a_task_asks_the_same_question(self):
        self.configure(enabled=True, tracker='glab://g/s/p')
        self.waiting('glab://g/s/p', visibility=None)
        self.run_cli('thread', 'open', 'Storage')
        asked = self.run_cli('thread', 'task', '1', ok=False).stderr
        self.assertIn('Create task in glab://g/s/p? yes/no', asked)
        self.assertIn('visibility is unknown', asked)
        self.assertEqual(self.run_cli('thread', 'task', '1', '--yes').stdout, 'Filed: glab://g/s/p#7\n')

    def test_a_thread_is_filed_as_a_task_and_stays_open(self):
        self.fake_task()
        self.run_cli('thread', 'open', 'Storage: JSON or SQLite?', '--body', 'SQLite needs a migration.',
                     '--context', 'lib/store.py')
        self.run_cli('thread', 'option', '1', 'Use JSON', '--recommended')
        self.run_cli('thread', 'option', '1', 'Use SQLite')
        self.run_cli('thread', 'option', '1', 'Use TOML')
        self.run_cli('thread', 'reject', '1', 'c')
        self.assertEqual(self.run_cli('thread', 'task', '1').stdout, 'Filed: gh://o/r#7\n')
        [call] = self.task_calls()
        self.assertEqual(call['args'][:5], ['create', '--repo', str(self.work.resolve()), '--title',
                                            'Storage: JSON or SQLite?'])
        self.assertEqual(call['body'], (
            'SQLite needs a migration.\n\nContext: lib/store.py\n\nOptions:\n\n'
            '- a/ (recommended) Use JSON\n- b/ Use SQLite\n\nFrom dialogue session a, thread 1.\n'))
        self.assertEqual((self.state()['threads']['1']['status'], self.state()['threads']['1']['issue']),
                         ('open', 'gh://o/r#7'))
        for args in (('thread', 'show', '1'), ('thread', 'list'), ('thread', 'export')):
            self.assertIn('### 1/ Storage: JSON or SQLite?\n\nIssue: gh://o/r#7', self.run_cli(*args).stdout)
        again = self.run_cli('thread', 'task', '1', ok=False)
        self.assertIn('already filed as gh://o/r#7', again.stderr)
        self.assertEqual(len(self.task_calls()), 1)

    def test_a_thread_filed_with_a_letter_records_the_choice_and_the_issue_key(self):
        self.fake_task()
        repo = self.work / 'repo'
        repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        self.configure(enabled=True, decisions=True)
        self.run_cli('thread', 'open', 'Storage')
        self.run_cli('thread', 'option', '1', 'Use JSON')
        self.run_cli('thread', 'option', '1', 'Use SQLite')
        output = self.run_cli('thread', 'task', '1', 'b', cwd=repo).stdout
        self.assertTrue(output.startswith('Filed: gh://o/r#7\nClosed: 1/'), output)
        self.assertIn('Chosen: b/ Use SQLite\n\nFrom dialogue session a, thread 1.\n', self.task_calls()[0]['body'])
        thread = self.state()['threads']['1']
        self.assertEqual((thread['status'], thread['options']['b']['status']), ('closed', 'chosen'))
        [path] = (repo / '.decisions').glob('*/a/001-storage.md')
        self.assertTrue(path.read_text().startswith(f'---\nref: {path.parts[-3]}/a/001\nissue-key: gh://o/r#7\n---\n'))
        path.write_text(path.read_text().replace('issue-key: gh://o/r#7', 'issue-key: old\nowner: me'))
        self.run_cli('thread', 'reopen', '1')
        self.run_cli('thread', 'option', '1', 'Use TOML')
        self.run_cli('thread', 'choose', '1', 'c', cwd=repo)
        self.assertTrue(path.read_text().startswith(
            f'---\nref: {path.parts[-3]}/a/001\nissue-key: gh://o/r#7\nowner: me\n---\n'))

    def test_another_program_named_task_earlier_on_path_is_passed_over(self):
        self.fake_task()
        other = Path(self.tmp.name) / 'other' / 'bin'
        other.mkdir(parents=True)
        (other / 'task').write_text(f'#!{sys.executable}\nimport sys\nsys.exit("unknown flag: --repo")\n')
        (other / 'task').chmod(0o755)
        self.env['PATH'] = f'{other}{os.pathsep}{self.env["PATH"]}'
        self.run_cli('thread', 'open', 'Storage')
        self.assertEqual(self.run_cli('thread', 'task', '1').stdout, 'Filed: gh://o/r#7\n')

    def test_a_task_that_is_not_filed_saves_nothing_and_records_no_choice(self):
        self.run_cli('thread', 'open', 'Storage')
        self.run_cli('thread', 'option', '1', 'Use JSON')
        before = self.session_path().read_bytes()
        self.fake_task(code=3, stdout='{"allow": {"path": "/x", "tracker": null, "visibility": null}}')
        waiting = self.run_cli('thread', 'task', '1', 'a', ok=False)
        self.assertIn('{"allow": {"path": "/x"', waiting.stderr)
        self.assertIn('/tasks:task', waiting.stderr)
        self.fake_task(code=2, stderr='task: gh is not installed or not on PATH\n')
        self.assertIn('gh is not installed', self.run_cli('thread', 'task', '1', ok=False).stderr)
        self.fake_task(code=0, stdout='not json')
        self.assertIn('did not print an issue', self.run_cli('thread', 'task', '1', ok=False).stderr)
        self.assertEqual(len(self.task_calls()), 3)
        self.assertIn('option is not live', self.run_cli('thread', 'task', '1', 'z', ok=False).stderr)
        self.env['PATH'] = str(Path(self.tmp.name) / 'empty')
        self.assertIn('tasks@mihaibojin', self.run_cli('thread', 'task', '1', ok=False).stderr)
        self.assertEqual(len(self.task_calls()), 3)
        self.assertEqual(self.session_path().read_bytes(), before)
        self.env['PATH'] = os.environ['PATH']
        self.run_cli('thread', 'close', '1')
        self.assertIn('thread must be open', self.run_cli('thread', 'task', '1', ok=False).stderr)

    def test_a_saved_issue_that_is_not_an_issue_uri_is_corruption(self):
        self.run_cli('thread', 'open', 'Storage')
        state = self.state()
        state['threads']['1']['issue'] = 'https://example.com/1'
        self.session_path().write_text(json.dumps(state))
        self.assertIn('invalid thread issue', self.run_cli('thread', 'list', ok=False).stderr)

    def test_a_reason_given_with_the_choice_is_recorded_and_replaced_on_a_second_choice(self):
        repo = self.work / 'repo'
        repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        self.configure(enabled=True, decisions=True)
        self.run_cli('thread', 'open', 'Which storage engine?', '--body', 'JSON is the smaller change.')
        self.run_cli('thread', 'option', '1', 'Use JSON', '--recommended')
        self.run_cli('thread', 'option', '1', 'Use SQLite')
        self.run_cli('thread', 'choose', '1', 'b', '--why', cwd=repo, stdin=' Two processes write at once. \n')
        [path] = (repo / '.decisions').glob('*/a/001-*.md')
        self.assertEqual(path.read_text(), (
            f'---\nref: {path.parts[-3]}/a/001\n---\n\n# Which storage engine?\n\n'
            'a: Use SQLite\nwhy: Two processes write at once.\nalt: (recommended) Use JSON\n\nJSON is the smaller change.\n'))
        self.assertIn('Outcome: chose 1b/ Use SQLite\nWhy: Two processes write at once.\n', self.run_cli('thread', 'show', '1').stdout)
        self.assertIn('Why: Two processes write at once.', self.run_cli('thread', 'export').stdout)
        context = self.hook_context({'session_id': 'a', 'source': 'resume'})
        self.assertIn('- 1/ Which storage engine?: chose 1b/ Use SQLite', context)
        self.assertNotIn('Two processes', context)
        self.run_cli('thread', 'reopen', '1')
        self.run_cli('thread', 'option', '1', 'Use TOML')
        self.assertIn('dialogue: why must be a single line',
                      self.run_cli('thread', 'choose', '1', 'c', '--why', cwd=repo, ok=False, stdin='one\ntwo').stderr)
        self.assertIn('dialogue: --why read no reason from stdin',
                      self.run_cli('thread', 'choose', '1', 'c', '--why', cwd=repo, ok=False, stdin=' \n').stderr)
        self.assertEqual(self.state()['threads']['1']['status'], 'open')
        self.run_cli('thread', 'choose', '1', 'c', cwd=repo)
        self.assertNotIn('why:', path.read_text())
        self.assertNotIn('Why:', self.run_cli('thread', 'show', '1').stdout)

    def test_a_reason_on_stdin_reaches_the_record_as_typed(self):
        # In an argument, a shell would turn $HOME into a path and break on the quote.
        self.run_cli('thread', 'open', 'Paths')
        self.run_cli('thread', 'option', '1', 'Relative')
        self.run_cli('thread', 'choose', '1', 'a', '--why', stdin="don't use $HOME or `pwd` 7b\n")
        self.assertIn("Why: don't use $HOME or `pwd` 7b", self.run_cli('thread', 'show', '1').stdout)

    def test_a_resumed_session_sees_the_last_settled_decisions(self):
        self.run_cli('thread', 'open', 'Duplicates')
        self.run_cli('thread', 'open', 'Blank rows')
        self.run_cli('thread', 'option', '1', 'Keep the first', '--recommended')
        self.run_cli('thread', 'choose', '1', 'a')
        self.assertIn('Outcome: chose 1a/ Keep the first', self.run_cli('thread', 'show', '1').stdout)
        self.assertNotIn('Outcome', self.run_cli('thread', 'show', '2').stdout)
        context = self.hook_context({'session_id': 'a', 'source': 'resume'})
        self.assertIn('- 1/ Duplicates: chose 1a/ Keep the first', context)
        for number in range(3, 14):
            self.run_cli('thread', 'open', f'Topic {number}')
            self.run_cli('thread', 'close', str(number))
        context = self.hook_context({'session_id': 'a', 'source': 'compact'})
        self.assertIn('- 13/ Topic 13: no option chosen', context)
        self.assertIn('- 4/ Topic 4', context)
        self.assertNotIn('- 3/ Topic 3', context)
        self.assertNotIn('- 1/ Duplicates', context)

    def test_each_hook_part_fits_the_inline_limit_and_risk_levels_print_once(self):
        # Claude Code puts a hook's context into the conversation only up to 10,000 characters.
        self.configure(enabled=True, comms='pyramid', style='ste', signals='full')
        for args in (('hook',), ('hook', '--part', 'threads')):
            output = self.run_cli(*args, payload={'session_id': 'a', 'source': 'startup'}).stdout
            context = json.loads(output)['hookSpecificOutput']['additionalContext']
            self.assertLessEqual(len(context), 10_000)
        rendered = self.run_cli('render').stdout
        self.assertEqual(rendered.count('Irreversible harm is possible'), 1)
        self.assertNotIn('Effective settings', rendered)

    def test_thread_ids_and_options_are_never_reused(self):
        self.run_cli('thread', 'open', 'One')
        self.run_cli('thread', 'option', '1', 'Python')
        self.run_cli('thread', 'option', '1', 'Bash')
        self.run_cli('thread', 'reject', '1', 'a')
        self.run_cli('thread', 'option', '1', 'Node')
        result = self.run_cli('thread', 'show', '1').stdout
        self.assertNotIn('1a/', result)
        self.assertIn('1c/', result)
        self.run_cli('thread', 'choose', '1', 'b')
        self.assertEqual(self.state()['threads']['1']['status'], 'closed')
        self.run_cli('thread', 'reopen', '1')
        self.assertNotIn('1b/', self.run_cli('thread', 'show', '1').stdout)
        self.run_cli('thread', 'open', 'Two')
        self.assertIn('2', self.state()['threads'])
        self.run_cli('thread', 'open', 'Child', '--parent', '1', ok=False)

    def test_recommended_option_comes_first_and_is_marked(self):
        self.run_cli('thread', 'open', 'Refuse nested names', '--body', 'Both commands fail the same way.')
        self.run_cli('thread', 'option', '1', 'Refuse in all three commands', '--recommended')
        result = self.run_cli('thread', 'option', '1', "Leave git's error").stdout
        self.assertIn('1a/ (recommended) Refuse in all three commands\n1b/ Leave git\'s error\n\nBoth commands', result)

    def test_a_later_recommended_option_prints_first_then_the_options_after_it(self):
        self.run_cli('thread', 'open', 'Pick a cache')
        for text in ('A dict', 'A file'):
            self.run_cli('thread', 'option', '1', text)
        self.run_cli('thread', 'option', '1', 'Redis', '--recommended')
        shown = self.run_cli('thread', 'option', '1', 'Memcached').stdout
        self.assertIn('1c/ (recommended) Redis\n1d/ Memcached\n1a/ A dict\n1b/ A file\n', shown)

    def test_a_new_recommendation_replaces_the_earlier_one(self):
        self.run_cli('thread', 'open', 'Pick a cache')
        self.run_cli('thread', 'option', '1', 'A dict', '--recommended')
        shown = self.run_cli('thread', 'option', '1', 'Redis', '--recommended').stdout
        self.assertIn('1b/ (recommended) Redis\n1a/ A dict\n', shown)
        self.assertFalse(self.state()['threads']['1']['options']['a']['recommended'])

    def test_plain_list_shows_context_and_live_options_without_the_body(self):
        self.run_cli('thread', 'open', 'Pick a cache', '--body', 'Redis survives a restart.', '--context', 'app/http.py')
        self.run_cli('thread', 'option', '1', 'Redis', '--recommended')
        self.run_cli('thread', 'option', '1', 'A dict')
        self.run_cli('thread', 'reject', '1', 'b')
        listed = self.run_cli('thread', 'list').stdout
        self.assertEqual(listed, '---\n\n### 1/ Pick a cache\n\nContext: app/http.py\n\n1a/ (recommended) Redis\n')
        self.assertIn('Redis survives a restart.', self.run_cli('thread', 'list', '--details').stdout)

    def test_related_thread_lists_after_the_thread_it_relates_to(self):
        self.run_cli('thread', 'open', 'abc')
        self.run_cli('thread', 'open', 'def')
        shown = self.run_cli('thread', 'open', 'xyz', '--related', '1').stdout
        self.assertIn('### 3/ xyz\n\nRelated: 1/', shown)
        listed = self.run_cli('thread', 'list').stdout
        self.assertLess(listed.index('### 1/'), listed.index('### 3/'))
        self.assertLess(listed.index('### 3/'), listed.index('### 2/'))
        self.run_cli('thread', 'close', '1')
        self.assertEqual(self.state()['threads']['3']['status'], 'open')
        self.run_cli('thread', 'open', 'nothing', '--related', '9', ok=False)

    def test_focus_compact_and_audit_preserve_hidden_threads(self):
        self.run_cli('thread', 'open', 'First')
        self.run_cli('thread', 'open', 'Second')
        rendered = self.run_cli('render').stdout
        self.assertIn('First', rendered)
        self.assertNotIn('### 2/ Second', rendered)
        self.assertIn('1 other open thread. Type `=/` to go through them one at a time or `=//` to see them all.', rendered)
        self.assertIn('`=/` goes through the open threads one at a time', rendered)
        self.assertIn('`### DECISIONS`', rendered)
        self.assertIn('Second', self.run_cli('thread', 'list').stdout)
        self.configure(enabled=True, compact=False)
        self.assertIn('Second', self.run_cli('render').stdout)
        self.run_cli('thread', 'close', '1')
        self.assertEqual(self.state()['active'], '2')

    def test_concurrent_allocations_are_not_lost(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda n: self.run_cli('thread', 'open', f'Issue {n}'), range(12)))
        self.assertEqual(set(self.state()['threads']), {str(n) for n in range(1, 13)})

    def test_packaged_hooks_execute_with_each_client_payload(self):
        for client, filename in (('claude', 'hooks.json'), ('codex', 'codex.json')):
            config = json.loads((ROOT / 'hooks' / filename).read_text())
            commands = [hook['command'] for hook in config['hooks']['SessionStart'][0]['hooks']]
            self.assertEqual(len(commands), 2)
            env = dict(self.env, CLAUDE_PLUGIN_ROOT=str(ROOT), PLUGIN_ROOT=str(ROOT))
            payload = json.dumps({'session_id': 'packaged', 'source': 'startup', 'cwd': str(self.work)})
            contexts = []
            for command in commands:
                result = subprocess.run(['bash', '-c', command], env=env, input=payload,
                                        capture_output=True, text=True, cwd=self.tmp.name)
                self.assertEqual(result.returncode, 0, result.stderr)
                contexts.append(json.loads(result.stdout)['hookSpecificOutput']['additionalContext'])
            self.assertIn(client + ' session packaged', contexts[0])
            self.assertIn('## Thread protocol', contexts[1])
            self.assertNotIn('## Thread protocol', contexts[0])

    def test_rejected_transition_preserves_saved_bytes(self):
        self.run_cli('thread', 'open', 'One')
        self.run_cli('thread', 'option', '1', 'Python')
        self.run_cli('thread', 'reject', '1', 'a')
        saved = self.session_path().read_bytes()
        self.run_cli('thread', 'choose', '1', 'a', ok=False)
        self.assertEqual(self.session_path().read_bytes(), saved)

    def test_threads_and_style_can_be_turned_off_independently(self):
        self.run_cli('thread', 'open', 'Kept')
        self.configure(enabled=True, threads=False)
        out = self.run_cli('render').stdout
        self.assertNotIn('### 1/ Kept', out)
        self.assertIn('Thread tracking is off', out)
        self.assertIn('## Communication profile: pyramid', out)
        self.configure(enabled=True, comms='plain')
        out = self.run_cli('render').stdout
        self.assertIn('### 1/ Kept', out)
        self.assertNotIn('## Communication profile: pyramid', out)

    def test_each_profile_renders_its_guidelines(self):
        self.configure(enabled=True, comms='direct')
        self.assertIn('## Communication profile: direct', self.run_cli('render').stdout)
        self.assertIn('No routine narration', self.run_cli('render').stdout)
        self.configure(enabled=True)
        rendered = self.run_cli('render').stdout
        for text in ('- Verdict first: For implementation questions',
                     '- One recommendation:', '- Tables for comparisons:', '- No preamble or recap:',
                     '- Plain punctuation: No em-dashes', '- Clear pronouns:'):
            self.assertIn(text, rendered)
        self.assertNotIn('Short routine replies', rendered)
        profiles = json.loads((ROOT / 'policy' / 'profiles.json').read_text())
        self.assertFalse(any('instruction' in profile for profile in profiles.values()))
        self.configure(enabled=True, comms='efficient')
        self.assertIn('- Short routine replies: Routine replies take one to three sentences.',
                      self.run_cli('render').stdout)

    def test_risk_levels_come_from_one_definition(self):
        self.assertNotIn('Risk levels:', self.run_cli('render').stdout)
        signals = json.loads((ROOT / 'policy' / 'signals.json').read_text())
        meanings = {item['id']: item['meaning'] for item in signals['intents']}
        self.assertNotIn('RISK', meanings)
        levels = '\n'.join(['Risk levels:', f"- WARNING: {meanings['WARNING']}", f"- CAUTION: {meanings['CAUTION']}"])
        self.configure(enabled=True, style='ste')
        self.assertIn(levels, self.run_cli('render').stdout)
        self.configure(enabled=True, signals='intent')
        rendered = self.run_cli('render').stdout
        self.assertIn(f"- CAUTION: {meanings['CAUTION']}", rendered)
        self.assertNotIn('- RISK:', rendered)

    def test_language_and_signals(self):
        self.configure(enabled=True, style='ste', signals='full')
        rendered = self.run_cli('render').stdout
        self.assertIn('Language standard: ste-inspired', rendered)
        self.assertIn('ACK:', rendered)
        self.configure(enabled=True)
        self.assertNotIn('ACK:', self.run_cli('render').stdout)
        self.assertNotIn('Situational', self.run_cli('render').stdout)

    def test_guideline_overrides_apply_over_the_profile_and_style(self):
        self.configure(enabled=True, comms='plain', guidelines={'bluf': True})
        self.assertIn('BLUF', self.run_cli('render').stdout)
        self.configure(enabled=True, style='ste')
        self.assertIn('- Short sentences:', self.run_cli('render').stdout)
        self.configure(enabled=True, style='ste', guidelines={'short_sentences': False})
        rendered = self.run_cli('render').stdout
        self.assertIn('## Language standard: ste-inspired', rendered)
        self.assertNotIn('- Short sentences:', rendered)

    def test_a_session_saved_with_settings_still_loads(self):
        self.session_path().parent.mkdir(parents=True)
        self.session_path().write_text(json.dumps({
            'version': 1, 'client': 'codex', 'session': 'a', 'active': None, 'threads': {},
            'settings': {'enabled': True, 'communication_profile': 'direct'}}))
        self.assertIn('### 1/ Old session', self.run_cli('thread', 'open', 'Old session').stdout)
        self.assertNotIn('settings', self.state())

    def test_null_records_are_corruption_not_missing_files(self):
        self.run_cli('thread', 'open', 'Keep the ID')
        self.session_path().write_text('null')
        self.run_cli('hook', '--part', 'threads', payload={'session_id': 'a', 'source': 'resume'}, ok=False)
        self.assertEqual(self.session_path().read_text(), 'null')

    def test_sparse_thread_record_cannot_reuse_a_closed_id(self):
        self.run_cli('thread', 'open', 'One')
        self.run_cli('thread', 'close', '1')
        self.run_cli('thread', 'open', 'Two')
        data = self.state()
        del data['threads']['1']
        self.session_path().write_text(json.dumps(data))
        saved = self.session_path().read_bytes()
        self.run_cli('thread', 'open', 'Must not reuse one', ok=False)
        self.assertEqual(self.session_path().read_bytes(), saved)

    def test_sparse_option_record_cannot_reuse_a_spent_letter(self):
        self.run_cli('thread', 'open', 'One')
        self.run_cli('thread', 'option', '1', 'First')
        self.run_cli('thread', 'option', '1', 'Second')
        self.run_cli('thread', 'reject', '1', 'b')
        data = self.state()
        del data['threads']['1']['options']['a']
        self.session_path().write_text(json.dumps(data))
        saved = self.session_path().read_bytes()
        self.run_cli('thread', 'option', '1', 'Must not overwrite b', ok=False)
        self.assertEqual(self.session_path().read_bytes(), saved)

    def test_corrupt_state_is_not_reset(self):
        self.run_cli('thread', 'open', 'One')
        self.session_path().write_text('{broken')
        self.run_cli('thread', 'open', 'Two', ok=False)
        self.assertEqual(self.session_path().read_text(), '{broken')

    def test_unsafe_session_ids_do_not_write(self):
        self.run_cli('thread', 'open', 'Escape', session='../escape', ok=False)
        self.assertFalse(self.root.exists())


if __name__ == '__main__':
    unittest.main()
