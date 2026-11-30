# tasks

`/tasks:task fix the login timeout` files an issue in the repository's tracker. Ask for an internal task and it goes
to a private tracker instead, with an optional public copy that says what will change and nothing more. The `task` CLI
behind the skill picks the tracker, refuses to put internal detail where outsiders can read it, and prints JSON, so
another plugin can file tasks too.

## Install

```shell
claude plugin install tasks@mihaibojin
```

`task` needs `uv`, and `gh` for GitHub or `glab` for GitLab, logged in.

## Configure

The trackers come from [`.toolfile`](https://github.com/toolfile/toolfile/blob/main/SPEC.md), read from the repository
up to `~/.toolfile`, the nearest file winning:

| Key                           | Where                                             | Meaning                                                       |
| ----------------------------- | ------------------------------------------------- | ------------------------------------------------------------- |
| `issue_tracker`               | a repository's `.toolfile`                        | The repository's tracker. Ignored in `~/.toolfile`.           |
| `internal_issue_tracker`      | `~/.toolfile`, or a nearer `.toolfile` for a team | Where internal tasks go. Must be private.                     |
| `[tasks] confirm_public_copy` | `~/.toolfile` only                                | `false` files a public copy without approval. Default `true`. |

```toml
# ~/.toolfile
internal_issue_tracker = "gh://you/notes"
```

A tracker is `gh://owner/repo` on github.com or `glab://group/project` on gitlab.com.

## Where a task goes

A plain task goes to `issue_tracker`, else to `internal_issue_tracker`, else to the tracker of the `origin` remote.

An internal task goes to `internal_issue_tracker` only. `task` refuses when that key is unset, when it names the
project tracker, or when GitHub or GitLab does not report it as private.

A public copy goes to the project tracker: `issue_tracker`, else the `origin` remote's. It is filed first, and the
internal issue links to it. The public issue never links back.

## The CLI

```text
task create --repo PATH --title TEXT --body-file FILE [--internal]
            [--public-title TEXT --public-body-file FILE] [--yes]
task onboard --repo PATH gh://owner/repo#123 --body-file FILE
task lint
```

`task onboard` opens an internal issue for a public one, with the same title and a link to it. `task lint` warns when
`~/.toolfile` sets `issue_tracker`; every other command prints the same warning.

On success `task` prints `{"issue": "gh://owner/notes#12", "url": "...", "public": {...}}`.

| Exit | Meaning                                                                      |
| ---- | ---------------------------------------------------------------------------- |
| 0    | Filed.                                                                       |
| 1    | No tracker is set for this request.                                          |
| 2    | Refused or failed. When a public copy was already filed, the JSON names it.  |
| 3    | A public copy waits for approval; nothing was filed. Run again with `--yes`. |
