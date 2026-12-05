"""task: file an issue in the tracker approved for this checkout, mirror an issue into another approved tracker,
and close mirrors whose originals are closed. Exit 0 done, 2 refused or failed, 3 something waits for approval."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import toolfile

import allowlist
import hosts
import links
import trackers
import userfile

SIGNATURE = 'by [tasks](https://github.com/MihaiBojin/agent-plugins/tree/main/plugins/tasks)'
WORDS = ('love', 'care', 'caffeine', 'mild stubbornness')


class Stop(Exception):
    def __init__(self, code, message, out=None):
        super().__init__(message)
        self.code, self.out = code, out


def origin(repo):
    found = subprocess.run(['git', '-C', str(repo), 'remote', 'get-url', 'origin'], capture_output=True, text=True)
    return None if found.returncode else found.stdout.strip()


def body(path):
    """The text of a body file, with its line endings as they are."""
    with open(path, encoding='utf-8', newline='') as file:
        return file.read()


def visibility(tracker):
    """What the host reports, or None when it does not answer."""
    try:
        return hosts.visibility(tracker)
    except hosts.HostError:
        return None


def uri(node):
    return f'{node[0]}#{node[1]}'


def entry(repo):
    """The allowlist entry for the checkout. Without one, stop with the tracker to propose to the user."""
    key = allowlist.key(repo)
    found = allowlist.read(key, allowlist.files(Path.home()))
    if found:
        return key, found
    try:
        proposal = trackers.default_tracker(toolfile.load(str(repo)), origin(repo))
    except trackers.UnsupportedHost:
        proposal = None
    raise Stop(3, f'no tracker is approved for {key}; add an entry to tasks.toml once the user approves one',
               {'allow': {'path': key, 'tracker': proposal and str(proposal),
                          'visibility': proposal and visibility(proposal)}})


def create(args, allowed):
    issue, url = hosts.create(allowed.tracker, args.title, body(args.body_file))
    return {'issue': issue, 'url': url}


def mirror(args, key, allowed):
    original, number = trackers.parse_issue(args.issue)
    to = trackers.parse(args.to)
    if to == original:
        raise Stop(2, f'{args.issue} is already in {to}')
    if to not in allowed.allowed():
        raise Stop(3, f'{to} is not approved for {key}; add it to mirrors in tasks.toml once the user approves it',
                   {'allow': {'path': key, 'mirror': str(to), 'visibility': visibility(to)}})
    source = hosts.issue(original, number)
    for copy in links.parse(source['body'], original)[1]:
        if copy[0] == to:
            raise Stop(2, f'{args.issue} is already mirrored by {uri(copy)}')
    original_public = visibility(original) == 'public'
    to_public = visibility(to) not in ('private', 'internal')
    hidden = to_public and not original_public  # the copy must not name the original
    writable = original in allowed.allowed()
    if hidden and not writable:
        raise Stop(2, f'{original} is not approved for {key}, so {args.issue} cannot name its public copy; '
                      'add it to mirrors in tasks.toml once the user approves it')
    title = args.title or source['title']
    text = body(args.body_file)
    if hidden:
        if userfile.confirm_public_copy(userfile.read(Path.home())) and not args.yes:
            raise Stop(3, 'the public copy waits for approval; run again with --yes once it is approved',
                       {'approval': {'tracker': str(to), 'title': title, 'body': text}})
    else:
        text = links.add(text, 'Mirrors', trackers.ref(original, number, to))
    issue, url = hosts.create(to, title, text)
    out = {'issue': issue, 'url': url, 'mirrored_by': False}
    # A public original never names a copy that is not public.
    if writable and (to_public or not original_public):
        line = trackers.ref(to, trackers.parse_issue(issue)[1], original)
        try:
            hosts.edit_body(original, number, links.add(source['body'], 'Mirrored-by', line))
            out['mirrored_by'] = True
        except (hosts.HostError, OSError) as error:
            if hidden:
                raise Stop(2, f'{error}; the copy is filed, add the line to {args.issue} by hand',
                           {'issue': issue, 'url': url, 'add': f'Mirrored-by: {line}'}) from error
            print(f'task: warning: {args.issue} does not name its copy: {error}', file=sys.stderr)
    return out


def walk(start):
    """Read every issue reachable over link lines, once each. Returns the issues and each copy's originals."""
    seen, originals, queue = {}, {}, list(start)
    while queue:
        node = queue.pop(0)
        if node in seen:
            continue
        try:
            seen[node] = hosts.issue(*node)
        except hosts.HostError:
            seen[node] = None
            continue
        mirrors, mirrored_by = links.parse(seen[node]['body'], node[0])
        for target in mirrors:
            originals.setdefault(node, {})[target] = True  # named in the copy's own body
        for copy in mirrored_by:
            originals.setdefault(copy, {}).setdefault(node, False)
        queue += mirrors + mirrored_by
    return seen, originals


def close(copy, named):
    """Say why on the issue, signed, then close it."""
    reason = ', '.join(trackers.ref(*original, copy[0]) for original in named) or 'the issue this one mirrors'
    word = WORDS[copy[1] % len(WORDS)]
    hosts.comment(*copy, f'Closing because {reason} is closed.\n\nProcessed with {word} {SIGNATURE}.')
    hosts.close(*copy)


def sync(args, allowed):
    if args.issue:
        start = [trackers.parse_issue(args.issue)]
    else:
        start = [(tracker, number) for tracker in allowed.allowed() for number in hosts.linked(tracker)]
    seen, claims = walk(start)
    private = {}

    def trusted(original):
        """Anybody can file a public issue that claims a copy, so only a claim from a private tracker counts."""
        if original[0] not in private:
            private[original[0]] = visibility(original[0]) in ('private', 'internal')
        return private[original[0]]

    originals = {copy: kept for copy, targets in claims.items()
                 if (kept := {target: named for target, named in targets.items() if named or trusted(target)})}
    state = {node: found['state'] for node, found in seen.items() if found}
    closed, mismatched = [], {}
    changed = True
    while changed:
        changed = False
        for copy, targets in originals.items():
            if state.get(copy) != 'open' or copy in mismatched:
                continue
            if any(state.get(target) != 'closed' for target in targets):
                continue
            if copy[0] not in allowed.allowed():
                mismatched[copy] = f'open while its original is closed; {copy[0]} is not on the allowlist'
            elif any(SIGNATURE in text for text in seen[copy]['comments']):
                mismatched[copy] = 'reopened after task closed it'
            else:
                close(copy, [target for target, named in targets.items() if named])
                state[copy] = 'closed'
                closed.append(uri(copy))
                changed = True
    for copy, targets in originals.items():
        still_open = [uri(target) for target in targets if state.get(target) == 'open']
        if state.get(copy) == 'closed' and uri(copy) not in closed and still_open:
            mismatched[copy] = f'closed while {", ".join(still_open)} is open'
    return {'checked': len(state), 'closed': closed, 'skipped': [uri(node) for node in seen if not seen[node]],
            'mismatched': [{'issue': uri(copy), 'problem': problem} for copy, problem in mismatched.items()]}


def parser():
    top = argparse.ArgumentParser(prog='task', description=__doc__)
    commands = top.add_subparsers(dest='command', required=True)
    repo = argparse.ArgumentParser(add_help=False)
    repo.add_argument('--repo', required=True, help='a directory in the checkout whose approved trackers apply')
    new = commands.add_parser('create', parents=[repo], help='file an issue')
    new.add_argument('--title', required=True)
    new.add_argument('--body-file', required=True)
    copy = commands.add_parser('mirror', parents=[repo], help='file a linked copy of an issue in another tracker')
    copy.add_argument('issue', help='the original, such as gh://owner/repo#123')
    copy.add_argument('--to', required=True, help='the tracker for the copy, such as gh://owner/repo')
    copy.add_argument('--title', help='defaults to the title of the original')
    copy.add_argument('--body-file', required=True)
    copy.add_argument('--yes', action='store_true', help='the public copy of a private issue is approved')
    follow = commands.add_parser('sync', parents=[repo], help='close mirrors whose originals are closed')
    follow.add_argument('issue', nargs='?', help='start here; without it, start at every linked issue')
    commands.add_parser('lint', help='check ~/.toolfile')
    return top


def run(args):
    for warning in userfile.warnings(userfile.read(Path.home())):
        print(f'warning: {warning}', file=sys.stderr)
    if args.command == 'lint':
        return None
    repo = Path(args.repo)
    if not repo.is_dir():
        raise Stop(2, f'--repo {repo} is not a directory')
    key, allowed = entry(repo)
    if args.command == 'create':
        return create(args, allowed)
    if args.command == 'mirror':
        return mirror(args, key, allowed)
    return sync(args, allowed)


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
