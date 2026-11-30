---
name: task
description: >
  File one issue from a short description, in the tracker that .toolfile
  names. Use when the user asks to file, open or create a task or an issue,
  to file an internal or private task, to file one with a public copy, or to
  onboard a public issue into the internal tracker. Triggers on: /tasks:task,
  file a task, open an issue for this, internal task, onboard this issue.
---

# task: file one issue

The `task` CLI on `PATH` does the fixed steps: it picks the tracker, refuses
unsafe internal filings, and calls `gh` or `glab`. This skill writes the text
and asks the user what only the user can decide.

## Pick the repository

`task` needs `--repo`, the directory whose `.toolfile` and `origin` remote
apply. Use the repository around the working directory. When more than one
repository could match, such as a directory that holds several checkouts, ask
the user which one. Outside any repository, pass the working directory; only
`internal_issue_tracker` can apply there.

## Write the issue

Write a title and a body from the request and from what this session knows.
Keep all the detail: file paths, causes, steps to reproduce. Put the body in a
temporary file. Pass text to `task` only through files and arguments, never
through a shell string.

## File it

A task the user did not call internal:

```shell
task create --repo PATH --title "TITLE" --body-file BODY.md
```

A task the user called internal or private adds `--internal`. `task` refuses
when `internal_issue_tracker` is unset, when it is the project tracker, or
when the host does not report it as private. Report the refusal and stop. Do
not file the task anywhere else.

When the user also wants a public copy, write it to a second file. The public
copy has a short title and two or three sentences on what will be fixed,
improved, added or removed. It holds no internal detail: no file paths, no
customer names, no causes, no link to the internal issue.

```shell
task create --repo PATH --title "TITLE" --body-file BODY.md --internal \
  --public-title "PUBLIC TITLE" --public-body-file PUBLIC.md
```

Exit 3 means the public copy waits for approval and nothing was filed. Show
the user the public title and body from the printed JSON. Run the same
command again with `--yes` only after the user approves it. Revise the draft
when the user asks for changes, and show it again.

## Onboard a public issue

For an issue that is already public, open an internal issue for the
implementation. Write the internal detail to the body file.

```shell
task onboard --repo PATH gh://OWNER/REPO#NUMBER --body-file BODY.md
```

A pull request for an onboarded task references the public issue, such as
`Fixes OWNER/REPO#NUMBER`. It never names the internal issue.

## Report

On exit 0, give the user the `url` from the JSON, and the `public` URL when
there is one. On exit 1, a tracker is not set: say which key to set, from
stderr. On exit 2, report stderr. When the JSON names a `public` issue after
exit 2, the public copy exists: finish with `task onboard` on it instead of
filing a second copy.
