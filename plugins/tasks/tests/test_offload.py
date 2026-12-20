"""Offload and pickup against a real Git repository, a bare remote that stands in for github.com, and the fake
forges."""

import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

from test_cli import CliCase, NOTES_URL
from test_checkpoint_pulls import github

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
import scan  # noqa: E402

# Built here, so that the published tree holds no text shaped like a token.
TOKEN = 'gh' + 'p_' + 'a1' * 18
RULE = '-----------'


class ScanTest(unittest.TestCase):
    def test_tokens_paths_and_private_addresses_are_found_with_the_match_masked(self):
        text = f'token {TOKEN}\nlog in /home/someone/work\nssh 192.168.1.20\nplain line\n'
        found = scan.findings(text, home='/nowhere/me')
        self.assertEqual([(row['line'], row['reason']) for row in found],
                         [(1, 'a GitHub token'), (2, 'a home directory path'), (3, 'a private IP address')])
        self.assertNotIn(TOKEN, json.dumps(found))
        self.assertEqual(found[0]['text'], 'token ***')

    def test_every_match_on_a_line_is_masked(self):
        key = 'AKIA' + 'Q' * 16
        found = scan.findings(f'export A={TOKEN} B={key} C=/home/someone/x', home='/nowhere/me')
        self.assertEqual(found, [{'line': 1, 'reason': 'a GitHub token', 'text': 'export A=*** B=*** C=***/x'}])

    def test_the_home_directory_counts_wherever_it_is(self):
        found = scan.findings('cd /srv/me/src', home='/srv/me')
        self.assertEqual([row['reason'] for row in found], ['your home directory'])

    def test_clean_text_has_no_findings(self):
        self.assertEqual(scan.findings('Fix the login timeout in `src/login.py`; see o/r#12.\n', home='/nowhere/me'),
                         [])


class OffloadCase(CliCase):
    def setUp(self):
        super().setUp()
        self.remote = self.tmp / 'remote.git'
        subprocess.run(['git', 'init', '-q', '--bare', str(self.remote)], check=True)
        self.git('symbolic-ref', 'HEAD', 'refs/heads/main')
        self.git('commit', '--allow-empty', '-qm', 'initial')
        self.git('remote', 'add', 'origin', 'https://github.com/o/r.git')
        self.reach(True)
        self.git('push', '-q', '--set-upstream', 'origin', 'main')
        self.git('remote', 'set-head', 'origin', 'main')
        self.allow('gh://me/notes')
        self.reply(**{'gh api repos/o/r/pulls?state=open&per_page=100': {'stdout': '[]'}})
        self.text = self.tmp / 'offload.md'
        self.text.write_text('## Goal\n\nFinish the login fix.\n', encoding='utf-8')

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.repo), '-c', 'user.name=Offload Test',
                               '-c', 'user.email=test@example.com', '-c', 'commit.gpgsign=false',
                               '-c', 'core.hooksPath=/dev/null', *args],
                              capture_output=True, text=True, check=True).stdout

    def reach(self, on):
        """Point https://github.com/o/r.git at the bare repository, or let the fake forge answer for it."""
        if on:
            self.git('config', f'url.{self.remote}.insteadOf', 'https://github.com/o/r.git')
        else:
            self.git('config', '--unset', f'url.{self.remote}.insteadOf')

    def branch(self, name, start='main', push=True):
        self.git('switch', '-qc', name, start)
        self.git('commit', '--allow-empty', '-qm', f'work on {name}')
        if push:
            self.git('push', '-q', '--set-upstream', 'origin', name)
        return self.git('rev-parse', 'HEAD').strip()

    def offload(self, *extra, title='Finish the login fix'):
        return self.task('offload', '--repo', str(self.repo), '--title', title, '--body-file', str(self.text),
                         '--session', 'claude session one', *extra)

    def filed(self):
        """The body of the one issue filed so far, served back as gh://me/notes#12."""
        bodies = [found[2] for found in self.calls('issue', 'create')]
        self.assertEqual(len(bodies), 1)
        self.reply(**{'gh issue view me/notes#12': {'stdout': json.dumps(
            {'title': 'Finish the login fix', 'body': bodies[0], 'state': 'OPEN', 'comments': []})}})
        return bodies[0]

    def pickup(self, *extra, issue='gh://me/notes#12'):
        return self.task('pickup', '--repo', str(self.repo), issue, '--session', 'codex session two', *extra)

    def comments(self):
        return [found[2] for found in self.calls('issue', 'comment')]


class OffloadTest(OffloadCase):
    def test_an_unpushed_branch_stops_the_offload_and_files_nothing(self):
        self.branch('feature', push=False)
        code, out, err = self.offload()
        self.assertEqual((code, out), (2, None))
        self.assertIn('push these branches first', err)
        self.assertIn('feature', err)
        self.assertEqual(self.calls('issue', 'create'), [])

    def test_a_private_offload_files_the_branches_and_the_record_but_not_the_default_branch(self):
        sha = self.branch('feature')
        code, out, err = self.offload('--branch', 'main')
        self.assertEqual((code, out), (0, {'issue': 'gh://me/notes#12', 'url': NOTES_URL}), err)
        body = self.filed()
        self.assertTrue(body.startswith('## Goal\n\nFinish the login fix.\n\n'))
        self.assertIn(f'## Branches without a pull request\n\n- `feature` in o/r at `{sha[:12]}`\n', body)
        self.assertIn('\n\nOffloaded-from: claude session one\n\n', body)
        record = json.loads(re.search(r'<!-- task-offload\n(.*?)\n-->', body, re.DOTALL)[1])
        self.assertEqual(record, {'version': 1, 'pulls': [],
                                  'branches': [{'name': 'feature', 'repository': 'gh://o/r', 'sha': sha}]})

    def test_a_line_that_must_not_leave_the_machine_stops_the_offload(self):
        self.text.write_text('## Goal\n\nThe timing script is in /Users/someone/scratch.\n', encoding='utf-8')
        code, out, err = self.offload(title=f'Rotate {TOKEN}')
        self.assertEqual(code, 2, err)
        self.assertEqual([(row['in'], row['line'], row['reason']) for row in out['findings']],
                         [('title', 1, 'a GitHub token'), ('body', 3, 'a home directory path')])
        self.assertNotIn(TOKEN, json.dumps(out))
        self.assertEqual(self.calls('issue', 'create'), [])

    def test_a_public_tracker_waits_for_approval_and_shows_the_draft_between_rules(self):
        self.allow('gh://o/r')
        self.branch('feature')
        code, out, err = self.offload()
        self.assertEqual(code, 3, err)
        approval = out['approval']
        self.assertEqual((approval['tracker'], approval['visibility']), ('gh://o/r', 'public'))
        lines = approval['preview'].split('\n')
        self.assertEqual((lines[:3], lines[-2:]), ([RULE, '', '# Finish the login fix'], ['', RULE]))
        draft = Path(approval['file'])
        self.assertIn('Offloaded-from: claude session one', draft.read_text(encoding='utf-8'))
        self.assertIn(draft.read_text(encoding='utf-8').split('\n')[0], lines)
        self.assertEqual(self.calls('issue', 'create'), [])
        self.assertEqual(self.offload('--yes')[1]['issue'], 'gh://o/r#40')
        self.assertEqual(self.calls('issue', 'create')[0][2], draft.read_text(encoding='utf-8'))

    def test_a_long_draft_shows_its_first_lines_and_the_path_of_the_whole_file(self):
        self.allow('gh://x/unknown')  # the host reports no visibility, so it counts as public
        self.text.write_text('Run this:\n\n```shell\n' + ''.join(f'step {number}\n' for number in range(50)) + '```\n',
                             encoding='utf-8')
        code, out, _ = self.offload()
        self.assertEqual(code, 3)
        lines = out['approval']['preview'].split('\n')
        self.assertLessEqual(len(lines), 45)
        self.assertEqual(lines[-6:-4], ['step 24', '```'])  # the cut closes the fence it opened
        self.assertRegex(lines[-3], rf'^\.\.\. \d+ more lines\. The whole draft: {re.escape(out["approval"]["file"])}$')


class PickupTest(OffloadCase):
    def test_nothing_moved_so_pickup_claims_the_issue(self):
        self.branch('feature')
        self.assertEqual(self.offload()[0], 0)
        self.filed()
        code, out, err = self.pickup(issue=NOTES_URL)
        self.assertEqual(code, 0, err)
        self.assertEqual((out['issue'], out['problems']), ('gh://me/notes#12', []))
        self.assertEqual([row['name'] for row in out['branches']], ['feature'])
        self.assertEqual(self.comments(), ['Picked up by codex session two.'])

    def test_a_moved_or_deleted_branch_waits_for_the_user_and_claims_nothing(self):
        before = self.branch('feature')
        self.branch('other')
        self.assertEqual(self.offload('--branch', 'feature')[0], 0)
        self.filed()
        self.git('switch', '-q', 'feature')
        after = self.branch('feature-next', start='feature', push=False)
        self.git('push', '-q', 'origin', 'feature-next:feature')
        self.git('push', '-q', 'origin', '--delete', 'other')
        code, out, _ = self.pickup()
        self.assertEqual(code, 3)
        self.assertEqual(sorted(out['problems']), [f'feature moved from {before[:12]} to {after[:12]} since the offload',
                                                   'other is gone from gh://o/r'])
        self.assertEqual(self.comments(), [])
        self.assertEqual(self.pickup('--yes')[0], 0)
        self.assertEqual(self.comments(), ['Picked up by codex session two.'])

    def test_reviews_are_listed_in_merge_order_and_a_merged_one_waits_for_the_user(self):
        self.branch('bottom')
        self.branch('top', start='bottom')
        self.reach(False)  # checkpoint reads the reviews of github.com/o/r from the fake forge
        bottom, top = github(19, 'bottom'), github(2, 'top', 'bottom')
        self.reply(**{'gh api repos/o/r/pulls?state=open&per_page=100': {'stdout': json.dumps([top, bottom])},
                      'gh api repos/o/r/pulls/19': {'stdout': json.dumps(bottom)},
                      'gh api repos/o/r/pulls/2': {'stdout': json.dumps(top)}})
        self.assertEqual(self.offload('--branch', 'bottom')[0], 0)
        body = self.filed()
        self.assertIn('## Pull requests\n\nMerge them in this order once the owner approves.\n\n'
                      '1. [o/r#19](https://github.com/o/r/pull/19): `bottom` into `main`\n'
                      '2. [o/r#2](https://github.com/o/r/pull/2): `top` into `bottom`\n', body)
        self.assertNotIn('Branches without a pull request', body)
        self.reach(True)
        self.reply(**{'gh api repos/o/r/pulls/19': {'stdout': json.dumps({**bottom, 'state': 'closed',
                                                                          'merged_at': '2026-12-20T10:00:00Z'})}})
        code, out, _ = self.pickup()
        self.assertEqual((code, out['problems']), (3, ['o/r#19 is merged']))

    def test_pickup_reads_only_approved_trackers_and_only_offload_records(self):
        code, _, err = self.pickup(issue='gh://x/elsewhere#1')
        self.assertEqual(code, 2)
        self.assertIn('not approved', err)
        for body in ('Nothing to see.', '<!-- task-offload\n{"version": 1, "branches": [{"name": "-x", '
                     '"repository": "gh://o/r", "sha": "' + 'a' * 40 + '"}], "pulls": []}\n-->'):
            self.reply(**{'gh issue view me/notes#12': {'stdout': json.dumps(
                {'title': 't', 'body': body, 'state': 'OPEN', 'comments': []})}})
            code, _, err = self.pickup()
            self.assertEqual(code, 2, err)
            self.assertIn('task-offload record', err)
        self.assertEqual(self.comments(), [])


class ScanCommandTest(CliCase):
    def test_scan_exits_2_with_the_findings_of_each_file(self):
        dirty, clean = self.tmp / 'timing.py', self.tmp / 'clean.py'
        dirty.write_text(f'print(1)\nTOKEN = "{TOKEN}"\n', encoding='utf-8')
        clean.write_text('print(1)\n', encoding='utf-8')
        code, out, _ = self.task('scan', str(clean), str(dirty))
        self.assertEqual(code, 2)
        self.assertEqual([(row['file'], row['line']) for row in out['findings']], [(str(dirty), 2)])
        self.assertEqual(self.task('scan', str(clean))[:2], (0, {'findings': []}))


if __name__ == '__main__':
    unittest.main()
