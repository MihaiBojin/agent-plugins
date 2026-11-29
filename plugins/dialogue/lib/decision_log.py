"""The repository's decision log: one file for each thread that closed with a chosen option."""

from datetime import date
from pathlib import Path
import re
import subprocess

LOG_DIR = '.decisions'


def log_dir(cwd=None):
    """The log of the repository around cwd, or None when there is no repository or the log is off."""
    try:
        directory = repository(cwd) / LOG_DIR
    except ValueError:
        return None
    return directory if directory.is_dir() and not (directory / '.disabled').exists() else None


def number(identifier):
    head, *rest = identifier.split('.')
    return '-'.join([head.zfill(3), *rest])


def slug(title):
    return re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:60].rstrip('-') or 'decision'


def text(reference, item, letter):
    # An option chosen before a reopen is an alternative now: the last choice is the answer.
    lost = [option['text'] for key, option in item['options'].items() if key != letter]
    lines = ['---', f'ref: {reference}', '---', '', f'# {item["title"]}', '',
             f'a: {item["options"][letter]["text"]}', *(f'alt: {option}' for option in lost)]
    if item['context']:
        lines.extend(['', 'Context: ' + item['context']])
    if item['body']:
        lines.extend(['', item['body']])
    return '\n'.join(lines) + '\n'


def write(directory, session, identifier, item, letter):
    """Write or rewrite the record of one thread, and return its path relative to the repository."""
    nnn = number(identifier)
    earlier = sorted(directory.glob(f'*/{session}/{nnn}-*.md'))
    # A line someone added, such as issue-key, survives a second choice on the same thread.
    kept = [line for old in earlier[:1]
            for line in old.read_text(encoding='utf-8').split('\n---\n', 1)[0].splitlines()[1:]
            if not line.startswith('ref:')]
    day = earlier[0].parts[-3] if earlier else date.today().isoformat()
    path = directory / day / session / f'{nnn}-{slug(item["title"])}.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    body = text(f'{day}/{session}/{nnn}', item, letter)
    if kept:
        body = body.replace('\n---\n', '\n' + '\n'.join(kept) + '\n---\n', 1)
    path.write_text(body, encoding='utf-8')
    for old in earlier:
        if old != path:
            old.unlink()
    return path.relative_to(directory.parent)


def enable(cwd=None):
    root = repository(cwd)
    directory = root / LOG_DIR
    directory.mkdir(exist_ok=True)
    (directory / '.disabled').unlink(missing_ok=True)
    # git commits no empty directory, so the opt-in needs a file to travel on.
    (directory / '.gitkeep').touch()
    ignored = subprocess.run(['git', 'check-ignore', '-q', f'{LOG_DIR}/.gitkeep'], cwd=root).returncode == 0
    message = f'Decision log on: {directory}'
    if ignored:
        message += f'\nWARNING: git ignores {LOG_DIR}/ here, so no record can be committed. Run git check-ignore -v {LOG_DIR}/.gitkeep to see the rule.'
    return message


def disable(cwd=None):
    directory = repository(cwd) / LOG_DIR
    if not directory.is_dir():
        return f'Decision log off: {directory} does not exist.'
    (directory / '.disabled').write_text('Decision logging is off for this repository. The records stay.\n', encoding='utf-8')
    return f'Decision log off: {directory}/.disabled written; the records stay.'


def repository(cwd=None):
    found = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=cwd, capture_output=True, text=True)
    if found.returncode:
        raise ValueError('not a git repository; a decision record is committed with the work it belongs to')
    return Path(found.stdout.strip())
