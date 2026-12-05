"""The link lines at the top of an issue body: Mirrors names an original, Mirrored-by names a copy."""

import re

import trackers

LINE = re.compile(r'^(Mirrors|Mirrored-by): (.*?)\r?\n?$')


def block(body):
    """The link lines that open the body, and the rest of it."""
    lines = re.findall(r'[^\n]*\n|[^\n]+', body)  # str.splitlines also splits where a host shows one line
    count = next((index for index, line in enumerate(lines) if not LINE.match(line)), len(lines))
    return lines[:count], ''.join(lines[count:])


def parse(body, holder):
    """(mirrors, mirrored_by) as lists of (tracker, number). holder is the tracker of the issue with this body."""
    found = {'Mirrors': [], 'Mirrored-by': []}
    for line in block(body)[0]:
        name, value = LINE.match(line).groups()
        try:
            found[name].append(trackers.parse_ref(value.strip(), holder))
        except ValueError:
            pass  # a line a person wrote by hand; nothing to follow
    return found['Mirrors'], found['Mirrored-by']


def add(body, name, value):
    """The body with the link line added, unless it is there already. The text below the lines keeps its bytes."""
    lines, rest = block(body)
    if any(LINE.match(line).groups() == (name, value) for line in lines):
        return body
    if not lines:
        return f'{name}: {value}\n\n{body}'
    head = ''.join(lines)
    if not head.endswith('\n'):
        head += '\n'
    return f'{head}{name}: {value}\n{rest}'
