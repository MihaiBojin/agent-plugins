"""Dialogue's configuration: the nearest .dialogue.toml from the working directory upward."""

from pathlib import Path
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
    'decisions': (False, None, 'Write each thread closed with a choice to .decisions/ at the repository root.'),
}


def find(cwd=None):
    start = Path(cwd or Path.cwd()).resolve()
    return next((directory / NAME for directory in (start, *start.parents) if (directory / NAME).is_file()), None)


def load(cwd=None):
    """The settings and the file they came from. Without a file, dialogue is off."""
    path = find(cwd)
    settings = {key: spec[0] for key, spec in KEYS.items()} | {'guidelines': {}}
    if path is None:
        return settings, None
    try:
        with path.open('rb') as stream:
            data = tomllib.load(stream)
        settings.update(validate(data))
    except (OSError, ValueError) as error:
        raise ValueError(f'cannot read {path}: {error}') from error
    return settings, path


def preflight():
    """Create ~/.dialogue.toml with enabled = true when it is missing; leave an existing file as it is."""
    path = Path.home() / NAME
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
             f'Dialogue reads the nearest {NAME} from the working directory upward. Without one, it is off.', '',
             '| Key | Default | Values | Meaning |', '| --- | --- | --- | --- |']
    for key, (default, accepted, meaning) in KEYS.items():
        values = communication.names() if key == 'comms' else accepted or ('true', 'false')
        shown = str(default).lower() if isinstance(default, bool) else f'"{default}"'
        lines.append(f'| {key} | {shown} | {", ".join(values)} | {meaning} |')
    lines.extend(['', 'comms:', *(f'- {name}: {item["description"]}' for name, item in profiles.items()),
                  'style:', *(f'- {name}: {languages[internal]["description"]}' for name, internal in STYLES.items()),
                  'signals:', *(f'- {name}: {meaning}' for name, meaning in SIGNALS.items()),
                  '', '[guidelines] turns one guideline on or off over the profile, as id = true or false:',
                  *(f'- {entry["id"]} ({entry["type"]}): {entry["name"]}' for entry in guidelines)])
    return '\n'.join(lines)
