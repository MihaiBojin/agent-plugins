---
name: preflight
description: Turn dialogue on for every directory by creating ~/.dialogue.toml when it is missing
disable-model-invocation: true
allowed-tools: Bash(${CLAUDE_PLUGIN_ROOT}/bin/dialogue *)
---

Run `${CLAUDE_PLUGIN_ROOT}/bin/dialogue --client claude preflight`. In Codex, the tool is `../../bin/dialogue` from this skill's directory, with `--client codex`. It needs no session ID.

Show the output. Without `~/.dialogue.toml`, the command creates it with `enabled = true`. When the file exists, the command changes nothing, and prints a WARNING when the file leaves dialogue off. For a WARNING, tell the user which line to change; do not edit the file unless they ask.

A `.dialogue.toml` closer to the working directory wins for each key it sets, and the home file supplies the rest. Either change applies from the next session.

In Codex, the home directory is outside the sandbox's writable roots. When the write is denied, ask the user to approve the command outside the sandbox, or to create the file themselves.
