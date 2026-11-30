"""~/.toolfile on its own. The SDK drops issue_tracker from it (toolfile rule 17), so the lint reads it here."""

import tomllib

WARNING = ('~/.toolfile sets issue_tracker, which belongs to a repository and is ignored here. '
           'Set internal_issue_tracker for your own default.')


def read(home):
    path = home / '.toolfile'
    try:
        return tomllib.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ValueError(f'{path}: {error}') from error


def warnings(user):
    return [WARNING] if 'issue_tracker' in user else []


def confirm_public_copy(user):
    """Read from the user file only: a committed repository file must not turn approval off."""
    table = user.get('tasks', {})
    if not isinstance(table, dict):
        raise ValueError('~/.toolfile: tasks must be a [tasks] table')
    value = table.get('confirm_public_copy', True)
    if not isinstance(value, bool):
        raise ValueError('~/.toolfile: [tasks] confirm_public_copy must be true or false')
    return value
