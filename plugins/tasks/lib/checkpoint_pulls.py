"""Read open reviews and order their dependencies without fetching, caching or writing."""

import heapq
import json
import re
from urllib.parse import quote

import hosts
import trackers

SHA = re.compile(r'(?:[0-9a-f]{40}|[0-9a-f]{64})\Z')
GH_VERSION = 'X-GitHub-Api-Version: 2026-03-10'


def require(condition, message):
    if not condition:
        raise hosts.HostError(f'checkpoint: {message}')


def positive(value):
    return type(value) is int and value > 0


def text(value):
    return isinstance(value, str) and bool(value)


def read(repository, path, pages=False):
    """Explicit GET only. Paginated gh/glab output is a sequence of JSON arrays."""
    host = 'github.com' if repository.scheme == 'gh' else 'gitlab.com'
    args = [repository.scheme, 'api', path, '--hostname', host, '--method', 'GET']
    if repository.scheme == 'gh':
        args += ['--header', GH_VERSION]
    if pages:
        args += ['--paginate']
    output = hosts.run(args)
    try:
        if not pages:
            value = json.loads(output)
            require(isinstance(value, dict), f'{path} did not return an object')
            return value
        decoder, rows, at = json.JSONDecoder(), [], 0
        require(bool(output.strip()), f'{path} returned no pages')
        while at < len(output):
            if output[at].isspace():
                at += 1
                continue
            page, at = decoder.raw_decode(output, at)
            require(isinstance(page, list) and all(isinstance(row, dict) for row in page),
                    f'{path} did not return review arrays')
            rows.extend(page)
        return rows
    except ValueError as error:
        raise hosts.HostError(f'checkpoint: {path} returned invalid JSON') from error


def github_row(row, repository, selected=True):
    """All rows need graph identities; only selected rows need the SHA and stack we emit."""
    number, state = row.get('number'), row.get('state')
    head, base = row.get('head'), row.get('base')
    require(positive(number) and state in ('open', 'closed') and isinstance(head, dict)
            and isinstance(base, dict), f'{repository} returned an invalid pull request')
    require(text(head.get('ref')) and text(base.get('ref')),
            f'{repository} returned incomplete review branch identities')
    source = head.get('repo')
    # GitHub keeps reviews from deleted repositories, whose head.repo is null.
    if source is None:
        return None
    require(isinstance(source, dict) and text(source.get('full_name')),
            f'{repository} returned a review without source repository identity')
    try:
        origin = trackers.parse(f'gh://{source["full_name"]}')
    except ValueError as error:
        raise hosts.HostError(f'checkpoint: {repository} returned an invalid review source repository') from error
    stack = None
    if selected:
        require(isinstance(head.get('sha'), str) and SHA.fullmatch(head['sha']) and text(row.get('html_url')),
                f'{repository}#{number} has incomplete branch data')
        if row.get('stack') is not None:
            stack = stack_info(row['stack'], f'{repository}#{number}')
    return {'repository': str(repository), 'number': number, 'url': row.get('html_url'), 'base': base['ref'],
            'head': head['ref'], 'head_sha': head.get('sha'), 'head_repository': str(origin), 'stack': stack}


def identity(row):
    return row['repository'].lower(), row['number']


def stack_info(value, label):
    require(isinstance(value, dict) and all(positive(value.get(k)) for k in ('id', 'number', 'position', 'size'))
            and value['position'] <= value['size'], f'{label} has invalid native stack metadata')
    return {key: value[key] for key in ('id', 'number', 'position', 'size')}


def github(repository, known, branches):
    endpoint = f'repos/{quote(repository.path, safe="/")}/pulls'
    found, seen = [], set()
    for raw in read(repository, endpoint + '?state=open&per_page=100', pages=True):
        row = github_row(raw, repository, selected=False)
        number = raw['number']
        require(number not in seen, f'{repository} repeated a pull request across pages')
        seen.add(number)
        if raw['state'] != 'open' or row is None or trackers.parse(row['head_repository']) not in known:
            continue
        if row['head'] in branches:
            # The list endpoint need not expose native stack metadata; the detail does.
            row = github_row(read(repository, f'{endpoint}/{number}'), repository)
        found.append(row)
    return found


def gitlab_projects(repositories):
    """Merge requests name projects by numeric ID; map each ID to its configured remote."""
    projects = {}
    for repository in repositories:
        if repository.scheme == 'glab':
            row = read(repository, f'projects/{quote(repository.path, safe="")}')
            require(positive(row.get('id')), f'{repository} returned no project ID')
            projects[row['id']] = repository
    return projects


def gitlab(repository, projects, branches):
    endpoint = f'projects/{quote(repository.path, safe="")}/merge_requests?state=opened&scope=all&per_page=100'
    found, seen = [], set()
    for raw in read(repository, endpoint, pages=True):
        number, source = raw.get('iid'), raw.get('source_project_id')
        require(positive(number) and positive(source) and raw.get('state') in ('opened', 'closed', 'merged'),
                f'{repository} returned an invalid merge request')
        require(number not in seen, f'{repository} repeated a merge request across pages')
        seen.add(number)
        require(text(raw.get('source_branch')) and text(raw.get('target_branch')),
                f'{repository} returned incomplete review branch identities')
        if raw['state'] == 'opened' and source in projects:
            if raw['source_branch'] in branches:
                require(isinstance(raw.get('sha'), str) and SHA.fullmatch(raw['sha']) and text(raw.get('web_url')),
                        f'{repository}#{number} has incomplete branch data')
            found.append({'repository': str(repository), 'number': number, 'url': raw.get('web_url'),
                          'base': raw['target_branch'], 'head': raw['source_branch'], 'head_sha': raw.get('sha'),
                          'head_repository': str(projects[source]), 'stack': None})
    return found


def ordered(rows, branches):
    """Stable topological order; nonlocal branch ancestors constrain order but are not returned."""
    nodes = {identity(row): row for row in rows}
    require(len(nodes) == len(rows), 'duplicate review identities')
    sources = {}
    for key, row in nodes.items():
        sources.setdefault((row['head_repository'].lower(), row['head']), []).append(key)
    parents, ambiguous = {}, set()
    for key, row in nodes.items():
        found = sources.get((row['repository'].lower(), row['base']), [])
        if len(found) > 1:
            ambiguous.add(key)
        parents[key] = set(found) if len(found) == 1 else set()
    stacks = {}
    for key, row in nodes.items():
        if row['stack'] is not None:
            stacks.setdefault((row['repository'].lower(), row['stack']['id']), []).append((row['stack']['position'], key))
    for members in stacks.values():
        members.sort()
        for (_, lower), (_, upper) in zip(members, members[1:]):
            parents[upper].add(lower)
    wanted = {key for key, row in nodes.items() if row['head'] in branches}
    relevant, queue = set(wanted), list(wanted)
    while queue:
        for parent in parents[queue.pop()] - relevant:
            relevant.add(parent)
            queue.append(parent)
    warnings = []
    if relevant & ambiguous:
        warnings.append('Some reviews target a branch that several open reviews use as their head; '
                        'stack_order ignores those links.')
    children = {key: set() for key in relevant}
    remaining = {key: len(parents[key]) for key in relevant}
    for child in relevant:
        for parent in parents[child]:
            children[parent].add(child)
    ready = [key for key in relevant if not remaining[key]]
    heapq.heapify(ready)
    result, visited = [], 0
    while ready:
        key = heapq.heappop(ready)
        visited += 1
        if key in wanted:
            result.append({**nodes[key], 'stack_order': len(result)})
        for child in children[key]:
            remaining[child] -= 1
            if not remaining[child]:
                heapq.heappush(ready, child)
    require(visited == len(relevant), 'review dependencies contain a cycle or contradict native stack order')
    return result, warnings


def collect(repositories, branches):
    """Return selected heads only, and ordering warnings; other reviews only order them."""
    if not branches:
        return [], []
    repositories = sorted(set(repositories), key=lambda repository: str(repository).lower())
    known, rows = set(repositories), []
    projects = gitlab_projects(repositories)
    for repository in repositories:
        rows += (github(repository, known, branches) if repository.scheme == 'gh'
                 else gitlab(repository, projects, branches))
    return ordered(rows, branches)
