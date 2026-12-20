"""The record that an offload issue carries: the branches and reviews it hands over, as their remotes had them.
task offload writes it into the issue body and task pickup reads it back to check that nothing moved."""

import json
from pathlib import Path
import re
from urllib.parse import quote

import checkpoint
import checkpoint_pulls
import trackers

RECORD = re.compile(r'<!-- task-offload\n(.*?)\n-->', re.DOTALL)
RULE = '-----------'
PREVIEW_LINES = 40  # a longer draft shows its first lines and the path of the whole file


def repository(repo, remote):
    """The tracker URI of a remote. The configured URL is the fallback when insteadOf rewrites it to another host."""
    for url in (checkpoint.git(repo, 'remote', 'get-url', '--', remote),
                checkpoint.git(repo, 'config', '--get', f'remote.{remote}.url', ok=(0, 1))):
        try:
            return trackers.from_remote(url.strip())
        except ValueError:
            continue
    return None


def record(repo, snapshot):
    """The selected branches as their remotes have them, and their open reviews in stack order. Run it after the
    pushes: a branch with commits its remote lacks would name a commit that another clone cannot fetch."""
    if snapshot['branches']:
        names = ', '.join(row['name'] for row in snapshot['branches'])
        raise ValueError(f'offload: push these branches first, so the issue names commits another clone can fetch: '
                         f'{names}')
    branches = []
    for name in snapshot['scope']['branches']:
        line = checkpoint.git(repo, 'for-each-ref', '--format=%(upstream)%00%(upstream:remotename)',
                              f'refs/heads/{name}').strip()
        if not line:
            continue  # an unborn branch has no commit to hand over
        upstream, remote = line.split('\0')
        if not upstream.startswith('refs/remotes/'):
            raise ValueError(f'offload: {name} tracks no remote branch; push it with --set-upstream')
        # shortcut: the default branch is known only where refs/remotes/REMOTE/HEAD is set, as a clone sets it;
        # ask the host for it when offloads from checkouts without that ref record their default branch
        default = checkpoint.git(repo, 'symbolic-ref', '-q', f'refs/remotes/{remote}/HEAD', ok=(0, 1)).strip()
        if upstream == default:
            continue  # the default branch moves without this work, so pickup would report every merge
        found = repository(repo, remote)
        if found is None:
            raise ValueError(f'offload: {name} is pushed to {remote}, which is not on github.com or gitlab.com; '
                             'pickup could not check it')
        sha = checkpoint.git(repo, 'rev-parse', '--verify', '--end-of-options', upstream).strip()
        branches.append({'name': name, 'repository': str(found), 'sha': sha})
    pulls = [{key: row[key] for key in ('repository', 'number', 'url', 'base', 'head')} for row in snapshot['pulls']]
    return {'version': 1, 'branches': branches, 'pulls': pulls}


def review(row):
    tracker = trackers.parse(row['repository'])
    return f'{tracker.path}{"#" if tracker.scheme == "gh" else "!"}{row["number"]}'


def render(text, saved, session):
    """The issue body: the session's text, then the sections and the record that code writes."""
    parts = [text.rstrip('\n')]
    if saved['pulls']:
        parts.append('\n'.join(['## Pull requests', '', 'Merge them in this order once the owner approves.', ''] + [
            f'{at}. [{review(row)}]({row["url"]}): `{row["head"]}` into `{row["base"]}`'
            for at, row in enumerate(saved['pulls'], 1)]))
    reviewed = {(row['repository'], row['head']) for row in saved['pulls']}
    alone = [row for row in saved['branches'] if (row['repository'], row['name']) not in reviewed]
    if alone:
        parts.append('\n'.join(['## Branches without a pull request', ''] + [
            f'- `{row["name"]}` in {trackers.parse(row["repository"]).path} at `{row["sha"][:12]}`' for row in alone]))
    parts.append(f'Offloaded-from: {session}')
    # JSON has no > outside its strings, so escaping it there keeps a branch name from closing the comment.
    data = json.dumps(saved).replace('>', '\\u003e')
    parts.append(f'<!-- task-offload\n{data}\n-->')
    return '\n\n'.join(parts) + '\n'


def preview(title, text, path):
    """The draft between rules, cut to its first lines with the path of the whole file when it is long."""
    lines = [f'# {title}', ''] + text.splitlines()
    if len(lines) > PREVIEW_LINES:
        shown = PREVIEW_LINES - 10
        rest = len(lines) - shown
        lines = lines[:shown]
        # shortcut: counts ``` fences only; count ~~~ fences too when a draft uses them
        if sum(line.lstrip().startswith('```') for line in lines) % 2:
            lines.append('```')  # close a fence the cut left open, or the rest of the reply renders as code
        lines += ['', f'... {rest} more lines. The whole draft: {Path(path).resolve()}']
    # Blank lines around the rules keep Markdown from reading the line above a rule as a heading.
    return '\n'.join([RULE, '', *lines, '', RULE])


def valid(saved):
    """Whether a decoded record has the shape that render writes."""
    def strings(row, *keys):
        return isinstance(row, dict) and all(isinstance(row.get(key), str) for key in keys)

    def tracker(value):
        try:
            return bool(trackers.parse(value))
        except ValueError:
            return False

    return (isinstance(saved, dict) and saved.get('version') == 1
            and isinstance(saved.get('branches'), list) and isinstance(saved.get('pulls'), list)
            and all(strings(row, 'name', 'repository', 'sha') and not row['name'].startswith('-')
                    and re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', row['sha']) and tracker(row['repository'])
                    for row in saved['branches'])
            and all(strings(row, 'repository', 'url', 'base', 'head') and type(row.get('number')) is int
                    and row['number'] > 0 and tracker(row['repository'])
                    for row in saved['pulls']))


def parse(body):
    """The record in an issue body. The body is data from a tracker, so its shape is checked before use."""
    found = RECORD.search(body)
    if not found:
        raise ValueError('the issue has no task-offload record; task offload did not file it')
    try:
        saved = json.loads(found[1])
    except ValueError:
        saved = None
    if not valid(saved):
        raise ValueError('the task-offload record in the issue is not one that task offload writes')
    return saved


def remotes(repo):
    """{tracker: remote name} for this checkout's remotes on supported hosts."""
    found = {}
    for name in checkpoint.git(repo, 'remote').split():
        tracker = repository(repo, name)
        if tracker is not None:
            found.setdefault(tracker, name)
    return found


def state(row):
    """open, closed or merged, as the host reports the review now."""
    tracker = trackers.parse(row['repository'])
    if tracker.scheme == 'gh':
        seen = checkpoint_pulls.read(tracker, f'repos/{quote(tracker.path, safe="/")}/pulls/{row["number"]}')
        return 'merged' if seen.get('merged_at') else seen.get('state')
    seen = checkpoint_pulls.read(tracker, f'projects/{quote(tracker.path, safe="")}/merge_requests/{row["number"]}')
    return {'opened': 'open'}.get(seen.get('state'), seen.get('state'))


def check(repo, saved):
    """What differs from the record, one sentence each. Reads the remotes and the hosts; writes nothing."""
    known, problems = remotes(repo), []
    for row in saved['branches']:
        remote = known.get(trackers.parse(row['repository']))
        if remote is None:
            problems.append(f'{row["name"]}: this checkout has no remote for {row["repository"]}')
            continue
        ref = f'refs/heads/{row["name"]}'
        listed = checkpoint.git(repo, 'ls-remote', '--', remote, ref).splitlines()
        heads = {name: sha for sha, _, name in (line.partition('\t') for line in listed)}
        if ref not in heads:
            problems.append(f'{row["name"]} is gone from {row["repository"]}')
        elif heads[ref] != row['sha']:
            problems.append(f'{row["name"]} moved from {row["sha"][:12]} to {heads[ref][:12]} since the offload')
    for row in saved['pulls']:
        now = state(row)
        if now != 'open':
            problems.append(f'{review(row)} is {now}')
    return problems
