---
name: offload
description: >
  Hand this session's unfinished work to another worker: commit and push
  what only this machine holds, then file one issue with the goal, the
  decisions, the evidence and the next steps. Use when the user asks to
  offload, hand over or park the work, for example before moving to another
  machine. Triggers on: /tasks:offload, offload this, hand this over, push
  everything and write a task to pick this up.
---

# offload: hand the work over through one issue

When the user asks for the offload, that request approves the pushes this
skill lists and the issue it files. It approves nothing else: no merge, no
force push, no deletion of a branch, a file or a resource. When you started
this skill without such a request, ask the user before the first commit.

The plugin's `task` CLI reads the checkout, scans the text and files the
issue; `/tasks:pickup` reads the issue back on the other side. This skill
writes the text and asks the user what only the user can decide. Pass text to
`task` only through files and arguments. Give `--repo` the worktree of this
session.

Run it by its path, `"${CLAUDE_PLUGIN_ROOT}/bin/task"`, wherever
this skill says `task`: another program of that name, such as go-task, can come
first on `PATH`. In Codex, the path is `../../bin/task` from this skill's
directory.

## 1. Read the checkpoint

```shell
"${CLAUDE_PLUGIN_ROOT}/bin/task" checkpoint --repo PATH --branch NAME ...
```

Add `--branch` for every other branch this session worked on, such as the
lower branches of a stack. Never pass `--all`: it hands over other sessions'
branches. Exit 3 with `allow` means no tracker is approved; follow "Approve a
tracker" in the `task` skill, then run the command again.

## 2. Commit the uncommitted work

For each entry in `dirty`, show the user its files and ask which to commit.
Never commit an ignored file, a `.env`-like file, or a file the repository's
rules mark as secret. Run `task scan` on the chosen files. Exit 2 lists the
lines that look like a secret, a personal path or a private address: show
them to the user, who decides whether each file goes. Then, in that worktree:

```shell
git switch --create offload/BRANCH
git add -- FILE ...
git commit -m "chore: offload the uncommitted work on BRANCH"
```

The worktree stays on `offload/BRANCH`. Pass `--branch BRANCH` to every later
command, unless BRANCH is the default branch.

## 3. Commit the files outside the repository

Ask the user which files outside the repository belong to the work, and name
the ones you know of, such as scripts in this session's scratch directory.
Put them on a branch that is not meant for merging, in the same worktree:

```shell
git switch --create offload/scratch-YYYY-MM-DD
```

Copy the files under `scratch/`. Replace the home directory with `~` and every
other personal path, run `task scan` on the copies, and fix or show what it
reports, as in step 2. Then:

```shell
git add -- scratch
git commit -m "chore: keep the offloaded session's scratch files, not for merging"
git switch -
```

Pass `--branch offload/scratch-YYYY-MM-DD` to every later command.

## 4. Push

Run `task checkpoint` again with every `--branch`. Never push the default
branch. When `branches` lists it, run `git switch --create offload/BRANCH`
while it is checked out, or `git branch offload/BRANCH BRANCH` while it is
not, and push `offload/BRANCH` in its place. Push each branch in `branches`
without `--force`:

```shell
git -C PATH push --set-upstream REMOTE NAME
```

REMOTE is `git config branch.NAME.remote` when that names a remote, else
`origin`. A push that the remote rejects stops the offload: report it and file
nothing.

## 5. Write the issue

The title says what the work achieves. Write the body in a file in the
session's scratch or temporary directory, with these sections in this order:

- `## Goal`: what the work is for and where it stands.
- `## Decisions`: the settled ones, each with its choice and reason, then the
  open ones, each with its options and the one you recommend. When dialogue is
  enabled, take the open threads from its `thread list --details`.
- `## Evidence`: measurements and output that exist only in this
  conversation, with the command that produced each.
- `## Next steps`: in order. The first one is concrete enough to start without
  asking. Give the command that merges the pull requests once the owner
  approves.
- `## State that does not travel`: local VMs, files under the home directory,
  credentials, uncommitted files the user kept back. Say which of them must
  never be deleted. Confirm this list with the user.
- `## Rules that carry over`: the user's standing instructions that the next
  worker must keep, such as no merge without approval, ask before deleting a
  resource, never print a secret.

Describe a secret, a personal path, a private hostname or an IP address
instead of writing it: "the staging VM", not its address. `task offload`
appends the pull requests in merge order, the branches without a pull
request, the `Offloaded-from:` line and the record that pickup checks. Do not
write those yourself.

## 6. File

```shell
"${CLAUDE_PLUGIN_ROOT}/bin/task" offload --repo PATH --branch NAME ... --title "TITLE" \
  --body-file BODY.md --session SESSION
```

SESSION names this session for the next worker: its URL when the harness
gives one, else the client and the session ID, such as
`Claude Code session 7d355933`.

- Exit 2 with `findings`: lines that must not leave this machine. Show each
  one with its `in`, `line` and `reason`, rewrite it in the body or the title,
  and run the command again.
- Exit 2 without JSON: report stderr. "push these branches first" sends you
  back to step 4.
- Exit 3 with `approval`: the tracker is public, or its host did not say.
  Print `preview` exactly as the JSON gives it, after a blank line, then ask
  the user whether to file it in `tracker`. Run the command again with `--yes` only after the user
  approves in this conversation. When the user asks for changes, edit the body
  file and run the command again without `--yes`.
- Exit 3 with `allow`: approve a tracker as in step 1.
- Exit 0: give the user the `url`, and list what stayed on this machine.
