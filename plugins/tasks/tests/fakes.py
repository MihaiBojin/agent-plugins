"""Fake gh and glab executables. Each call is logged; replies come from a table keyed by command and repository."""

import json
from pathlib import Path
import sys

SCRIPT = '''#!{python}
import json, sys
from pathlib import Path
prog, args = Path(sys.argv[0]).name, sys.argv[1:]
entry = {{'prog': prog, 'args': args}}
for flag in ('--body-file', '--description-file'):
    if flag in args:
        entry['body'] = Path(args[args.index(flag) + 1]).read_text(encoding='utf-8')
with open({log!r}, 'a', encoding='utf-8') as log:
    log.write(json.dumps(entry) + '\\n')
repo = args[args.index('-R') + 1] if '-R' in args else (args[2] if len(args) > 2 else '')
for host in ('https://gitlab.com/', 'github.com/'):
    repo = repo.removeprefix(host)
replies = json.loads(Path({replies!r}).read_text(encoding='utf-8'))
base = ' '.join([prog, *args[:2]])
reply = replies.get(base + ' ' + repo, replies.get(base, {{'code': 1, 'stderr': 'no fake reply for ' + base}}))
sys.stdout.write(reply.get('stdout', ''))
sys.stderr.write(reply.get('stderr', ''))
sys.exit(reply.get('code', 0))
'''


class Hosts:
    """Fake gh and glab in bin/, with the call log in calls.jsonl."""

    def __init__(self, root, replies):
        self.bin = Path(root) / 'bin'
        self.bin.mkdir(parents=True, exist_ok=True)
        self.log = Path(root) / 'calls.jsonl'
        self.replies = Path(root) / 'replies.json'
        self.set(replies)
        for prog in ('gh', 'glab'):
            path = self.bin / prog
            path.write_text(SCRIPT.format(python=sys.executable, log=str(self.log), replies=str(self.replies)))
            path.chmod(0o755)

    def set(self, replies):
        self.replies.write_text(json.dumps(replies), encoding='utf-8')

    def calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding='utf-8').splitlines()]


def created(url):
    return {'stdout': f'Creating issue\n{url}\n'}
