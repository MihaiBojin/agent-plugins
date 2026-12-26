# Plugin configuration files

Each plugin that takes settings reads a TOML file named after the plugin. These rules say where a plugin looks
for that file and how a repository's file combines with the user's own.

## The files

A plugin reads a repository file, a user file, or both. Its README names each file and where the plugin looks
for it.

| Plugin   | Repository file                                                 | User file                                                               |
| -------- | --------------------------------------------------------------- | ----------------------------------------------------------------------- |
| dialogue | `.dialogue.toml`, the nearest from the working directory upward | `~/.dialogue.toml`                                                      |
| tasks    | none                                                            | `~/.claude/tasks.toml`, and `tasks.toml` in `$CODEX_HOME` or `~/.codex` |
| docket   | `docket.toml` at the root of each collection                    | none                                                                    |

- The repository file lives inside the repository. Anyone who lands a change there can write it.
- The user file lives outside every repository, in the home directory or in the agent's own directory. Only the
  user writes it.

## How two files combine

1. The user file is the lowest level. The repository file wins for each key it sets.
2. A key that the repository file leaves out takes its value from the user file, and then from the plugin's
   default.
3. A table merges by its own keys under rules 1 and 2. Any other value replaces the lower one whole, and an array
   is never joined to another.
4. The user file applies alone where no repository file exists.
5. A file that exists and cannot be read, or holds a value the plugin refuses, fails the read. A plugin never
   skips a broken file to use the other one.

In `~/.dialogue.toml`:

```toml
enabled = true
comms = "pyramid"

[guidelines]
tables = true
```

In a repository's `.dialogue.toml`:

```toml
comms = "efficient"

[guidelines]
no_narration = false
```

In that repository, dialogue is enabled with the `efficient` profile, and both guideline lines apply.

## Keys that only the user file sets

A plugin reads three kinds of key from the user file only, and a repository file cannot set them:

- a destination outside the repository, such as a list of repository owners
- an approval, such as the trackers that `task` may write to
- a switch that skips a confirmation, such as `confirm_public_copy` or `trusted_repos`

A repository file may name a destination only when the plugin asks before each write there. Dialogue's `tracker`
works this way: it asks unless the tracker is the project's own repository, one that `tasks.toml` approves for the
checkout, or one in `trusted_repos`.

A plugin that has such a key keeps its user file in the agent's own directory, `~/.claude` for Claude Code and
`$CODEX_HOME` or `~/.codex` for Codex. The agent asks before it writes there, so text that the agent read cannot
change the key. Dialogue is the exception: `trusted_repos` is in `~/.dialogue.toml`, which the agent's host does not
protect the way it protects its own directory.

A repository file may turn a feature on or off, and may choose between behaviours that stay inside the
repository.
