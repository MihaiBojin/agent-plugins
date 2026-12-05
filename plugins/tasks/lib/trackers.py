"""Tracker URIs, as toolfile defines them, and the order in which a task picks one."""

from dataclasses import dataclass, field
import re

HOSTS = {'github.com': 'gh', 'ssh.github.com': 'gh', 'gitlab.com': 'glab'}


class UnsupportedHost(ValueError):
    """A remote on a host with no tracker scheme, as opposed to a remote URL that cannot be read."""


@dataclass(frozen=True)
class Tracker:
    scheme: str
    path: str = field(compare=False)
    key: str = field(init=False, repr=False)

    def __post_init__(self):
        object.__setattr__(self, 'key', self.path.lower())

    def __str__(self):
        return f'{self.scheme}://{self.path}'


def parse(uri):
    """A tracker URI such as gh://owner/repo or glab://group/subgroup/project."""
    if not isinstance(uri, str):
        raise ValueError(f'a tracker must be a string such as gh://owner/repo, not {uri!r}')
    scheme, sep, path = uri.partition('://')
    if not sep:
        raise ValueError(f'{uri!r} is not a tracker URI such as gh://owner/repo')
    if scheme not in HOSTS.values():
        raise ValueError(f'the tracker scheme {scheme!r} is not supported; use gh:// or glab://')
    parts = path.split('/')
    if len(parts) < 2 or '' in parts or (scheme == 'gh' and len(parts) != 2):
        raise ValueError(f'{uri!r} does not name a repository')
    return Tracker(scheme, path)


def parse_issue(uri):
    """An issue URI such as gh://owner/repo#123, as (tracker, number)."""
    tracker, sep, number = uri.partition('#')
    if not sep or not number.isdigit():
        raise ValueError(f'{uri!r} does not name an issue such as gh://owner/repo#123')
    return parse(tracker), int(number)


def issue_url(tracker, number):
    if tracker.scheme == 'gh':
        return f'https://github.com/{tracker.path}/issues/{number}'
    return f'https://gitlab.com/{tracker.path}/-/issues/{number}'


def ref(tracker, number, holder):
    """How an issue in the holder tracker names another issue: the host's short form, or a URL across hosts."""
    if tracker.scheme == holder.scheme:
        return f'{tracker.path}#{number}'
    return issue_url(tracker, number)


def parse_ref(text, holder):
    """The issue that a link value names: owner/repo#N on the holder's host, an issue URL, or a tracker URI."""
    url = re.match(r'^https://(?:github\.com/(.+?)/issues|gitlab\.com/(.+?)/-/issues)/(\d+)$', text)
    if url:
        github, gitlab, number = url.groups()
        return parse(f'gh://{github}' if github else f'glab://{gitlab}'), int(number)
    return parse_issue(text if '://' in text else f'{holder.scheme}://{text}')


def from_remote(url):
    """The tracker of a git remote URL on github.com or gitlab.com."""
    found = re.match(r'^(?:[a-z+]+://)?(?:[^@/]+@)?([^/:]+)(?::\d+/|[:/])(.+?)(?:\.git)?/?$', url)
    if not found:
        raise ValueError(f'cannot read the remote URL {url!r}')
    host, path = found.groups()
    host = host.lower()
    if host not in HOSTS:
        raise UnsupportedHost(f'the origin remote is on {host}, which has no supported tracker')
    return parse(f'{HOSTS[host]}://{path}')


def internal_tracker(config):
    value = config.get('internal_issue_tracker')
    return parse(value) if value else None


def project_tracker(config, origin):
    """issue_tracker, else the origin remote's tracker. Never the internal tracker."""
    if config.get('issue_tracker'):
        return parse(config['issue_tracker'])
    return from_remote(origin) if origin else None


def default_tracker(config, origin):
    """Where a plain task goes: issue_tracker, else internal_issue_tracker, else origin (toolfile rule 18)."""
    if config.get('issue_tracker'):
        return parse(config['issue_tracker'])
    return internal_tracker(config) or (from_remote(origin) if origin else None)
