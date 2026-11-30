"""The gh and glab calls: repository visibility, issue creation and an issue's title."""

import json
import re
import subprocess
import tempfile
from urllib.parse import quote


class HostError(Exception):
    pass


def run(args):
    try:
        done = subprocess.run(args, capture_output=True, text=True)
    except FileNotFoundError as error:
        raise HostError(f'{args[0]} is not installed or not on PATH') from error
    if done.returncode:
        raise HostError(f'{" ".join(args[:3])} failed: {done.stderr.strip() or done.stdout.strip()}')
    return done.stdout


def visibility(tracker):
    """public, private or internal, as the host reports it."""
    if tracker.scheme == 'gh':
        return run(['gh', 'repo', 'view', repo(tracker), '--json', 'visibility', '-q', '.visibility']).strip().lower()
    out = run(['glab', 'api', f'projects/{quote(tracker.path, safe="")}', '--hostname', 'gitlab.com'])
    try:
        return json.loads(out)['visibility'].lower()
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise HostError(f'glab api did not report the visibility of {tracker}') from error


def repo(tracker):
    """The repository with its host, so GH_HOST, GITLAB_HOST or the working directory cannot pick another instance."""
    return f'github.com/{tracker.path}' if tracker.scheme == 'gh' else f'https://gitlab.com/{tracker.path}'


def create(tracker, title, body):
    """File an issue and return (issue URI, URL)."""
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', suffix='.md') as file:
        file.write(body)
        file.flush()
        if tracker.scheme == 'gh':
            out = run(['gh', 'issue', 'create', '-R', repo(tracker), '--title', title, '--body-file', file.name])
        else:
            # glab 1.131: --description-file reads the body, --yes skips the confirmation prompt.
            out = run(['glab', 'issue', 'create', '-R', repo(tracker), '--title', title,
                       '--description-file', file.name, '--yes'])
    urls = re.findall(r'(https://\S+/issues/(\d+))', out)
    if not urls:
        raise HostError(f'could not find the new issue URL in: {out.strip()}')
    url, number = urls[-1]
    return f'{tracker}#{number}', url


def title(tracker, number):
    if tracker.scheme == 'gh':
        return run(['gh', 'issue', 'view', str(number), '-R', repo(tracker), '--json', 'title', '-q', '.title']).strip()
    return json.loads(run(['glab', 'issue', 'view', str(number), '-R', repo(tracker), '--output', 'json']))['title']
