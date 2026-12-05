# tasks

`/tasks:task fix the login timeout` files an issue in the tracker you approved for the checkout. The same skill
mirrors an issue into a second tracker, such as a short public issue for a task in a private repository, and closes
the mirror when the original closes. The `task` CLI behind the skill prints JSON, so another plugin can file tasks
too.

## Install

```shell
claude plugin install tasks@mihaibojin
```

`task` needs `uv`, and `gh` for GitHub or `glab` for GitLab, logged in.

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
task lint
```

| Exit | Meaning                                                                  |
| ---- | ------------------------------------------------------------------------ |
| 0    | Done. JSON on stdout.                                                    |
| 2    | Refused or failed. The reason is on stderr.                              |
| 3    | A tracker or a public copy waits for your approval. Nothing was written. |

`task create` prints `{"issue": "gh://owner/private-tasks#12", "url": "..."}`. `task lint` warns when `~/.toolfile`
sets `issue_tracker`; every other command prints the same warning.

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
