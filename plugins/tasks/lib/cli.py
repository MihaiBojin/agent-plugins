"""task: file an issue in the tracker that .toolfile names. Exit 0 filed, 1 no tracker set, 2 refused or failed,
3 a public copy waits for approval."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import toolfile

import hosts
import trackers
import userfile


class Stop(Exception):
    def __init__(self, code, message, out=None):
        super().__init__(message)
        self.code, self.out = code, out


def origin(repo):
    found = subprocess.run(['git', '-C', str(repo), 'remote', 'get-url', 'origin'], capture_output=True, text=True)
    return None if found.returncode else found.stdout.strip()


def check_internal(internal, project):
    """Refuse an internal tracker that outsiders could read."""
    if internal == project:
        raise Stop(2, f'internal_issue_tracker {internal} is the project tracker; refusing to file internal detail there')
    try:
        seen = hosts.visibility(internal)
    except hosts.HostError as error:
        raise Stop(2, f'cannot confirm that {internal} is private: {error}') from error
    if seen not in ('private', 'internal'):
        raise Stop(2, f'{internal} is {seen}; internal_issue_tracker must be private')


def need(tracker, message):
    if tracker is None:
        raise Stop(1, message)
    return tracker


def internal_and_project(config, remote):
    """The internal tracker, checked against the project tracker, and the project tracker or None."""
    internal = need(trackers.internal_tracker(config),
                    'internal_issue_tracker is not set; an internal task is never filed anywhere else')
    try:
        project = trackers.project_tracker(config, remote)
    except ValueError:
        if config.get('issue_tracker'):
            raise
        project = None  # an origin on another host has no tracker to compare with; the visibility check still runs
    check_internal(internal, project)
    return internal, project


def onboard(args, config, remote):
    public, number = trackers.parse_issue(args.issue)
    internal, _ = internal_and_project(config, remote)
    if public == internal:
        raise Stop(2, f'{args.issue} is in the internal tracker; onboard takes a public issue')
    seen = hosts.visibility(public)
    if seen != 'public':
        raise Stop(2, f'{public} is {seen}; onboard takes a public issue')
    url = trackers.issue_url(public, number)
    body = Path(args.body_file).read_text(encoding='utf-8')
    issue, internal_url = hosts.create(internal, hosts.title(public, number), f'Public issue: {url}\n\n{body}')
    return {'issue': issue, 'url': internal_url, 'public': {'issue': args.issue, 'url': url}}


def create(args, config, user, remote):
    body = Path(args.body_file).read_text(encoding='utf-8')
    public_copy = args.public_title is not None or args.public_body_file is not None
    if public_copy and not (args.internal and args.public_title and args.public_body_file):
        raise Stop(2, '--public-title and --public-body-file go together, and only with --internal')
    if not args.internal:
        tracker = need(trackers.default_tracker(config, remote),
                       'no tracker: set issue_tracker or internal_issue_tracker, or add an origin remote')
        issue, url = hosts.create(tracker, args.title, body)
        return {'issue': issue, 'url': url}
    internal, project = internal_and_project(config, remote)
    if not public_copy:
        issue, url = hosts.create(internal, args.title, body)
        return {'issue': issue, 'url': url}
    project = need(project, 'a public copy needs issue_tracker or an origin remote')
    public_body = Path(args.public_body_file).read_text(encoding='utf-8')
    if userfile.confirm_public_copy(user) and not args.yes:
        raise Stop(3, 'the public copy waits for approval; run again with --yes once it is approved',
                   {'approval': {'tracker': str(project), 'title': args.public_title, 'body': public_body}})
    public_issue, public_url = hosts.create(project, args.public_title, public_body)
    public = {'issue': public_issue, 'url': public_url}
    try:
        issue, url = hosts.create(internal, args.title, f'Public issue: {public_url}\n\n{body}')
    except hosts.HostError as error:
        raise Stop(2, f'{error}; finish with: task onboard {public_issue}', {'public': public}) from error
    return {'issue': issue, 'url': url, 'public': public}


def parser():
    top = argparse.ArgumentParser(prog='task', description=__doc__)
    commands = top.add_subparsers(dest='command', required=True)
    new = commands.add_parser('create', help='file an issue')
    new.add_argument('--repo', required=True, help='the directory whose .toolfile and origin remote apply')
    new.add_argument('--title', required=True)
    new.add_argument('--body-file', required=True)
    new.add_argument('--internal', action='store_true', help='file in internal_issue_tracker')
    new.add_argument('--public-title')
    new.add_argument('--public-body-file')
    new.add_argument('--yes', action='store_true', help='the public copy is approved')
    join = commands.add_parser('onboard', help='open an internal issue for an existing public one')
    join.add_argument('--repo', required=True, help='the directory whose .toolfile and origin remote apply')
    join.add_argument('issue', help='the public issue, such as gh://owner/repo#123')
    join.add_argument('--body-file', required=True)
    commands.add_parser('lint', help='check ~/.toolfile')
    return top


def run(args):
    user = userfile.read(Path.home())
    for warning in userfile.warnings(user):
        print(f'warning: {warning}', file=sys.stderr)
    if args.command == 'lint':
        return None
    repo = Path(args.repo)
    if not repo.is_dir():
        raise Stop(2, f'--repo {repo} is not a directory')
    config, remote = toolfile.load(str(repo)), origin(repo)
    if args.command == 'onboard':
        return onboard(args, config, remote)
    return create(args, config, user, remote)


def main(argv):
    args = parser().parse_args(argv)
    try:
        out = run(args)
    except Stop as stop:
        if stop.out is not None:
            print(json.dumps(stop.out))
        print(f'task: {stop}', file=sys.stderr)
        return stop.code
    except (ValueError, OSError, hosts.HostError) as error:
        print(f'task: {error}', file=sys.stderr)
        return 2
    if out is not None:
        print(json.dumps(out))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
