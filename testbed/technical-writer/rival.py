"""The rival plugin, surendranb/writing-skills, fetched at a pinned commit into the scratch space."""

import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
# The rival on the task as written, and with the task's own `rival` skill named.
CONFIG, NAMED = 'rival', 'rival-named'
CONFIGS = (CONFIG, NAMED)
SOURCE = json.loads((HERE / 'data' / 'rival.json').read_text(encoding='utf-8'))
NAME = SOURCE['plugin']


def fetch(root):
    """The rival plugin checked out at the pinned commit, at root/rival/plugins/NAME, inside a marketplace root."""
    marketplace = Path(root) / 'rival'
    target = marketplace / 'plugins' / NAME
    if not (target / '.git').exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['git', 'clone', '--quiet', '--no-checkout', SOURCE['repository'], str(target)], check=True)
        subprocess.run(['git', '-C', str(target), 'checkout', '--quiet', SOURCE['commit']], check=True)
        # Codex 0.172 reads a root plugin.json before .codex-plugin/ and rejects this one as invalid, and it loads
        # no skills from a .codex-plugin/plugin.json without a `skills` key.
        (target / 'plugin.json').unlink(missing_ok=True)
        manifest = target / '.codex-plugin' / 'plugin.json'
        manifest.write_text(json.dumps({**json.loads(manifest.read_text(encoding='utf-8')), 'skills': './skills/'},
                                       indent=2), encoding='utf-8')
    return marketplace, target


def skills(plugin):
    """The name of every skill in the plugin."""
    return sorted(path.parent.name for path in (Path(plugin) / 'skills').glob('*/SKILL.md'))
