---
name: preflight
description: Turn dialogue on for every directory by creating ~/.dialogue.toml when it is missing, then ask whether to record decisions and where
disable-model-invocation: true
allowed-tools: Bash(${CLAUDE_PLUGIN_ROOT}/bin/dialogue *), Read, AskUserQuestion
---

## 1. Turn dialogue on

Run `${CLAUDE_PLUGIN_ROOT}/bin/dialogue --client claude preflight`. In Codex, the tool is `../../bin/dialogue` from this skill's directory, with `--client codex`. It needs no session ID.

Show the output. Without `~/.dialogue.toml`, the command creates it with `enabled = true`. When the file exists, the command changes nothing, and prints a WARNING when the file leaves dialogue off. For a WARNING, tell the user which line to change, do not edit the file unless they ask, and stop here.

In Codex, the home directory is outside the sandbox's writable roots. When the write is denied, ask the user to approve the command outside the sandbox, or to create the file themselves.

## 2. Ask about decisions

Read `~/.dialogue.toml`, then ask both questions in one call to AskUserQuestion, or in your reply where the client has no such tool. Name the current setting in each question; a missing `decisions` is off, and a missing `decisions_to` is `"repo"`. Say that the answers apply in every repository whose own `.dialogue.toml` does not set these keys.

1. Record each decision you make in a thread? Yes or no.
2. Where? This answer counts only after a yes.
   - In the repository: a file in `.decisions/`, which anyone who can read the repository can read once it is committed.
   - In a tracker: a closed issue in the private tracker approved for the checkout. This needs the tasks plugin, 0.6.0 or later.

When the user cannot answer, as in a run with no person present, change nothing and say so.

## 3. Write the answers

Edit `~/.dialogue.toml` with the client's edit tool. Change a key's line where the file has one. Otherwise add the line above the first `[table]`, since a line below it belongs to that table.

| Answer            | Lines                                          |
| ----------------- | ---------------------------------------------- |
| No                | `decisions = false`                            |
| In the repository | `decisions = true`, `decisions_to = "repo"`    |
| In a tracker      | `decisions = true`, `decisions_to = "tracker"` |

Leave every other line as it is, and skip the edit when the file already says this. Then run the command from step 1 again: it prints a WARNING when the file no longer reads.

## 4. Report

Say which lines changed. `thread choose` reads them at once, and the rest of dialogue applies from the next session. A `.dialogue.toml` closer to the working directory wins for each key it sets, so name one that sets either key here.

After the tracker answer, add that a checkout with no approved private tracker records nothing and prints `Not recorded:` with the reason, and that `/tasks:task` approves one.
