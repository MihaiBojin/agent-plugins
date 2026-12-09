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
    """All rows need graph identities; only selected rows need the SHA/URL payload we emit."""
    number, state = row.get('number'), row.get('state')
    head, base = row.get('head'), row.get('base')
    require(positive(number) and state in ('open', 'closed') and isinstance(head, dict)
            and isinstance(base, dict), f'{repository} returned an invalid pull request')
    source, target = head.get('repo'), base.get('repo')
    require(isinstance(target, dict) and text(target.get('full_name'))
            and target['full_name'].lower() == repository.key, f'{repository} returned another target repository')
    require(text(head.get('ref')) and text(base.get('ref')),
            f'{repository} returned incomplete review branch identities')
    # GitHub keeps reviews from deleted repositories, whose head.repo is null.
    if source is None:
        return None
    require(isinstance(source, dict) and text(source.get('full_name')),
            f'{repository} returned a review without source repository identity')
    try:
        origin = trackers.parse(f'gh://{source["full_name"]}')
    except ValueError as error:
        raise hosts.HostError(f'checkpoint: {repository} returned an invalid review source repository') from error
    if selected:
        require(isinstance(head.get('sha'), str) and SHA.fullmatch(head['sha']),
                f'{repository}#{number} has incomplete branch data')
        expected = f'https://github.com/{repository.path}/pull/{number}'
        require(isinstance(row.get('html_url'), str) and row['html_url'].lower() == expected.lower(),
                f'{repository}#{number} has another pull request URL')
    return {'repository': str(repository), 'number': number, 'url': row.get('html_url'), 'base': base['ref'],
            'head': head['ref'], 'head_sha': head.get('sha'), 'head_repository': str(origin), 'stack': row.get('stack')}


def identity(row):
    return row['repository'].lower(), row['number']


def stack_info(value, label):
    require(isinstance(value, dict) and all(positive(value.get(k)) for k in ('id', 'number', 'position', 'size'))
            and value['position'] <= value['size'], f'{label} has invalid native stack metadata')
    return {key: value[key] for key in ('id', 'number', 'position', 'size')}


def native_stack(repository, row, cache):
    """Use the same native stack endpoint and identity checks as worktrees.pr_merge, without merge checks."""
    info = stack_info(row['stack'], f'{repository}#{row["number"]}')
    key = repository, info['number']
    if key not in cache:
        stack = read(repository, f'repos/{quote(repository.path, safe="/")}/stacks/{info["number"]}')
        members, base = stack.get('pull_requests'), stack.get('base')
        require(positive(stack.get('id')) and positive(stack.get('number'))
                and stack['id'] == info['id'] and stack['number'] == info['number']
                and isinstance(base, dict) and text(base.get('ref')) and isinstance(members, list)
                and len(members) == info['size'], f'{repository} native stack membership changed')
        seen = set()
        for position, member in enumerate(members, 1):
            require(isinstance(member, dict) and positive(member.get('number'))
                    and member['number'] not in seen and member.get('state') in ('open', 'closed')
                    and isinstance(member.get('head'), dict) and isinstance(member['head'].get('sha'), str)
                    and SHA.fullmatch(member['head']['sha']), f'{repository} has unreadable native stack members')
            seen.add(member['number'])
            if member.get('stack') is not None:
                expected = {**info, 'position': position}
                require(stack_info(member['stack'], str(repository)) == expected,
                        f'{repository} native stack positions disagree')
        cache[key] = stack
    stack = cache[key]
    members = stack['pull_requests']
    require(stack['id'] == info['id'] and len(members) == info['size'],
            f'{repository} native stack metadata changed')
    member = members[info['position'] - 1]
    require(member['number'] == row['number'] and member['head']['sha'] == row['head_sha']
            and member['state'] == 'open', f'{repository} native stack changed while it was read')
    row['stack'] = info
    return [(str(repository).lower(), member['number']) for member in members if member['state'] == 'open']


def github(repository, known, branches, stacks):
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
            row = github_row(raw, repository)
            detail = read(repository, f'{endpoint}/{number}')
            fresh = github_row(detail, repository)
            require(fresh is not None and detail['state'] == 'open'
                    and {k: v for k, v in fresh.items() if k != 'stack'}
                    == {k: v for k, v in row.items() if k != 'stack'}
                    and ('stack' not in raw or raw['stack'] == fresh['stack']),
                    f'{repository}#{number} changed while it was read')
            row = fresh
            if row['stack'] is not None:
                native_stack(repository, row, stacks)
        found.append(row)
    return found


def gitlab_projects(repositories):
    projects = {}
    for repository in repositories:
        if repository.scheme != 'glab':
            continue
        row = read(repository, f'projects/{quote(repository.path, safe="")}')
        require(positive(row.get('id')) and text(row.get('path_with_namespace'))
                and row['path_with_namespace'].lower() == repository.key
                and isinstance(row.get('web_url'), str)
                and row['web_url'].lower() == f'https://gitlab.com/{repository.path}'.lower(),
                f'{repository} returned another project identity')
        require(row['id'] not in projects or projects[row['id']] == repository,
                f'{repository} has a duplicate project identity')
        projects[row['id']] = repository
    return projects


def gitlab(repository, projects, branches):
    endpoint = f'projects/{quote(repository.path, safe="")}/merge_requests?state=opened&scope=all&per_page=100'
    found, seen = [], set()
    for raw in read(repository, endpoint, pages=True):
        number, source, target = raw.get('iid'), raw.get('source_project_id'), raw.get('target_project_id')
        require(positive(number) and positive(source) and positive(target) and projects.get(target) == repository
                and raw.get('state') in ('opened', 'closed', 'merged'), f'{repository} returned an invalid merge request')
        require(number not in seen, f'{repository} repeated a merge request across pages')
        seen.add(number)
        require(text(raw.get('source_branch')) and text(raw.get('target_branch')),
                f'{repository} returned incomplete review branch identities')
        if raw['state'] == 'opened' and source in projects:
            if raw['source_branch'] in branches:
                require(isinstance(raw.get('sha'), str) and SHA.fullmatch(raw['sha']),
                        f'{repository}#{number} has incomplete branch data')
                expected = f'https://gitlab.com/{repository.path}/-/merge_requests/{number}'
                require(isinstance(raw.get('web_url'), str) and raw['web_url'].lower() == expected.lower(),
                        f'{repository}#{number} has another merge request URL')
            found.append({'repository': str(repository), 'number': number, 'url': raw.get('web_url'),
                          'base': raw['target_branch'], 'head': raw['source_branch'], 'head_sha': raw.get('sha'),
                          'head_repository': str(projects[source]), 'stack': None})
    return found


def ordered(rows, stacks, branches, repositories):
    """Stable topological order; nonlocal branch ancestors constrain order but are not returned."""
    nodes = {identity(row): row for row in rows}
    require(len(nodes) == len(rows), 'duplicate review identities')
    known = {str(repository).lower() for repository in repositories}
    for (repository, _), stack in stacks.items():
        for position, member in enumerate(stack['pull_requests'], 1):
            key = str(repository).lower(), member['number']
            head = member['head']
            source = head.get('repo')
            name = source.get('full_name') if isinstance(source, dict) else None
            require(('ref' not in head or text(head['ref'])) and (source is None or text(name)),
                    f'{repository} native stack member has invalid head identity')
            source_uri = f'gh://{name}'.lower() if text(name) else None
            if member['state'] == 'open' and head.get('ref') in branches and source_uri in known:
                require(key in nodes and nodes[key]['head'] in branches,
                        f'{repository} native stack names an open local pull missing from the list')
            row = nodes.get(key)
            if row is None or row['head'] not in branches:
                continue
            expected = {'id': stack['id'], 'number': stack['number'], 'position': position,
                        'size': len(stack['pull_requests'])}
            # A different pull can reveal membership that this pull denied. Check
            # all observations together, including an explicit or absent null stack.
            require(row['stack'] == expected and member['state'] == 'open' and head['sha'] == row['head_sha']
                    and ('ref' not in head or head['ref'] == row['head'])
                    and ('repo' not in head or source_uri == row['head_repository'].lower()),
                    f'{repository} native stack disagrees with pull #{member["number"]}')
    sources = {}
    for key, row in nodes.items():
        sources.setdefault((row['head_repository'].lower(), row['head']), []).append(key)
    parents = {}
    for key, row in nodes.items():
        parents[key] = set(sources.get((row['repository'].lower(), row['base']), ()))
    ambiguous = {key for key, values in parents.items() if len(values) > 1}
    for (repository, _), stack in stacks.items():
        chain = [(str(repository).lower(), member['number']) for member in stack['pull_requests']
                 if member['state'] == 'open' and (str(repository).lower(), member['number']) in nodes]
        for lower, upper in zip(chain, chain[1:]):
            parents[upper].add(lower)
    wanted = {key for key, row in nodes.items() if row['head'] in branches}
    relevant, queue = set(wanted), list(wanted)
    while queue:
        key = queue.pop()
        require(key not in ambiguous, 'selected review dependencies have ambiguous branch parents')
        for parent in parents[key] - relevant:
            relevant.add(parent)
            queue.append(parent)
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
    return result


def collect(repositories, branches):
    """Return selected heads only; other review identities are internal ordering inputs."""
    if not branches:
        return []
    repositories = sorted(set(repositories), key=lambda repository: str(repository).lower())
    known, rows, stacks = set(repositories), [], {}
    projects = gitlab_projects(repositories)
    for repository in repositories:
        rows += (github(repository, known, branches, stacks) if repository.scheme == 'gh'
                 else gitlab(repository, projects, branches))
    return ordered(rows, stacks, branches, known)
