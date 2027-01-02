"""task: checkpoint a checkout, file an issue in its approved tracker, mirror an issue into another approved
tracker, close mirrors whose originals are closed, and hand a session's work over through an offload issue.
Exit 0 done, 2 failed, 3 something waits for approval."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import allowlist
import hosts
import links
import scan
import trackers
import userfile

SIGNATURE = 'by [tasks](https://github.com/MihaiBojin/agent-plugins/tree/main/plugins/tasks)'
WORDS = ('care', 'patience', 'caffeine', 'mild stubbornness')
CLOSED_TO_OUTSIDERS = ('private', 'internal')
# Each type files under the label task:TYPE, and is the start of the title for the two a reader must spot in a list.
TYPES = {'feature': '', 'bug': '', 'chore': '', 'spike': '', 'test': '[test] ', 'uat': '[UAT] '}
MINIMUM = {'private': ('private',), 'internal': ('private', 'internal')}


class Stop(Exception):
    def __init__(self, code, message, out=None):
        super().__init__(message)
        self.code, self.out = code, out


def origin_tracker(repo):
    found = subprocess.run(['git', '-C', str(repo), 'remote', 'get-url', 'origin'], capture_output=True, text=True)
    if found.returncode:
        return None
    try:
        return trackers.from_remote(found.stdout.strip())
    except ValueError:
        return None


def body(path):
    """The text of a body file, with its line endings as they are."""
    with open(path, encoding='utf-8', newline='') as file:
        return file.read()


def visibility(tracker, known={}):
    """What the host reports, or None when it does not answer. One lookup for each tracker in a run."""
    if tracker not in known:
        try:
            known[tracker] = hosts.visibility(tracker)
        except hosts.HostError:
            known[tracker] = None
    return known[tracker]


def uri(node):
    return f'{node[0]}#{node[1]}'


def proposal(tracker):
    return {'tracker': tracker and str(tracker), 'visibility': tracker and visibility(tracker)}


def stated(tracker, minimum=None):
    """The tracker and its visibility in words, for a message that asks the user or explains a refusal."""
    seen = visibility(tracker)
    words = {'public': 'PUBLIC: anyone can read an issue filed there', None: 'of unknown visibility'}.get(seen, seen)
    short = f', and it does not meet --{minimum}' if minimum and seen not in MINIMUM[minimum] else ''
    return f'{tracker} is {words}{short}'


def entry(repo, minimum=None):
    """Offer tracker choices only when the checkout has no approval."""
    key = allowlist.key(repo)
    files = allowlist.files(Path.home())
    found = allowlist.read(key, files)
    if found:
        return key, found
    default = userfile.read(files).get('default_tracker')
    origin = origin_tracker(repo)
    first = trackers.parse(default) if default is not None else origin
    choices = {'path': key, **proposal(first)}
    if origin and origin != first:
        choices['origin'] = proposal(origin)
    offers = [stated(tracker, minimum) for tracker in dict.fromkeys((first, origin)) if tracker]
    raise Stop(3, '. '.join([f'no tracker is approved for {key}', *offers,
                             'Add an entry to tasks.toml once the user approves one']),
               {'allow': choices})


def destination(args, approved):
    """The tracker that meets the minimum visibility: the approved one, or default_tracker once the user agrees."""
    minimum = args.minimum
    if not minimum or visibility(approved) in MINIMUM[minimum]:
        return approved
    default = userfile.read(allowlist.files(Path.home())).get('default_tracker')
    fallback = trackers.parse(default) if default is not None else approved
    if visibility(fallback) not in MINIMUM[minimum]:
        raise Stop(2, '. '.join(['nothing is filed',
                                 *(stated(tracker, minimum) for tracker in dict.fromkeys((approved, fallback)))]))
    if not args.yes:
        raise Stop(3, f'{stated(approved, minimum)}. {stated(fallback)}, and is your default_tracker. '
                      'Run again with --yes once the user agrees to file there instead',
                   {'approval': {**proposal(fallback), 'title': args.title, 'instead_of': proposal(approved)}})
    return fallback


def named(args, repo):
    """The tracker that --to names. One the checkout has not approved waits for the user's yes to this issue."""
    target = trackers.parse(args.to)
    if args.minimum and visibility(target) not in MINIMUM[args.minimum]:
        raise Stop(2, f'nothing is filed. {stated(target, args.minimum)}')
    approved = allowlist.read(allowlist.key(repo), allowlist.files(Path.home()))
    if not args.yes and not (approved and approved.tracker == target):
        raise Stop(3, f'{stated(target)}. It is not approved for this checkout. Run again with --yes once the user '
                      'agrees to file this issue there',
                   {'approval': {**proposal(target), 'title': args.title}})
    return target


def create(args, target, approved):
    parent = None
    if args.parent:
        tracker, number = trackers.parse_issue(args.parent)
        # shortcut: a sub-issue on GitHub in the issue's own tracker only; add GitLab once glab can set a parent
        if tracker == target and tracker.scheme == 'gh':
            parent = number
        else:
            print(f'task: warning: filed without a parent: {args.parent} is not a GitHub issue in {target}',
                  file=sys.stderr)
    prefix = TYPES.get(args.type, '')
    title = args.title if args.title.lower().startswith(prefix.lower()) else prefix + args.title
    issue, url = hosts.create(target, title, body(args.body_file), parent)
    out = {'issue': issue, 'url': url}
    labels = [name for name in (args.type and f'task:{args.type}', 'breaking' if args.breaking else None) if name]
    if labels:
        try:
            hosts.label(*trackers.parse_issue(issue), labels)
        except hosts.HostError as error:
            print(f'task: warning: filed without the labels {", ".join(labels)}: {error}', file=sys.stderr)
            labels = []
        out['labels'] = labels
    if target != approved:
        out['redirected_from'] = str(approved)
    if args.parent:
        out['parent'] = args.parent if parent else None
    if args.closed:
        try:
            hosts.close(*trackers.parse_issue(issue))
        except hosts.HostError as error:
            raise Stop(2, f'{error}; {issue} is filed and still open', out) from error
    return out


def mirror(args, key, allowed):
    original, number = trackers.parse_issue(args.issue)
    to = trackers.parse(args.to)
    if to == original:
        raise Stop(2, f'{args.issue} is already in {to}')
    if to not in allowed.allowed():
        raise Stop(3, f'{to} is not approved for {key}. After approval, add it to approved_mirrors in tasks.toml',
                   {'allow': {'path': key, 'mirror': str(to), 'visibility': visibility(to)}})
    source = hosts.issue(original, number)
    for copy in links.parse(source['body'], original)[1]:
        if copy[0] == to:
            raise Stop(2, f'{args.issue} is already mirrored by {uri(copy)}')
    # A public issue never names one that is not public. A visibility the host did not report allows neither line.
    names_original = visibility(original) == 'public' or visibility(to) in CLOSED_TO_OUTSIDERS
    names_copy = original in allowed.allowed() and (
        visibility(original) in CLOSED_TO_OUTSIDERS or visibility(to) == 'public')
    if not names_original and not names_copy:
        raise Stop(2, f'cannot link {args.issue} and its copy in {to}: the copy must not name the original, and '
                      f'the original cannot name the copy. Check the visibility of both trackers, and that '
                      f'{original} is approved for {key}')
    title = args.title or source['title']
    text = body(args.body_file)
    if names_original:
        text = links.add(text, 'Mirrors', trackers.ref(original, number, to))
    elif userfile.confirm_public_copy(userfile.read(allowlist.files(Path.home()))) and not args.yes:
        raise Stop(3, 'the public copy waits for approval; run again with --yes once it is approved',
                   {'approval': {'tracker': str(to), 'title': title, 'body': text}})
    issue, url = hosts.create(to, title, text)
    out = {'issue': issue, 'url': url, 'mirrored_by': False}
    if names_copy:
        line = trackers.ref(to, trackers.parse_issue(issue)[1], original)
        try:
            fresh = hosts.issue(original, number)['body']  # the body may have changed since the first read
            hosts.edit_body(original, number, links.add(fresh, 'Mirrored-by', line))
            out['mirrored_by'] = True
        except (hosts.HostError, OSError) as error:
            if not names_original:
                raise Stop(2, f'{error}; the copy is filed, add the line to {args.issue} by hand',
                           {'issue': issue, 'url': url, 'add': f'Mirrored-by: {line}'}) from error
            print(f'task: warning: {args.issue} does not name its copy: {error}', file=sys.stderr)
    return out


def hand_over(args, allowed):
    """File the session's text with the branches, the reviews and the record that pickup checks."""
    import checkpoint
    import offload

    snapshot = checkpoint.collect(Path(args.repo), extra_branches=args.branch)
    text = offload.render(body(args.body_file), offload.record(Path(args.repo), snapshot), args.session)
    found = ([{'in': 'title', **row} for row in scan.findings(args.title)]
             + [{'in': 'body', **row} for row in scan.findings(text)])
    if found:
        raise Stop(2, 'the issue holds lines that must not leave this machine; rewrite them and run again',
                   {'findings': found})
    seen = visibility(allowed.tracker)
    if seen not in CLOSED_TO_OUTSIDERS and not args.yes:
        draft = Path(args.body_file).with_name(Path(args.body_file).name + '.preview.md')
        draft.write_text(text, encoding='utf-8', newline='')
        raise Stop(3, f'{allowed.tracker} is {seen or "of unknown visibility"}; run again with --yes once the user '
                      'approves the draft',
                   {'approval': {'tracker': str(allowed.tracker), 'visibility': seen, 'title': args.title,
                                 'file': str(draft.resolve()), 'preview': offload.preview(args.title, text, draft)}})
    issue, url = hosts.create(allowed.tracker, args.title, text)
    return {'issue': issue, 'url': url}


def pick_up(args, key, allowed):
    """Check an offload issue against the remotes and the hosts, then say on the issue who picked it up."""
    import offload

    if args.issue.startswith('https://'):
        tracker, number = trackers.parse_ref(args.issue, None)
    else:
        tracker, number = trackers.parse_issue(args.issue)
    if tracker not in allowed.allowed():
        raise Stop(2, f'{tracker} is not approved for {key}; pickup reads offload issues only from approved trackers')
    found = hosts.issue(tracker, number)
    saved = offload.parse(found['body'])
    problems = (['the issue is closed'] if found['state'] == 'closed' else []) + offload.check(Path(args.repo), saved)
    out = {'issue': uri((tracker, number)), 'url': trackers.issue_url(tracker, number), 'title': found['title'],
           'body': found['body'], 'branches': saved['branches'], 'pulls': saved['pulls'], 'problems': problems}
    if problems and not args.yes:
        raise Stop(3, 'the offload changed since it was filed; run again with --yes once the user decides to go on',
                   out)
    hosts.comment(tracker, number, f'Picked up by {args.session}.')
    return out


def findings(paths):
    found = [{'file': path, **row} for path in paths for row in scan.findings(body(path))]
    if found:
        raise Stop(2, 'these lines must not leave this machine', {'findings': found})
    return {'findings': []}


def walk(start):
    """Read every issue reachable over link lines, once each. Returns the issues and the claims: for each copy
    and original, who names the pair ('copy', 'original' or both)."""
    seen, claims, queue = {}, {}, list(start)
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
            claims.setdefault(node, {}).setdefault(target, set()).add('copy')
        for copy in mirrored_by:
            claims.setdefault(copy, {}).setdefault(node, set()).add('original')
        queue += mirrors + mirrored_by
    return seen, claims


def pairs(claims, allowed):
    """The claims that task acts on, as {copy: {original: named in the copy}}. Anybody can write a link line in a
    public tracker, so a claim counts only in a form that task mirror writes."""
    kept = {}
    for copy, targets in claims.items():
        if copy[0] not in allowed:
            continue
        for original, sources in targets.items():
            # The copy names the original, and is not a public issue naming one that is not public.
            by_copy = 'copy' in sources and (
                visibility(copy[0]) in CLOSED_TO_OUTSIDERS or visibility(original[0]) == 'public')
            # The original names the copy, from an approved tracker that only the user's side can write to.
            by_original = 'original' in sources and original[0] in allowed and visibility(original[0]) == 'private'
            if by_copy or by_original:
                kept.setdefault(copy, {})[original] = by_copy
    return kept


def close(copy, named):
    """Say why on the issue, signed, then close it."""
    reason = ', '.join(trackers.ref(*original, copy[0]) for original in named) or 'the issue this one mirrors'
    word = WORDS[copy[1] % len(WORDS)]
    hosts.comment(*copy, f'Closing because {reason} is closed.\n\n<sub>Processed with {word} {SIGNATURE}.</sub>')
    hosts.close(*copy)


def sync(args, allowed):
    start, skipped = [], []
    if args.issue:
        start = [trackers.parse_issue(args.issue)]
    for tracker in () if args.issue else allowed.allowed():
        try:
            start += [(tracker, number) for number in hosts.linked(tracker)]
        except hosts.HostError:
            skipped.append(str(tracker))
    seen, claims = walk(start)
    originals = pairs(claims, allowed.allowed())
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
            if any(note['mine'] and SIGNATURE in note['body'] for note in seen[copy]['comments']):
                mismatched[copy] = ('open with a closing comment from task: reopened after task closed it, '
                                    'or an earlier close failed')
                continue
            try:
                close(copy, [target for target, named in targets.items() if named])
            except hosts.HostError as error:
                mismatched[copy] = f'could not close: {error}'
                continue
            state[copy] = 'closed'
            closed.append(uri(copy))
            changed = True
    for copy, targets in originals.items():
        still_open = [uri(target) for target in targets if state.get(target) == 'open']
        if state.get(copy) == 'closed' and uri(copy) not in closed and still_open:
            mismatched[copy] = f'closed while {", ".join(still_open)} is open'
    return {'checked': len(state), 'closed': closed,
            'skipped': skipped + [uri(node) for node in seen if not seen[node]],
            'mismatched': [{'issue': uri(copy), 'problem': problem} for copy, problem in mismatched.items()]}


def parser():
    top = argparse.ArgumentParser(prog='task', description=__doc__)
    commands = top.add_subparsers(dest='command', required=True)
    repo = argparse.ArgumentParser(add_help=False)
    repo.add_argument('--repo', required=True, help='a directory in the checkout whose approved trackers apply')
    snapshot = commands.add_parser('checkpoint', parents=[repo], help='read the selected worktree, branch and reviews')
    scope = snapshot.add_mutually_exclusive_group()
    scope.add_argument('--branch', action='append', default=[], metavar='NAME',
                       help='include this local branch and its reviews too; repeatable, without reading other worktrees')
    scope.add_argument('--all', action='store_true', dest='include_all',
                       help='include every local branch and worktree in the read-only inventory')
    new = commands.add_parser('create', parents=[repo], help='file an issue')
    new.add_argument('--title', required=True)
    new.add_argument('--body-file', required=True)
    new.add_argument('--to', metavar='TRACKER', help="file it in this tracker, such as gh://owner/repo, in place of the checkout's")
    new.add_argument('--parent', metavar='ISSUE', help='file it as a sub-issue of this issue in the same tracker')
    new.add_argument('--type', choices=TYPES, help='label the issue task:TYPE; test and uat also mark the title')
    new.add_argument('--breaking', action='store_true', help='add the label breaking, which is no task type: the work lands as feat! or fix!')
    new.add_argument('--closed', action='store_true', help='close the issue once it is filed')
    least = new.add_mutually_exclusive_group()
    least.add_argument('--private', action='store_const', const='private', dest='minimum',
                       help='file only in a tracker the host reports as private')
    least.add_argument('--internal', action='store_const', const='internal', dest='minimum',
                       help='file only in a tracker the host reports as internal or private')
    new.add_argument('--yes', action='store_true', help='answer yes to every approval this command waits for')
    copy = commands.add_parser('mirror', parents=[repo], help='file a linked copy of an issue in another tracker')
    copy.add_argument('issue', help='the original, such as gh://owner/repo#123')
    copy.add_argument('--to', required=True, help='the tracker for the copy, such as gh://owner/repo')
    copy.add_argument('--title', help='defaults to the title of the original')
    copy.add_argument('--body-file', required=True)
    copy.add_argument('--yes', action='store_true', help='the public copy of a private issue is approved')
    follow = commands.add_parser('sync', parents=[repo], help='close mirrors whose originals are closed')
    follow.add_argument('issue', nargs='?', help='start here; without it, start at every linked issue')
    hand = commands.add_parser('offload', parents=[repo], help='file an issue that hands the work to another worker')
    hand.add_argument('--branch', action='append', default=[], metavar='NAME',
                      help='hand over this local branch too; repeatable')
    hand.add_argument('--title', required=True)
    hand.add_argument('--body-file', required=True)
    hand.add_argument('--session', required=True, help='the session that offloads, for the Offloaded-from line')
    hand.add_argument('--yes', action='store_true', help='filing in a tracker that is not private is approved')
    take = commands.add_parser('pickup', parents=[repo], help='check an offload issue and say who picked it up')
    take.add_argument('issue', help='the offload issue, such as gh://owner/repo#12 or its URL')
    take.add_argument('--session', required=True, help='the session that picks the work up, for the comment')
    take.add_argument('--yes', action='store_true', help='the user decided to go on despite the problems')
    check = commands.add_parser('scan', help='find secrets, personal paths and private addresses in files')
    check.add_argument('files', nargs='+', metavar='FILE')
    return top


def run(args):
    if args.command == 'scan':
        return findings(args.files)
    repo = Path(args.repo)
    if not repo.is_dir():
        raise Stop(2, f'--repo {repo} is not a directory')
    if args.command in ('checkpoint', 'offload', 'pickup'):
        import checkpoint

        checkpoint.check_environment(repo)  # Approval lookup must use --repo too.
    if args.command == 'create' and args.to:
        target = named(args, repo)
        return create(args, target, target)
    key, allowed = entry(repo, getattr(args, 'minimum', None))
    if args.command == 'checkpoint':
        out = checkpoint.collect(repo, extra_branches=args.branch, include_all=args.include_all)
        seen = visibility(allowed.tracker)
        out.update(tracker=str(allowed.tracker), visibility=seen if seen in ('public', 'private', 'internal') else None)
        return out
    if args.command == 'create':
        return create(args, destination(args, allowed.tracker), allowed.tracker)
    if args.command == 'mirror':
        return mirror(args, key, allowed)
    if args.command == 'offload':
        return hand_over(args, allowed)
    if args.command == 'pickup':
        return pick_up(args, key, allowed)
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
