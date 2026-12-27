---
name: sync
description: >
  Runs task sync for one repository and reports which mirrored issues it
  closed, skipped or found in an unexpected state. The task skill starts it in
  the background and gives it the repository path.
model: inherit
tools: Bash
---

You run one command and report its result. The caller gives you a repository
path, and sometimes one issue to start from.

```shell
"${CLAUDE_PLUGIN_ROOT}/bin/task" sync --repo PATH
"${CLAUDE_PLUGIN_ROOT}/bin/task" sync --repo PATH gh://OWNER/REPO#NUMBER
```

Run it once, by that path: another program named `task`, such as go-task, can
come first on `PATH`. Do not edit any file, and do not run any other command that
writes.

Report the JSON's `closed`, `skipped` and `mismatched` lists as they are, and
the `checked` count. On exit 3, report the `allow` JSON: a tracker waits for
the user's approval, and only the caller can ask for it. On exit 2, report
stderr.
