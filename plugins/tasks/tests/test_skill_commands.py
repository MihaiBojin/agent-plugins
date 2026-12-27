"""The skills run the plugin's own task: go-task installs a program of the same name, and may come first on PATH."""

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = '"${CLAUDE_PLUGIN_ROOT}/bin/task"'


class SkillCommandsTest(unittest.TestCase):
    def test_every_command_block_names_the_plugins_cli(self):
        for path in [*ROOT.glob('skills/*/SKILL.md'), *ROOT.glob('agents/*.md')]:
            with self.subTest(path=path.relative_to(ROOT)):
                text = path.read_text(encoding='utf-8')
                blocks = '\n'.join(re.findall(r'^```shell\n(.*?)^```', text, re.M | re.S))
                self.assertIn(CLI, blocks)
                self.assertNotRegex(blocks, r'(?m)^\s*task ')


if __name__ == '__main__':
    unittest.main()
