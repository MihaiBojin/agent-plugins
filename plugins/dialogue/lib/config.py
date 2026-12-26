"""Dialogue's configuration: the nearest .dialogue.toml from the working directory upward, over ~/.dialogue.toml."""

from pathlib import Path
import re
import tomllib

import communication

NAME = '.dialogue.toml'
STYLES = {'plain': 'plain', 'ste': 'ste-inspired'}
SIGNALS = {'off': 'no markers', 'intent': 'sender-intent labels', 'full': 'intent and response-status labels'}

# Each key: its default, the values it accepts (None for true or false) and what it does.
KEYS = {
    'enabled': (False, None, 'Apply dialogue in sessions started under this file.'),
    'comms': ('pyramid', None, 'Communication profile that sets the reply guidelines.'),
    'style': ('plain', tuple(STYLES), 'Technical writing standard.'),
    'signals': ('off', tuple(SIGNALS), 'Communication markers.'),
    'threads': (True, None, 'Track decisions as numbered threads saved for the session.'),
    'focus': (True, None, 'Finish the active thread before presenting unrelated ones; needs threads.'),
    'compact': (True, None, 'Show only the relevant threads and count the others; needs threads.'),
    'decisions': (False, None, 'Record each thread closed with a choice, where decisions_to says.'),
    'decisions_to': ('repo', ('repo', 'tracker'), 'Where decisions records a thread: .decisions/ at the repository '
                     'root, or a closed issue in tracker. Without tracker, the private one that tasks.toml approves.'),
    'tracker': (None, ('owner/repo', 'glab://group/project'), 'Where threads and decisions are filed as issues. '
                'Dialogue asks before it files outside the project\'s own repository.'),
    'trusted_repos': ([], ('a list of trackers',), f'Trackers that are filed in without that question. Only ~/{NAME} '
                      'can set it.'),
}


def tracker_uri(value):
    """owner/repo on GitHub, gh://owner/repo or glab://group/project, as a URI. None when it is none of them."""
    found = re.fullmatch(r'(?:(gh|glab)://)?([\w.-]+(?:/[\w.-]+)+)', value) if isinstance(value, str) else None
    scheme, path = (found[1] or 'gh', found[2]) if found else (None, '')
    return f'{scheme}://{path}' if found and (scheme == 'glab' or path.count('/') == 1) else None


def user_file():
    return Path.home().resolve() / NAME


def find(cwd=None):
    start = Path(cwd or Path.cwd()).resolve()
    return next((directory / NAME for directory in (start, *start.parents) if (directory / NAME).is_file()), None)


def read(path):
    try:
        with path.open('rb') as stream:
            data = validate(tomllib.load(stream))
        if 'trusted_repos' in data and path != user_file():
            raise ValueError(f'only ~/{NAME} can set trusted_repos')
        return data
    except (OSError, ValueError) as error:
        raise ValueError(f'cannot read {path}: {error}') from error


def load(cwd=None):
    """The settings and the file that decides them: the nearest file, over the user file for each key it leaves
    out. The guidelines table merges by its own keys. Without either file, dialogue is off."""
    user, nearest = user_file(), find(cwd)
    settings = {key: spec[0] for key, spec in KEYS.items()} | {'guidelines': {}}
    for path in dict.fromkeys(level for level in (user if user.is_file() else None, nearest) if level):
        data = read(path)
        settings['guidelines'] |= data.pop('guidelines', {})
        settings.update(data)
    return settings, nearest or (user if user.is_file() else None)


def preflight():
    """Create ~/.dialogue.toml with enabled = true when it is missing; leave an existing file as it is."""
    path = user_file()
    try:
        with path.open('x', encoding='utf-8') as stream:
            stream.write('# The keys and the values each accepts: dialogue help\nenabled = true\n')
        return f'Created {path} with enabled = true. Dialogue applies from the next session.'
    except FileExistsError:
        pass
    try:
        settings, _ = load(path.parent)
    except ValueError as error:
        return f'WARNING: dialogue {error}. Dialogue is off until the file is fixed.'
    if not settings['enabled']:
        return f'WARNING: {path} exists and does not set enabled = true, so dialogue is off. Set enabled = true to turn it on.'
    return f'{path} exists and enables dialogue. Nothing changed.'


def validate(data):
    ids = {entry['id'] for entry in communication.catalog()[0]}
    for key, value in data.items():
        if key == 'guidelines':
            if not isinstance(value, dict) or any(k not in ids or type(v) is not bool for k, v in value.items()):
                raise ValueError('guidelines must map guideline IDs to true or false')
            continue
        if key not in KEYS:
            raise ValueError(f'unknown key: {key}')
        if key == 'tracker':
            data[key] = tracker_uri(value)
            if not data[key]:
                raise ValueError('tracker must be owner/repo, gh://owner/repo or glab://group/project')
            continue
        if key == 'trusted_repos':
            data[key] = [tracker_uri(item) for item in value] if isinstance(value, list) else [None]
            if None in data[key]:
                raise ValueError('trusted_repos must be a list of trackers such as ["owner/repo"]')
            continue
        accepted = communication.names() if key == 'comms' else KEYS[key][1]
        if accepted is None and type(value) is not bool:
            raise ValueError(f'{key} must be true or false')
        if accepted is not None and value not in accepted:
            raise ValueError(f'{key} must be one of: ' + ', '.join(accepted))
    return data


def reference():
    """Every key with its default and accepted values, and every guideline ID: what help prints."""
    guidelines, profiles = communication.catalog()
    languages = communication.language_standards()
    lines = [f'# Dialogue configuration: {NAME}',
             f'Dialogue reads the nearest {NAME} from the working directory upward. ~/{NAME} supplies each key '
             'that file leaves out. Without either file, it is off.', '',
             '| Key | Default | Values | Meaning |', '| --- | --- | --- | --- |']
    for key, (default, accepted, meaning) in KEYS.items():
        values = communication.names() if key == 'comms' else accepted or ('true', 'false')
        shown = (str(default).lower() if isinstance(default, bool) else f'"{default}"') if default else (
            'false' if default is False else 'none')
        lines.append(f'| {key} | {shown} | {", ".join(values)} | {meaning} |')
    lines.extend(['', 'comms:', *(f'- {name}: {item["description"]}' for name, item in profiles.items()),
                  'style:', *(f'- {name}: {languages[internal]["description"]}' for name, internal in STYLES.items()),
                  'signals:', *(f'- {name}: {meaning}' for name, meaning in SIGNALS.items()),
                  '', '[guidelines] turns one guideline on or off over the profile, as id = true or false:',
                  *(f'- {entry["id"]} ({entry["type"]}): {entry["name"]}' for entry in guidelines)])
    return '\n'.join(lines)
