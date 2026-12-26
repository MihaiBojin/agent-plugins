"""Thread IDs and transitions. Closed IDs and spent letters remain recorded."""

import re


ISSUE = re.compile(r'(?:gh|glab)://[^\s#]+#[1-9][0-9]*')

# What the user can type at the start of a line. policy/threads.md tells the agent how to act on each.
MARKERS = {
    '`+ subject`': 'Open a thread',
    '`5+ subject`': 'Open a thread related to 5/, listed right after it',
    '`6a`': 'Choose option a of 6/',
    '`6a why: …`': 'Choose option a of 6/ and record the reason',
    '`6a/$`': 'Reject option a of 6/',
    '`6/ text`': 'Answer 6/ in words',
    '`6/`': 'Reopen 6/ and show its saved context',
    '`6/$`': 'Close 6/',
    '`6#`': 'File 6/ as an issue; the thread stays open',
    '`6#a`, `6a#`': 'File 6/ with the choice, then choose option a',
    '`=/`': 'Go through the open threads one at a time',
    '`=//`': 'List every open thread with its options, no body',
}


def marker_reference():
    """The marker table that help prints."""
    return '\n'.join([
        '# Dialogue markers',
        'Type one at the start of a line. A slash after `+`, `5+` or `6a` is optional. Markers need threads = true.', '',
        '| Marker | Effect |', '| --- | --- |',
        *(f'| {marker} | {effect} |' for marker, effect in MARKERS.items())])


def order(identifier):
    return tuple(int(part) for part in identifier.split('.'))


def validate_threads(data):
    records = data.get('threads')
    if not isinstance(records, dict):
        raise ValueError('invalid thread records; state was not reset')
    siblings = {}
    for identifier, item in records.items():
        if not re.fullmatch(r'[1-9][0-9]*(?:\.[1-9][0-9]*)*', identifier):
            raise ValueError('invalid thread ID')
        if not isinstance(item, dict) or item.get('status') not in ('open', 'closed'):
            raise ValueError('invalid thread status')
        for field in ('title', 'body', 'context'):
            if not isinstance(item.get(field), str):
                raise ValueError(f'invalid thread {field}')
        for field in ('issue', 'decision'):
            if field in item and not (isinstance(item[field], str) and ISSUE.fullmatch(item[field])):
                raise ValueError(f'invalid thread {field}')
        related = item.get('related', '')
        if not isinstance(related, str) or (related and (related not in records or order(related) >= order(identifier))):
            raise ValueError('invalid related thread')
        if not isinstance(item.get('why', ''), str):
            raise ValueError('invalid thread why')
        if not isinstance(item.get('options'), dict):
            raise ValueError('invalid thread options')
        if 'unrecorded' in item and item['unrecorded'] not in item['options']:
            raise ValueError('invalid thread unrecorded')
        if list(item['options']) != [label(index) for index in range(1, len(item['options']) + 1)]:
            raise ValueError('invalid option sequence; state was not reset')
        for key, option in item['options'].items():
            if not re.fullmatch('[a-z]+', key) or not isinstance(option, dict):
                raise ValueError('invalid option')
            if option.get('status') not in ('live', 'chosen', 'rejected', 'closed') or not isinstance(option.get('text'), str):
                raise ValueError('invalid option state')
            if not isinstance(option.get('recommended', False), bool):
                raise ValueError('invalid option recommendation')
        parent = identifier.rpartition('.')[0]
        siblings.setdefault(parent, []).append(int(identifier.rsplit('.', 1)[-1]))
        if parent and (parent not in records or (item['status'] == 'open' and records[parent]['status'] != 'open')):
            raise ValueError('invalid parent thread state')
    for numbers in siblings.values():
        if sorted(numbers) != list(range(1, len(numbers) + 1)):
            raise ValueError('invalid thread sequence; state was not reset')
    if 'task' in data and not (isinstance(data['task'], str) and ISSUE.fullmatch(data['task'])):
        raise ValueError('invalid session task')
    active = data.get('active')
    if active is not None and (not isinstance(active, str) or active not in records or records[active]['status'] != 'open'):
        raise ValueError('invalid active thread')


def record(data, identifier):
    try:
        return data['threads'][identifier]
    except KeyError as error:
        raise ValueError(f'unknown thread: {identifier}') from error


def position(data, identifier):
    related = data['threads'][identifier].get('related', '')
    return (position(data, related) if related else ()) + order(identifier)


def open_ids(data):
    return sorted((k for k, v in data['threads'].items() if v['status'] == 'open'), key=lambda k: position(data, k))


def select_active(data):
    if data['active'] not in open_ids(data):
        data['active'] = next(iter(open_ids(data)), None)


def label(index):
    result = ''
    while index:
        index, remainder = divmod(index - 1, 26)
        result = chr(97 + remainder) + result
    return result


def add(data, title, body='', context='', related=''):
    if not title.strip() or '\n' in title:
        raise ValueError('thread title must be a nonempty single line')
    if '\n' in context:
        raise ValueError('context must be a single line')
    if related:
        record(data, related)
    number = 1
    while str(number) in data['threads']:
        number += 1
    identifier = str(number)
    data['threads'][identifier] = {'title': title, 'body': body, 'context': context, 'status': 'open', 'options': {}, 'related': related}
    select_active(data)
    return show(data, identifier)


def close(data, identifier):
    record(data, identifier)
    changed = []
    for key in sorted(data['threads'], key=order):
        if key == identifier or key.startswith(identifier + '.'):
            item = data['threads'][key]
            if item['status'] == 'open':
                changed.append(key + '/')
            item['status'] = 'closed'
            for option in item['options'].values():
                if option['status'] == 'live':
                    option['status'] = 'closed'
    select_active(data)
    return 'Closed: ' + ', '.join(changed) if changed else 'Thread already closed.'


def reopen(data, identifier):
    record(data, identifier)
    parts = identifier.split('.')
    for size in range(1, len(parts) + 1):
        record(data, '.'.join(parts[:size]))['status'] = 'open'
    select_active(data)
    return show(data, identifier)


def live_options(item):
    """The live options in the order they print: the recommended one, those added after it, then the earlier ones."""
    live = [(key, value) for key, value in item['options'].items() if value['status'] == 'live']
    first = next((index for index, (_, value) in enumerate(live) if value.get('recommended')), 0)
    return live[first:] + live[:first]


def show(data, identifier, details=True):
    item = record(data, identifier)
    lines = ['---', '', f'### {identifier}/ {item["title"]}']
    if item.get('issue'):
        lines.extend(['', 'Issue: ' + item['issue']])
    if item.get('related'):
        lines.extend(['', f'Related: {item["related"]}/'])
    if item['status'] == 'closed':
        lines.extend(['', 'Outcome: ' + outcome(item, identifier)])
        if item.get('why'):
            lines.append('Why: ' + item['why'])
    if item['context']:
        lines.extend(['', 'Context: ' + item['context']])
    options = [f'{identifier}{key}/ ' + ('(recommended) ' if value.get('recommended') else '') + value['text']
               for key, value in live_options(item)]
    if options:
        lines.extend(['', *options])
    if details and item['body']:
        lines.extend(['', item['body']])
    return '\n'.join(lines)


def task_text(data, identifier, letter, session):
    """The title and body of the issue for an open thread that has none yet, with the chosen option when given."""
    item = record(data, identifier)
    if item['status'] != 'open':
        raise ValueError('thread must be open')
    if item.get('issue'):
        raise ValueError(f'thread {identifier} is already filed as {item["issue"]}')
    live = dict(live_options(item))
    if letter and letter not in live:
        raise ValueError('option is not live')
    parts = [item['body']] if item['body'] else []
    if item['context']:
        parts.append('Context: ' + item['context'])
    if live:
        parts.append('Options:\n\n' + '\n'.join(
            f'- {key}/ ' + ('(recommended) ' if value.get('recommended') else '') + value['text']
            for key, value in live.items()))
    if letter:
        parts.append(f'Chosen: {letter}/ {live[letter]["text"]}')
    parts.append(f'From dialogue session {session}, thread {identifier}.')
    return item['title'], '\n\n'.join(parts) + '\n'


def filed(data, identifier, issue):
    record(data, identifier)['issue'] = issue
    return show(data, identifier)


def outcome(item, identifier):
    chosen = [f'{identifier}{key}/ {value["text"]}' for key, value in item['options'].items() if value['status'] == 'chosen']
    return 'chose ' + '; '.join(chosen) if chosen else 'no option chosen'


def settled(data, limit=10):
    """One line for each of the last closed threads by ID, so a resumed session knows what was decided."""
    ids = sorted((k for k, v in data['threads'].items() if v['status'] == 'closed'), key=order)[-limit:]
    return '\n'.join(f'- {key}/ {data["threads"][key]["title"]}: {outcome(data["threads"][key], key)}' for key in ids)


def export(data):
    """Every thread as one Markdown document, settled first, for a reader with no access to the conversation."""
    closed = sorted((k for k, v in data['threads'].items() if v['status'] == 'closed'), key=order)
    sections = [('Settled', closed), ('Open', open_ids(data))]
    parts = [f'## {name}\n\n' + '\n\n'.join(show(data, key).removeprefix('---\n\n') for key in ids)
             for name, ids in sections if ids]
    return '\n\n'.join(['# Decisions', *parts]) if parts else 'No threads.'


def listing(data, details=False, identifiers=None):
    ids = open_ids(data) if identifiers is None else identifiers
    return '\n\n'.join(show(data, identifier, details) for identifier in ids) or 'No open threads.'


def footer(data, shown):
    unknown = set(shown) - set(data['threads'])
    if unknown:
        raise ValueError('unknown shown thread: ' + ', '.join(sorted(unknown)))
    count = len(set(open_ids(data)) - set(shown))
    if not count:
        return ''
    noun = 'thread' if count == 1 else 'threads'
    return f'{count} other open {noun}. Type `=/` to go through them one at a time or `=//` to see them all.'


def mutate(data, args):
    op = args.operation
    if op == 'open':
        return add(data, args.title, args.body, args.context, args.related)
    item = record(data, args.id)
    if op == 'close':
        return close(data, args.id)
    if op == 'reopen':
        return reopen(data, args.id)
    if op == 'focus':
        if item['status'] != 'open':
            raise ValueError('cannot focus a closed thread')
        data['active'] = args.id
        return show(data, args.id)
    if op == 'update':
        previous = item['title']
        if args.title is not None:
            if not args.title.strip() or '\n' in args.title:
                raise ValueError('thread title must be a nonempty single line')
            item['title'] = args.title
        if args.body is not None:
            item['body'] = args.body
        if args.context is not None:
            if '\n' in args.context:
                raise ValueError('context must be a single line')
            item['context'] = args.context
        output = show(data, args.id)
        if item['title'] != previous:
            heading = f'### {args.id}/ {item["title"]}'
            output = output.replace(heading, heading + f'\nReplaces: {args.id}/ {previous}', 1)
        return output
    if item['status'] != 'open':
        raise ValueError('thread must be open')
    if op == 'option':
        if not args.text.strip() or '\n' in args.text:
            raise ValueError('option text must be a nonempty single line')
        if args.recommended:
            # One recommendation a thread: the decision record marks the option the agent last recommended.
            for value in item['options'].values():
                value['recommended'] = False
        letter = label(len(item['options']) + 1)
        item['options'][letter] = {'text': args.text, 'status': 'live', 'recommended': args.recommended}
        return show(data, args.id)
    option = item['options'].get(args.letter)
    if not option or option['status'] != 'live':
        raise ValueError('option is not live')
    if op == 'choose':
        # thread task ID LETTER reaches here without --why: no reason.
        why = (getattr(args, 'why', '') or '').strip()
        if '\n' in why:
            raise ValueError('why must be a single line')
        # The reason belongs to this choice: a second choice after a reopen replaces the first one's.
        item['why'] = why
    option['status'] = 'chosen' if op == 'choose' else 'rejected'
    return close(data, args.id) if op == 'choose' else show(data, args.id)
