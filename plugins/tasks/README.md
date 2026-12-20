# tasks

`/tasks:task fix the login timeout` files an issue in the tracker you approved for the checkout. The same skill
mirrors an issue into a second tracker, such as a short public issue for a task in a private repository, and closes
the mirror when the original closes. The `task` CLI behind the skill prints JSON, so another plugin can file tasks
too. `task checkpoint` reads the selected worktree, branch and open reviews for a local checkpoint.
`/tasks:offload` pushes a session's branches and files one issue that another worker resumes with `/tasks:pickup`.

## Install

```shell
claude plugin install tasks@mihaibojin
```

`task` needs `uv`, Git, and `gh` for GitHub or `glab` for GitLab, logged in. The launcher supplies
`git-worktrees==0.16.0` for checkpoint's worktree inventory; it needs no separate `worktrees` CLI installation.

## Approve trackers

`task` writes only to trackers listed for the checkout in `tasks.toml`, in the directory of your agent: `~/.claude/`
for Claude Code, `$CODEX_HOME` or `~/.codex/` for Codex. `task` reads both files and never writes them.

```toml
["/Users/me/git/owner/repo"]
tracker = "gh://owner/private-tasks"
mirrors = ["gh://owner/repo"]
```

| Key       | Meaning                                                             |
| --------- | ------------------------------------------------------------------- |
| `tracker` | Where `task create` files.                                          |
| `mirrors` | The other trackers that `task mirror` and `task sync` may write to. |

The table name is the root of the main checkout, so linked worktrees share one entry. A tracker is
`gh://owner/repo` on github.com or `glab://group/project` on gitlab.com.

The first `task` command in a checkout files nothing and proposes a tracker. The proposal comes from
[`.toolfile`](https://github.com/toolfile/toolfile/blob/main/SPEC.md): the closest `issue_tracker`, else
`internal_issue_tracker`, else the tracker of the `origin` remote. The agent shows you the proposal and whether the
tracker is public, and adds the entry after you approve it or name another. Claude Code asks you before any edit
under `~/.claude` in its default and acceptEdits modes, so a committed `.toolfile` or text the agent read cannot
change where your issues go. Its `bypassPermissions` mode does not ask.

`[tasks] confirm_public_copy = false` in `~/.toolfile` files a public copy of a private issue without asking.

## The CLI

```text
task create --repo PATH --title TEXT --body-file FILE
task mirror --repo PATH gh://owner/repo#123 --to gh://owner/other --body-file FILE [--title TEXT] [--yes]
task sync   --repo PATH [gh://owner/repo#123]
task checkpoint --repo PATH [--branch NAME ... | --all]
task offload --repo PATH [--branch NAME ...] --title TEXT --body-file FILE --session TEXT [--yes]
task pickup --repo PATH ISSUE --session TEXT [--yes]
task scan FILE ...
task lint
```

| Exit | Meaning                                                                                                       |
| ---- | ------------------------------------------------------------------------------------------------------------- |
| 0    | Done. JSON on stdout.                                                                                         |
| 2    | Refused or failed. The reason is on stderr.                                                                   |
| 3    | A tracker, a public copy, a public offload or a changed offload waits for your approval. Nothing was written. |

`task create` prints `{"issue": "gh://owner/private-tasks#12", "url": "..."}`. `task lint` warns when `~/.toolfile`
sets `issue_tracker`; every other command prints the same warning.

## Checkpoint

```shell
task checkpoint --repo PATH
task checkpoint --repo PATH --branch stack/base --branch stack/middle
task checkpoint --repo PATH --all
```

Checkpoint prints one JSON object with `schema_version`, `scope`, `branches`, `dirty`, `pulls`, `worktrees`, `tracker`,
`visibility` and `warnings`. It uses the same tracker approval as `task create`, including the shared approval
for linked worktrees. Without an approval, it exits 3 with the existing tracker proposal.

By default, `--repo` selects only the containing worktree and its checked-out branch. Each `--branch NAME` adds
an exact local branch and its matching reviews; it does not inspect another worktree's status or filenames.
Stack membership never adds branches automatically. `--all` explicitly includes all local branches and
registered non-bare worktrees, and cannot be combined with `--branch`. `scope` records the selected names and
paths, including branches that are already synchronized. An unrelated dirty, missing or filtered worktree does
not block the default checkpoint.

`branches` lists selected branches that are ahead of their upstream, have no upstream, or have an upstream ref
missing locally. Counts use the local refs from the clone or last fetch. `dirty` lists selected worktrees'
changed and untracked filenames, without file contents or ignored files. `pulls` lists matching open GitHub
pull requests and GitLab merge requests, with parents before children. The tracker may differ from the
repositories that hold the code and its reviews.

Checkpoint output is private local material: selected paths, filenames, branch names and review URLs may still
be sensitive. Tracker approval and `--all` do not authorize a push or publication. A public issue needs a
separate minimal summary whose exact content and destination the user approves.

The command does not fetch, push, change files or refs, run task sync, or write issues, approvals, audit logs or
worktrees caches. It reads supported configured remotes through `gh` or `glab`; unsupported or absent remotes
are reported in `warnings`. A failed review query exits 2 instead of reporting an empty review list.

Checkpoint refuses inherited Git variables that redirect the checkout or index, affected older Git versions in
partial clones, and external clean/process filters used by tracked paths, including initialized submodules.
These refusals keep status inspection from running commands or fetching objects that could write. Git LFS is
the exception: its clean filter only adds objects to its own cache. A worktree whose directory is gone is listed
with the `prunable` flag instead of failing `--all`.

See the [JSON contract and example](checkpoint.md) and [JSON Schema](checkpoint.schema.json) for field meanings,
ordering, failure behavior and the limits of the snapshot.

## Offload and pickup

`/tasks:offload` hands a session's unfinished work to another worker. The skill commits the uncommitted files you
choose on `offload/<branch>`, puts the files you name from outside the repository on `offload/scratch-<date>`, pushes
every branch without `--force` and files one issue. Invoking it approves those pushes and that issue. It approves no
merge, force push or deletion.

`task offload` files the issue. It reads the checkpoint of the selected branches and refuses while one has commits
that its remote lacks. Below the session's text it adds the pull requests in merge order, the branches without a pull
request, an `Offloaded-from:` line, and an HTML comment that records each branch's remote head and each review. The
default branch is not recorded, because it moves without the work.

Before it files, `task offload` scans the title and the body for tokens, keys, home directory paths and private IP
addresses. A match exits 2 with each line, the match masked. `task scan FILE ...` runs the same scan on files before
they are committed. A tracker that is not private, or whose host does not report its visibility, waits for your
approval: `task offload` exits 3 with the draft between `-----------` lines and files it when run again with `--yes`.
A draft longer than 40 lines shows its first 30 and the path of the whole file. `confirm_public_copy` does not apply
to an offload.

`/tasks:pickup URL` resumes the work. `task pickup` reads the issue only from a tracker approved for the checkout. It
compares each recorded branch with `git ls-remote` and each review with its host, and exits 3 with what moved, is gone,
was merged or closed. When nothing changed, or when you decide to go on and it runs with `--yes`, it comments
`Picked up by SESSION.` on the issue. The skill then assesses the open decisions, starts on the next steps, and closes
the issue after the last one.

## Mirrors

`task mirror` files a copy of an issue in another approved tracker. The two issues name each other in the first
lines of their bodies:

```text
Mirrors: owner/private-tasks#12
Mirrored-by: owner/repo#40
```

A body can hold several of each line. On one host the value is `owner/repo#N`; across hosts it is the issue's URL.
An issue in a public tracker never names an issue in a private one, so a private task with a public copy is linked
by `Mirrored-by:` on the private side only. `task` refuses the mirror when the host does not report the visibility
of either tracker. The copy of such a task needs your approval: `task` exits 3 with the
tracker, the title and the body, and files it when run again with `--yes`.

## Sync

`task sync` reads the link lines, follows them in both directions, and reads each issue once. It closes each open
copy whose originals are all closed, after it posts a comment that says why:

```markdown
Closing because owner/private-tasks#12 is closed.

<sub>Processed with care by [tasks](https://github.com/MihaiBojin/agent-plugins/tree/main/plugins/tasks).</sub>
```

Without an issue, the walk starts at every issue with a link line among the most recently updated issues of the
approved trackers: 1000 on GitHub, 100 on GitLab.

`task sync` never reopens an issue. It lists under `mismatched`, and leaves alone, a copy that somebody reopened
after `task` closed it, a closed copy whose original is open, and a copy it could not close.

Anybody can write a link line in a public tracker, so `task sync` acts only on lines in a form that `task mirror`
writes. It ignores a copy in a tracker that is not approved, and a `Mirrors:` line in a public issue that names an
issue in a tracker that is not public. A `Mirrored-by:` line that the copy does not confirm counts only when the
original's tracker is approved and private.

The skill starts a sync through the `tasks:sync` agent and does not wait for it, except before it changes or
reports the state of an issue.
