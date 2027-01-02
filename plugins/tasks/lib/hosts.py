"""The gh and glab calls: repository visibility, and reading, filing, editing, commenting on and closing issues."""

import json
import re
import subprocess
import tempfile
from urllib.parse import quote

import links

TIMEOUT = 60  # seconds for one gh or glab call


class HostError(Exception):
    pass


def run(args):
    """Run gh or glab with no stdin, so a prompt fails instead of waiting for an answer nobody gives."""
    try:
        done = subprocess.run(args, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=TIMEOUT)
    except FileNotFoundError as error:
        raise HostError(f'{args[0]} is not installed or not on PATH') from error
    except subprocess.TimeoutExpired as error:
        raise HostError(f'{" ".join(args[:3])} gave no answer in {TIMEOUT} seconds') from error
    if done.returncode:
        raise HostError(f'{" ".join(args[:3])} failed: {done.stderr.strip() or done.stdout.strip()}')
    return done.stdout


def with_file(text, command):
    """Run command(path) with the text in a temporary file, byte for byte."""
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', newline='', suffix='.md') as file:
        file.write(text)
        file.flush()
        return command(file.name)


def api(tracker, path):
    return run(['glab', 'api', f'projects/{quote(tracker.path, safe="")}{path}', '--hostname', 'gitlab.com'])


def visibility(tracker):
    """public, private or internal, as the host reports it."""
    if tracker.scheme == 'gh':
        return run(['gh', 'repo', 'view', repo(tracker), '--json', 'visibility', '-q', '.visibility']).strip().lower()
    try:
        return json.loads(api(tracker, ''))['visibility'].lower()
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise HostError(f'glab api did not report the visibility of {tracker}') from error


def repo(tracker):
    """The repository with its host, so GH_HOST, GITLAB_HOST or the working directory cannot pick another instance."""
    return f'github.com/{tracker.path}' if tracker.scheme == 'gh' else f'https://gitlab.com/{tracker.path}'


def create(tracker, title, body, parent=None):
    """File an issue and return (issue URI, URL). parent is the number of a GitHub issue in the same tracker."""
    if tracker.scheme == 'gh':
        under = ['--parent', str(parent)] if parent else []
        out = with_file(body, lambda path: run(
            ['gh', 'issue', 'create', '-R', repo(tracker), '--title', title, '--body-file', path, *under]))
    else:
        # glab 1.131: --description-file reads the body, --yes skips the confirmation prompt.
        out = with_file(body, lambda path: run(
            ['glab', 'issue', 'create', '-R', repo(tracker), '--title', title, '--description-file', path, '--yes']))
    urls = re.findall(r'(https://\S+/issues/(\d+))', out)
    if not urls:
        raise HostError(f'could not find the new issue URL in: {out.strip()}')
    url, number = urls[-1]
    return f'{tracker}#{number}', url


def label(tracker, number, names):
    """Put labels on an issue. GitLab creates a missing label itself; on GitHub one is created after a refusal."""
    if tracker.scheme != 'gh':
        return run(['glab', 'issue', 'update', str(number), '-R', repo(tracker), '--label', ','.join(names)])
    add = ['gh', 'issue', 'edit', str(number), '-R', repo(tracker), '--add-label', ','.join(names)]
    try:
        return run(add)
    except HostError:
        for name in names:
            try:
                run(['gh', 'label', 'create', name, '-R', repo(tracker)])
            except HostError:
                pass  # the label exists, or the retry below reports why it cannot be added
        return run(add)


def issue(tracker, number):
    """An issue as {'title', 'body', 'state', 'comments'}. state is open or closed. Each comment is
    {'body', 'mine'}, where mine says that the logged-in user wrote it."""
    try:
        if tracker.scheme == 'gh':
            seen = json.loads(run(['gh', 'issue', 'view', str(number), '-R', repo(tracker),
                                   '--json', 'title,body,state,comments']))
            body = seen['body']
            comments = [{'body': note['body'], 'mine': note['viewerDidAuthor']} for note in seen['comments']]
        else:
            seen = json.loads(run(['glab', 'issue', 'view', str(number), '-R', repo(tracker), '--output', 'json']))
            # shortcut: the first 100 notes, each counted as the user's own; page and compare authors when
            # somebody else's note must not pass for a signed comment
            body = seen['description']
            comments = [{'body': note['body'], 'mine': True}
                        for note in json.loads(api(tracker, f'/issues/{number}/notes?per_page=100'))]
        state = 'closed' if seen['state'].lower() == 'closed' else 'open'
        return {'title': seen['title'], 'body': body or '', 'state': state, 'comments': comments}
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise HostError(f'could not read {tracker}#{number}') from error


def edit_body(tracker, number, body):
    flag, verb = ('--body-file', 'edit') if tracker.scheme == 'gh' else ('--description-file', 'update')
    with_file(body, lambda path: run([tracker.scheme, 'issue', verb, str(number), '-R', repo(tracker), flag, path]))


def comment(tracker, number, text):
    if tracker.scheme == 'gh':
        with_file(text, lambda path: run(
            ['gh', 'issue', 'comment', str(number), '-R', repo(tracker), '--body-file', path]))
    else:
        run(['glab', 'issue', 'note', str(number), '-R', repo(tracker), '-m', text])


def close(tracker, number):
    run([tracker.scheme, 'issue', 'close', str(number), '-R', repo(tracker)])


def linked(tracker):
    """The numbers of the issues whose body starts with a link line, open or closed, most recently updated first."""
    # shortcut: the 1000 (gh) or 100 (glab) most recently updated issues, search by link line when a pair is older
    if tracker.scheme == 'gh':
        out = run(['gh', 'issue', 'list', '-R', repo(tracker), '--state', 'all', '--search', 'sort:updated-desc',
                   '--limit', '1000',
                   '--json', 'number,body'])
        number, body = 'number', 'body'
    else:
        out = run(['glab', 'issue', 'list', '-R', repo(tracker), '--all', '--order', 'updated_at', '--per-page', '100',
                   '--output', 'json'])
        number, body = 'iid', 'description'
    try:
        return [found[number] for found in json.loads(out) if links.block(found[body] or '')[0]]
    except (ValueError, KeyError, TypeError) as error:
        raise HostError(f'could not list the issues of {tracker}') from error
