"""The trackers the user approved for a checkout, from the per-machine files. task reads them and never writes."""

from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import tomllib

import trackers


@dataclass
class Entry:
    tracker: trackers.Tracker
    mirrors: list

    def allowed(self):
        return [self.tracker, *self.mirrors]


def files(home):
    return [home / '.claude' / 'tasks.toml',
            Path(os.environ.get('CODEX_HOME') or home / '.codex') / 'tasks.toml']


def key(repo):
    """The main checkout around repo, so linked worktrees share an entry; the directory itself outside a repository."""
    found = subprocess.run(['git', '-C', str(repo), 'rev-parse', '--path-format=absolute', '--git-common-dir'],
                           capture_output=True, text=True)
    common = Path(found.stdout.strip())
    if found.returncode or common.name != '.git':
        return str(Path(repo).resolve())
    return str(common.parent)


def one(file, name):
    """The entry for the checkout in one file, or None."""
    try:
        table = tomllib.loads(file.read_text(encoding='utf-8')).get(name)
        if table is None:
            return None
        tracker = trackers.parse(table.get('tracker'))
        mirror_key = 'approved_mirrors' if 'approved_mirrors' in table else 'mirrors'
        mirrors = table.get(mirror_key, [])
        if not isinstance(mirrors, list):
            raise ValueError(f'{mirror_key} must be a list of trackers')
        return Entry(tracker, [trackers.parse(mirror) for mirror in mirrors])
    except FileNotFoundError:
        return None
    except (ValueError, AttributeError) as error:
        raise ValueError(f'cannot read {file}: {error}') from error


def read(name, paths):
    """The entry for the checkout, joined from every file that has one, or None."""
    found = [(file, entry) for file in paths if (entry := one(file, name))]
    if not found:
        return None
    (first_file, first), *rest = found
    for file, entry in rest:
        if entry.tracker != first.tracker:
            raise ValueError(f'{first_file} and {file} name different trackers for {name}')
        first.mirrors += [mirror for mirror in entry.mirrors if mirror not in first.mirrors]
    return first
