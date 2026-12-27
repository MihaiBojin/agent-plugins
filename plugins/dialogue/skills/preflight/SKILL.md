---
name: preflight
description: Turn dialogue on for every directory by creating ~/.dialogue.toml when it is missing, then ask whether to record decisions, where, and in which tracker
disable-model-invocation: true
allowed-tools: Bash(${CLAUDE_PLUGIN_ROOT}/bin/dialogue *), Bash(git rev-parse --show-toplevel), Bash(gh repo view *), Read, AskUserQuestion
---

## 1. Turn dialogue on

Run `${CLAUDE_PLUGIN_ROOT}/bin/dialogue --client claude preflight`. In Codex, the tool is `../../bin/dialogue` from this skill's directory, with `--client codex`. It needs no session ID. Run it as its own command: the permission rule does not cover a command joined to it, such as one that reads the file.

Show the output. Without `~/.dialogue.toml`, the command creates it with `enabled = true`. When the file exists, the command changes nothing, and prints a WARNING when the file leaves dialogue off. For a WARNING, tell the user which line to change, do not edit the file unless they ask, and stop here.

In Codex, the home directory is outside the sandbox's writable roots. When the write is denied, ask the user to approve the command outside the sandbox, or to create the file themselves.

## 2. Ask about decisions

Read `~/.dialogue.toml` with the client's file tool, then ask both questions in one call to AskUserQuestion, or in your reply where the client has no such tool. Name the current setting in each question; a missing `decisions` is off, and a missing `decisions_to` is `"repo"`. Say that the answers apply in every repository whose own `.dialogue.toml` does not set these keys.

1. Record each decision you make in a thread? Yes or no.
2. Where? This answer counts only after a yes.
   - In the repository: a file in `.decisions/`, which anyone who can read the repository can read once it is committed.
   - In a tracker: a closed issue, in the tracker that step 3 sets. This needs the tasks plugin, 0.7.0 or later.

When the user asks for both places, say that dialogue records in one, and ask question 2 again by itself.

When the user cannot answer, as in a run with no person present, change nothing and say so.

## 3. Ask for the project's tracker

Do this step only when the user has already answered yes and chosen a tracker, inside a git repository. After any other answer, go to step 4 and ask nothing about a tracker. Never put this question in the same call as a question from step 2. When the nearest `.dialogue.toml` in that repository sets `tracker`, keep it and go on to `trusted_repos` below. Otherwise find the project's own repository and its visibility with `gh repo view --json nameWithOwner,visibility`; for a project on GitLab, use its path as `glab://group/project`. Then ask which tracker this project files in:

- The project's own repository, named with its visibility. For a public one, say that anyone can read the issues. Offer this one first.
- Another repository that the user names.
- None for now.

Write `tracker = "owner/repo"` to `.dialogue.toml` at the repository root, and create the file when it is missing. Leave the commit to the user. When the project is public and the tracker is not, say that a committed file shows the tracker's name to everyone, and offer to set `tracker` in `~/.dialogue.toml` instead, where it applies to every project that names none.

Dialogue asks before each filing, in the project's own repository too, until `trusted_repos` in `~/.dialogue.toml` lists the tracker. Offer to add the tracker the user chose, or the one the project's file already names, and state its visibility. Add it only after a yes, as in `trusted_repos = ["owner/repo"]`, and keep the entries already there.

Without a `tracker`, decisions go only to a private tracker that `tasks.toml` approves for the checkout.

## 4. Write the answers

Edit `~/.dialogue.toml` with the client's edit tool. Change a key's line where the file has one. Otherwise add the line above the first `[table]`, since a line below it belongs to that table.

| Answer            | Lines                                          |
| ----------------- | ---------------------------------------------- |
| No                | `decisions = false`                            |
| In the repository | `decisions = true`, `decisions_to = "repo"`    |
| In a tracker      | `decisions = true`, `decisions_to = "tracker"` |

Leave every other line as it is, and skip the edit when the file already says this. Then run the command from step 1 again: it prints a WARNING when the file no longer reads.

## 5. Report

Say which lines changed. `thread choose` reads them at once, and the rest of dialogue applies from the next session. A `.dialogue.toml` closer to the working directory wins for each key it sets, so name one that sets either key here.
