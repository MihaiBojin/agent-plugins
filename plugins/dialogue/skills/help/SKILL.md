---
name: help
description: The markers you can type to answer and manage threads, and every .dialogue.toml key with the values it accepts
disable-model-invocation: true
allowed-tools: Bash(${CLAUDE_PLUGIN_ROOT}/bin/dialogue *)
---

Run `${CLAUDE_PLUGIN_ROOT}/bin/dialogue --client claude help`. In Codex, the tool is `../../bin/dialogue` from this skill's directory, with `--client codex`. It needs no session ID.

Show the complete output. Dialogue reads the nearest `.dialogue.toml` from the working directory upward, and `~/.dialogue.toml` supplies each key that file leaves out. Without either file, dialogue is off. A change to a file applies from the next session. When the user asks for a setting, edit the file that should hold it, with the keys and values the output lists.

The command is read-only: it writes nothing.
