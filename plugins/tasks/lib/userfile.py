"""The user's own defaults: top-level keys in tasks.toml, in the directory of each agent. No repository sets them."""

import tomllib


def read(files):
    """The top-level keys of every file, the first file winning. The tables are the checkouts, which allowlist reads."""
    merged = {}
    for file in files:
        try:
            values = tomllib.loads(file.read_text(encoding='utf-8'))
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as error:
            raise ValueError(f'cannot read {file}: {error}') from error
        merged = {key: value for key, value in values.items() if not isinstance(value, dict)} | merged
    return merged


def confirm_public_copy(user):
    value = user.get('confirm_public_copy', True)
    if not isinstance(value, bool):
        raise ValueError('confirm_public_copy in tasks.toml must be true or false')
    return value
