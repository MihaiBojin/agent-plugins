"""Local checkpoint facts. No fetch, index refresh, audit log, cache or approval writes."""

from contextlib import chdir
import os
from pathlib import Path
import subprocess

from worktrees import repo as worktrees_repo
from worktrees.errors import GitError, Refused

import checkpoint_pulls
import trackers

TIMEOUT = 60


def git(repo, *args, ok=(0,), input=None):
    """Keep Git reads local, noninteractive and byte-preserving, even for unusual paths."""
    command = ['git', '--no-optional-locks', '-c', 'core.fsmonitor=false',
               '-c', 'core.untrackedCache=false', '-C', str(repo), *args]
    try:
        source = {'stdin': subprocess.DEVNULL} if input is None else {'input': input.encode('utf-8', 'surrogateescape')}
        done = subprocess.run(command, capture_output=True, timeout=TIMEOUT, **source,
                              env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_NO_LAZY_FETCH': '1',
                                   'GIT_TERMINAL_PROMPT': '0', 'GIT_NO_REPLACE_OBJECTS': '1'})
    except subprocess.TimeoutExpired as error:
        raise ValueError(f'checkpoint: git {args[0]} in {repo} gave no answer in {TIMEOUT} seconds') from error
    if done.returncode not in ok:
        reason = done.stderr.decode('utf-8', 'surrogateescape').strip()
        raise ValueError(f'checkpoint: git {args[0]} in {repo} failed: {reason}')
    return done.stdout.decode('utf-8', 'surrogateescape')


def check_environment(repo):
    """An explicit --repo must select the checkout and its approval, never a caller's alternate index/repo."""
    local = set(git(repo, 'rev-parse', '--local-env-vars').split('\n')) | {'GIT_NAMESPACE'}
    overrides = sorted(name for name in local if name != 'GIT_NO_REPLACE_OBJECTS' and os.environ.get(name))
    if overrides:
        raise ValueError(f'checkpoint: unset {", ".join(overrides)} so --repo selects the repository and index')


def offline(repo):
    """The reused version guard also covers older Git releases that can ignore lazy-fetch suppression."""
    try:
        # This library helper follows cwd. The CLI has no worker threads, and chdir restores it on failure.
        with chdir(repo):
            worktrees_repo.require_offline_git()
    except (GitError, Refused) as error:
        raise ValueError(f'checkpoint: {error}') from error


def status_safety(repo, seen):
    """Status can execute clean/process filters, including in submodules. Refuse active external filters."""
    repo = Path(repo).resolve()
    if repo in seen:
        return
    seen.add(repo)
    offline(repo)
    records = git(repo, 'ls-files', '--stage', '-z')
    tracked, submodules = set(), set()
    for record in records.split('\0'):
        if record:
            metadata, _, path = record.partition('\t')
            tracked.add(path)
            if metadata.startswith('160000 '):
                submodules.add(path)
    # Keep the last value of each key, so an empty local setting disables a global filter.
    settings = {}
    for record in git(repo, 'config', '--null', '--get-regexp', r'^filter\..*\.(clean|process)$', ok=(0, 1)).split('\0'):
        if record:
            key, _, value = record.partition('\n')
            settings[key] = value
    # git-lfs clean only adds content-addressed objects to its own cache, so LFS repositories stay readable.
    active = {key[len('filter.'):].rsplit('.', 1)[0] for key, value in settings.items() if value} - {'lfs'}
    if active and tracked:
        attributes = git(repo, 'check-attr', '-z', '--stdin', 'filter',
                         input=''.join(path + '\0' for path in sorted(tracked))).split('\0')
        for at in range(0, len(attributes) - 1, 3):
            path, _, driver = attributes[at:at + 3]
            if driver in active:
                raise ValueError(f'checkpoint: {repo / path} uses an external clean/process filter; '
                                 'read-only status cannot execute it')
    for path in sorted(submodules):
        child = repo / path
        if (child / '.git').exists():
            status_safety(child, seen)


def branches(repo, selected=None, unborn=()):
    """Count only selected branches, using pinned refs so tags and moving refs cannot pick a side."""
    records = git(repo, 'for-each-ref', '--format=%(refname)%00%(objectname)%00%(upstream)')
    refs = {}
    for line in records.split('\n'):
        if line:
            name, sha, upstream = line.split('\0')
            refs[name] = sha, upstream
    names = {ref.removeprefix('refs/heads/') for ref in refs if ref.startswith('refs/heads/')} | set(unborn)
    if selected is not None:
        missing = selected - names
        if missing:
            raise ValueError(f'checkpoint: selected local branch does not exist: {sorted(missing)[0]!r}')
        names = selected
    found = []
    for ref, (sha, upstream) in sorted(refs.items()):
        if not ref.startswith('refs/heads/'):
            continue
        name = ref.removeprefix('refs/heads/')
        if name not in names:
            continue
        state = 'present' if upstream in refs else 'missing' if upstream else 'none'
        count = None
        if state != 'missing':
            exclude = [f'^{refs[upstream][0]}'] if upstream else []
            count = int(git(repo, 'rev-list', '--count', sha, *exclude, '--').strip())
        if state != 'present' or count:
            found.append({'name': name, 'head_sha': sha, 'upstream': upstream or None,
                          'upstream_status': state, 'commits': count})
    return found, names


def filenames(status):
    """Porcelain v1 -z has a second pathname after a rename/copy: destination, then source."""
    names, records = set(), iter(status.split('\0'))
    for record in records:
        if not record:
            continue
        if len(record) < 4 or record[2] != ' ':
            raise ValueError('checkpoint: unreadable Git status record')
        names.add(record[3:])
        if 'R' in record[:2] or 'C' in record[:2]:
            original = next(records, '')
            if not original:
                raise ValueError('checkpoint: rename/copy has no source path')
            names.add(original)
    return sorted(names)


def inventory(repo, common, root=None):
    """Filter worktrees' NUL-safe inventory before status; its CLI would start an audit log."""
    try:
        rows = worktrees_repo.worktrees(repo)
    except (GitError, Refused) as error:
        raise ValueError(f'checkpoint: {error}') from error
    found, dirty = [], []
    checked = set()
    for row in sorted(rows, key=lambda row: (not row.main, row.path)):
        if 'bare' in row.flags:
            continue
        path = Path(row.path)
        if root is not None and path.resolve() != root:
            continue
        record = {'path': row.path, 'branch': row.branch or None,
                  'head_sha': row.sha if row.sha and set(row.sha) != {'0'} else None,
                  'main': row.main, 'flags': sorted(row.flags)}
        if 'prunable' in row.flags:
            # Its directory is gone, so there is no status to read; the flag reports it.
            found.append(record)
            continue
        # A stale registration can point into an unrelated checkout, not just a missing directory.
        registered_root = git(path, 'rev-parse', '--show-toplevel').removesuffix('\n')
        shared = git(path, 'rev-parse', '--path-format=absolute', '--git-common-dir').removesuffix('\n')
        if Path(registered_root).resolve() != path.resolve() or Path(shared).resolve() != common:
            raise ValueError(f'checkpoint: worktree {path} no longer belongs to this repository')
        status_safety(path, checked)
        found.append(record)
        files = filenames(git(path, 'status', '--porcelain=v1', '-z', '--untracked-files=all',
                              '--ignore-submodules=none', '--ignored=no'))
        if files:
            dirty.append({'path': row.path, 'files': files})
    if not found:
        raise ValueError('checkpoint: the selected worktree is no longer registered in this repository')
    return found, dirty


def repositories(repo):
    """Code remotes, independent of the approved issue tracker. Never put credential-bearing URLs in JSON."""
    found, warnings = set(), []
    for name in git(repo, 'remote').split('\n'):
        if not name:
            continue
        remote = git(repo, 'remote', 'get-url', '--', name).removesuffix('\n')
        try:
            found.add(trackers.from_remote(remote))
        except ValueError:
            if not warnings:
                warnings.append('Some fetch remotes use unsupported hosts or URLs; their pull requests were not queried.')
    if not found:
        warnings.append('No supported GitHub/GitLab fetch remote; pull requests were not queried.')
    return sorted(found, key=str), warnings


def collect(repo, *, extra_branches=(), include_all=False):
    """Inspect an explicit scope; discovering a branch or worktree never selects it implicitly."""
    if include_all and extra_branches:
        raise ValueError('checkpoint: --all cannot be combined with --branch')
    check_environment(repo)
    if git(repo, 'rev-parse', '--is-inside-work-tree').strip() != 'true':
        raise ValueError('checkpoint: --repo must be inside a non-bare worktree')
    if git(repo, 'rev-parse', '--is-shallow-repository').strip() == 'true':
        raise ValueError('checkpoint: shallow history cannot give exact commit counts; no fetch was performed')
    offline(repo)
    common = Path(git(repo, 'rev-parse', '--path-format=absolute', '--git-common-dir').removesuffix('\n')).resolve()
    root = Path(git(repo, 'rev-parse', '--show-toplevel').removesuffix('\n')).resolve()
    worktrees, dirty = inventory(repo, common, None if include_all else root)
    current = {row['branch'] for row in worktrees if row['branch'] is not None}
    unborn = {row['branch'] for row in worktrees if row['branch'] is not None and row['head_sha'] is None}
    unpublished, names = branches(repo, None if include_all else current | set(extra_branches), unborn)
    remotes, warnings = repositories(repo) if names else ([], [])
    scope = {'mode': 'all' if include_all else 'selected', 'branches': sorted(names),
             'worktrees': [row['path'] for row in worktrees]}
    pulls, ordering = checkpoint_pulls.collect(remotes, names)
    return {'schema_version': 1, 'scope': scope, 'branches': unpublished, 'dirty': dirty,
            'pulls': pulls, 'worktrees': worktrees, 'warnings': warnings + ordering}
