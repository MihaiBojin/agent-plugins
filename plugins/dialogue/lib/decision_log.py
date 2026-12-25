"""The repository's decision log: one file for each thread that closed with a chosen option."""

from datetime import date
from pathlib import Path
import re
import subprocess

LOG_DIR = '.decisions'


def directory(cwd=None):
    """.decisions/ at the root of the git repository around cwd, or None outside a repository."""
    found = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=cwd, capture_output=True, text=True)
    return None if found.returncode else Path(found.stdout.strip()) / LOG_DIR


def number(identifier):
    head, *rest = identifier.split('.')
    return '-'.join([head.zfill(3), *rest])


def slug(title):
    return re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:60].rstrip('-') or 'decision'


def answer(item, letter):
    """The choice, its reason and the options that lost, then the thread's context and body."""
    # An option chosen before a reopen is an alternative now: the last choice is the answer.
    # A recommendation the user overruled is marked, or the body's case for it reads as the case for the answer.
    lost = [('(recommended) ' if option.get('recommended') else '') + option['text']
            for key, option in item['options'].items() if key != letter]
    lines = [f'a: {item["options"][letter]["text"]}', *([f'why: {item["why"]}'] if item.get('why') else []),
             *(f'alt: {option}' for option in lost)]
    if item['context']:
        lines.extend(['', 'Context: ' + item['context']])
    if item['body']:
        lines.extend(['', item['body']])
    return '\n'.join(lines) + '\n'


def text(reference, item, letter):
    return f'---\nref: {reference}\n---\n\n# {item["title"]}\n\n' + answer(item, letter)


def write(directory, session, identifier, item, letter):
    """Write or rewrite the record of one thread, and return its path relative to the repository."""
    nnn = number(identifier)
    earlier = sorted(directory.glob(f'*/{session}/{nnn}-*.md'))
    # A line someone added survives a second choice on the same thread. The thread's issue sets issue-key.
    kept = [line for old in earlier[:1]
            for line in old.read_text(encoding='utf-8').split('\n---\n', 1)[0].splitlines()[1:]
            if not line.startswith('ref:') and not (item.get('issue') and line.startswith('issue-key:'))]
    if item.get('issue'):
        kept.insert(0, 'issue-key: ' + item['issue'])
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
