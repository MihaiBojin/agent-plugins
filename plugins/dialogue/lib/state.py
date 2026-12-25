"""Each session's threads as validated JSON, serialized across processes and replaced atomically."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import tempfile
import time

MISSING = object()
KEYS = {'version', 'client', 'session', 'active', 'threads'}


def unique_keys(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f'duplicate JSON key: {key}')
        value[key] = item
    return value


def read_json(path):
    try:
        with path.open(encoding='utf-8') as stream:
            return json.load(stream, object_pairs_hook=unique_keys)
    except FileNotFoundError:
        return MISSING
    except (ValueError, UnicodeError) as error:
        raise ValueError(f'cannot read {path}: {error}; state was not reset') from error


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix='.dialogue-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def state_root():
    configured = os.environ.get('DIALOGUE_STATE_DIR')
    if configured:
        return Path(configured).expanduser().resolve()
    base = Path(os.environ.get('XDG_STATE_HOME', str(Path.home() / '.local' / 'state')))
    return base / 'dialogue'


@contextmanager
def locked(root):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (root / '.lock').open('a+b') as stream:
        if os.name == 'nt':
            import msvcrt
            stream.seek(0, os.SEEK_END)
            if stream.tell() == 0:
                stream.write(b'0')
                stream.flush()
            lock = lambda: msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            unlock = lambda: msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            lock = lambda: fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            unlock = lambda: fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
        deadline = time.monotonic() + 10
        while True:
            try:
                stream.seek(0)
                lock()
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise ValueError('state lock timed out; another dialogue command is still running')
                time.sleep(0.02)
        try:
            yield
        finally:
            stream.seek(0)
            unlock()


class Store:
    def __init__(self, client, session):
        if client not in ('claude', 'codex'):
            raise ValueError('client must be claude or codex')
        if not isinstance(session, str) or not session or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}', session):
            raise ValueError('a valid session ID is required; never guess a session ID')
        self.root = state_root()
        self.path = self.root / 'sessions' / client / f'{session}.json'
        self.client, self.session = client, session

    def read(self):
        data = read_json(self.path)
        if data is MISSING:
            return {'version': 1, 'client': self.client, 'session': self.session, 'active': None, 'threads': {}}
        from threads import validate_threads
        if isinstance(data, dict):
            # Settings live in .dialogue.toml; a session saved by an earlier release still carries a copy.
            data.pop('settings', None)
        if (not isinstance(data, dict) or set(data) - {'task'} != KEYS
                or data.get('version') != 1
                or data.get('client') != self.client or data.get('session') != self.session):
            raise ValueError(f'invalid session state: {self.path}; state was not reset')
        validate_threads(data)
        return data

    def change(self, action):
        with locked(self.root):
            data = self.read()
            result = action(data)
            save_json(self.path, data)
            return data, result
