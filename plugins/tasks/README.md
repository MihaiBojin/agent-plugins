# tasks

Use Tasks in Claude Code or Codex to file issues on GitHub or GitLab. Choose one tracker for new issues
in each checkout. To [mirror an issue](#mirrors), choose a destination for that copy.

**`tasks.toml` holds your default tracker and records your approvals.** You can start without it.

## Install

Install Git and `uv`. Sign in with `gh` for github.com or `glab` for gitlab.com.

| Client      | Add the marketplace once                                 | Install Tasks                            |
| ----------- | -------------------------------------------------------- | ---------------------------------------- |
| Claude Code | `claude plugin marketplace add MihaiBojin/agent-plugins` | `claude plugin install tasks@mihaibojin` |
| Codex       | `codex plugin marketplace add MihaiBojin/agent-plugins`  | `codex plugin add tasks@mihaibojin`      |

The examples use the plugin's `bin/task`. If `task --help` omits `mirror`, another program such as
[go-task](https://taskfile.dev) comes first on `PATH`: use the full path to the plugin's executable. The skills
always do. The plugin supplies `git-worktrees` for checkpoints.

## Approve trackers

### File your first task

Open your checkout and ask your agent to file a task. In Claude Code, try `/tasks:task fix the login timeout`.

1. The plugin looks for this checkout in both [approval files](#check-or-change-an-approval).
2. With no saved tracker, the agent shows the [available choices](#where-the-suggestion-comes-from) and
   each tracker's visibility. Choose one or name another tracker.
3. The agent saves your choice in `tasks.toml`, files the issue and returns the URL.

Suppose your code lives in the public repository `owner/repo` but you want to keep login reports private.
When the agent suggests `gh://owner/repo`, reply "File tasks in `gh://owner/private-tasks`."
For a checkout at `/Users/me/git/owner/repo`, the agent saves this entry in `tasks.toml`.

```toml
["/Users/me/git/owner/repo"]
tracker = "gh://owner/private-tasks"
```

The login report and future tasks go to `owner/private-tasks`, even if `default_tracker` or `origin` changes.
If you approve a public tracker for new issues, `task create` publishes them without a separate draft review.

### Where the suggestion comes from

The plugin offers your `default_tracker` first. It also offers the GitHub or GitLab repository at `origin`
if the two differ. Without a default, the plugin offers the repository alone.

Set `default_tracker` above every table in `tasks.toml`. Claude Code's setting takes precedence over Codex's.

```toml
default_tracker = "gh://owner/private-tasks"
```

No file in a repository can suggest a tracker, and only your approval in `tasks.toml` permits writes.

### Check or change an approval

Run `task checkpoint --repo .` to check the destination without filing an issue. Look for `tracker` and
`visibility` in the JSON. If the command exits 3, `allow.path` gives the exact table name to use.
The message names each choice and its visibility.
`allow.tracker` and `allow.visibility` describe the first choice. When the repository is a second choice,
`allow.origin` contains its own `tracker` and `visibility`. If `allow.tracker` is `null`, name a tracker yourself.

The agent edits its own file after you approve a tracker. The `task` CLI reads both files and never writes
either one. If you run the CLI directly, save your choice in one file and repeat the command.

| Agent       | Approval file                                                              |
| ----------- | -------------------------------------------------------------------------- |
| Claude Code | `~/.claude/tasks.toml`                                                     |
| Codex       | `$CODEX_HOME/tasks.toml` or `~/.codex/tasks.toml` if `CODEX_HOME` is unset |

Use the absolute path of the **main checkout** as the table name. Linked worktrees share that entry.
A second clone or a checkout moved to another path needs its own entry. Use `gh://owner/repo` for GitHub
or `glab://group/project` for GitLab.

An entry in either file is enough. If both files name the same checkout, the CLI combines their mirror
approvals. If their `tracker` values differ, it exits 2 and names both files.

- To redirect new issues, change `tracker` everywhere the checkout appears.
- To revoke a [mirror approval](#mirrors), remove the destination from every list that includes it.
- To choose again on the next request, remove the checkout's table from both files.

### Who can change an approval

The approval files are in each agent's own directory because the agent's host guards writes there. How far that
guard goes depends on the mode you run the agent in:

| Agent       | Mode                      | An edit to `tasks.toml`                                |
| ----------- | ------------------------- | ------------------------------------------------------ |
| Claude Code | `default`, `acceptEdits`  | Asks you, even when an allow rule matches              |
| Claude Code | `auto`                    | A classifier decides, and you may not be asked         |
| Claude Code | `dontAsk`                 | Is denied                                              |
| Claude Code | `bypassPermissions`       | Goes ahead without asking                              |
| Codex       | `workspace-write` sandbox | Needs approval, as `~/.codex` is outside the workspace |
| Codex       | Full access               | Goes ahead without asking                              |

In Claude Code, the answer "allow Claude to edit files in its ~/.claude folder for this session" ends the
questions for that session. See Claude Code's
[protected paths](https://code.claude.com/docs/en/permission-modes#protected-paths). In the modes that do not
ask, only the skill's instruction to wait for your approval stands in the way.

## Mirrors

To share the private login report, ask the agent to mirror `gh://owner/private-tasks#12` to
`gh://owner/repo` with a short public description. The agent may ask for two different approvals.

| Approval     | What you approve                                             | How long it lasts                          |
| ------------ | ------------------------------------------------------------ | ------------------------------------------ |
| Destination  | The plugin may write to `gh://owner/repo` for this checkout. | Until you revoke approval in `tasks.toml`. |
| Public draft | The exact title and body of this public copy.                | One copy.                                  |

After you approve the destination, the agent adds it to the optional `approved_mirrors` list in the same table.

```toml
["/Users/me/git/owner/repo"]
tracker = "gh://owner/private-tasks"
approved_mirrors = ["gh://owner/repo"]
```

Listing a destination never creates a copy. Each `task mirror` call needs `--to`, even with one approved mirror.
The destination must be the checkout's `tracker` or one of its `approved_mirrors`, and must differ from the
original tracker. Approving a destination also lets [sync](#sync) close copies there.

The CLI reads the older `mirrors` key only when the same table omits `approved_mirrors`.

### Review a public copy

For a public copy of a private issue, write a public title and put only the text you want to publish in
`public.md`. Without `--title`, the CLI reuses the original title.

```shell
task mirror --repo . 'gh://owner/private-tasks#12' --to gh://owner/repo \
  --title "Fix the login timeout" --body-file public.md
```

If the destination needs approval, the CLI exits 3 with `allow.mirror`. Add the approved tracker to
`approved_mirrors` and retry. Passing `--yes` cannot approve a tracker.

Once the destination has approval, the CLI exits 3 with `approval` by default. Review the destination
and the full draft before repeating the command with `--yes`.

By default you review each public copy of a private issue. A top-level key in your `tasks.toml`, above every
table, turns that off across all your checkouts.

```toml
confirm_public_copy = false
```

No file in a repository can set it. Tracker approvals
and [offload](#offload-and-pickup) reviews still apply.

### How Tasks links the issues

If the public copy is issue 40, the CLI adds `Mirrored-by: owner/repo#40` to the private original.
It adds no private reference to the public copy. In the other direction, a private copy of a public
issue would carry a line such as `Mirrors: owner/repo#40`.

The CLI puts link lines at the start of each body and uses full issue URLs across hosts. It edits the original
only in an approved tracker. If neither issue can safely name the other, the CLI refuses to file the copy.

## Sync

`task sync` follows the link lines in both directions. When all the originals of an open copy have closed,
the CLI comments on the copy and closes it. The comment omits private references from public copies.

Run `task sync --repo . 'gh://owner/private-tasks#12'` to follow links from the login report.
Without an issue, the CLI searches the most recently updated issues in each approved tracker,
up to 1,000 on GitHub and 100 on GitLab.

`task sync` ignores copies outside approved trackers and public links to nonpublic originals. It accepts a
`Mirrored-by:` line without a matching `Mirrors:` line only from an approved private tracker.

`task sync` never reopens an issue. The `mismatched` list identifies copies that someone reopened, copies that
closed while an original stayed open, and copies that the CLI could not close. The task skill runs
`tasks:sync` in the background and waits before changing or reporting issue state.

## The CLI

Use `--repo .` inside the checkout or pass a path to the worktree. For `ISSUE`, use an issue reference
such as `gh://owner/private-tasks#12`. For `TRACKER`, omit the issue number.

```text
task create --repo PATH --title TEXT --body-file FILE [--to TRACKER] [--parent ISSUE]
            [--type TYPE] [--breaking] [--closed] [--private | --internal] [--yes]
task mirror --repo PATH ISSUE --to TRACKER --body-file FILE [--title TEXT] [--yes]
task sync --repo PATH [ISSUE]
task checkpoint --repo PATH [--branch NAME ... | --all]
task offload --repo PATH [--branch NAME ...] --title TEXT --body-file FILE --session TEXT [--yes]
task pickup --repo PATH ISSUE --session TEXT [--yes]
task scan FILE ...
```

All commands with `--repo` require a saved tracker, including the read-only `task checkpoint`. `task create --to` is
the exception.

`task create` takes these optional flags.

| Flag             | Effect                                                                                            |
| ---------------- | ------------------------------------------------------------------------------------------------- |
| `--to TRACKER`   | Files this issue in `TRACKER`, such as `gh://owner/repo`, in place of the checkout's tracker.     |
| `--parent ISSUE` | Files the issue as a sub-issue of `ISSUE`, such as `gh://owner/private-tasks#12`.                 |
| `--type TYPE`    | Labels the issue `feature`, `bug`, `chore`, `spike`, `test` or `uat`.                             |
| `--breaking`     | Adds the label `breaking`, for work that lands as `feat!` or `fix!`.                              |
| `--closed`       | Closes the issue once it is filed. If the close fails, the CLI exits 2 and names the open issue.  |
| `--private`      | Files only in a tracker that the host reports as private.                                         |
| `--internal`     | Files only in a tracker that the host reports as internal or private.                             |
| `--yes`          | Answers yes to every approval that `task create` waits for. It saves no approval in `tasks.toml`. |

The parent must be a GitHub issue in the tracker that receives the new issue. For any other parent, the CLI files the issue
alone, warns on stderr and prints `"parent": null`. GitHub allows 100 sub-issues for each parent.

`--type test` starts the title with `[test]` and `--type uat` with `[UAT]`, unless it is there already. The CLI creates
a label the tracker lacks. When the tracker refuses the labels, the issue stays filed, and the CLI warns on stderr and
prints `"labels": []`.

`--to` reads no `default_tracker` and saves nothing. Unless `TRACKER` is the tracker that `tasks.toml` approves for the
checkout, the CLI exits 3 with `approval`: the tracker, its visibility and the title. `--yes` then approves this one issue. A tracker below `--private` or `--internal` exits 2.

### Set a minimum visibility

`--private` and `--internal` each name the least restricted visibility that the issue may have. Use one or the
other. An internal repository is open to every member of the enterprise on GitHub, and to every signed-in user
except external users on a GitLab instance. GitLab.com has no internal projects.

1. If the checkout's `tracker` meets the minimum, the CLI files there.
2. Otherwise, if your `default_tracker` meets it, the CLI exits 3 with `approval` and names both trackers. Run
   the command again with `--yes` to file in `default_tracker`. The JSON then holds `redirected_from`.
3. If neither meets it, or the host reports no visibility, the CLI exits 2 and files nothing.

The CLI checks only the visibility that the host reports. You manage who has access to a private repository.

| Exit | Result                   | What to do                                                                                  |
| ---- | ------------------------ | ------------------------------------------------------------------------------------------- |
| 0    | Success                  | Read the JSON on stdout.                                                                    |
| 2    | Error on stderr          | Check the message. A copy may exist even if the link failed.                                |
| 3    | `allow.tracker`          | Set `tracker` under `allow.path` in `tasks.toml` and retry.                                 |
| 3    | `allow.mirror`           | Add the approved destination to `approved_mirrors` and retry.                               |
| 3    | `approval` or `problems` | Review the draft, the other tracker or the changes. Retry with `--yes` only if you approve. |

## Checkpoint

`task checkpoint` reports the approved tracker, local branch state, changed filenames and open reviews
for the selected worktree.

```shell
task checkpoint --repo .
task checkpoint --repo . --branch stack/base --branch stack/middle
task checkpoint --repo . --all
```

Each `--branch` adds a local branch and its reviews without inspecting another worktree's files.
`--all` selects all local branches and non-bare worktrees. Use one form per command.

Keep checkpoint output private. It can contain local paths and private review URLs. The command reads
local Git refs and queries review hosts without fetching or pushing. Check `warnings` for missing or
unsupported remotes. A failed review query exits 2.

See the [checkpoint guide](checkpoint.md) for the JSON example, privacy limits, Git filter checks and
field definitions. The [JSON Schema](checkpoint.schema.json) describes the success response.

## Offload and pickup

`/tasks:offload` hands a session's unfinished work to another worker through one issue in `tracker`.
Invoking the skill authorizes the issue and the pushes below. Merges, force pushes and deletions require
separate approval.

The skill commits the changes you choose on `offload/<branch>` and any outside files you select on
`offload/scratch-<date>`. It pushes the session's branches without `--force` and keeps the default branch
local. `task offload` refuses to file until the selected branches have reached their remotes. It records
the branch tips and open reviews so the next worker can check them.

The skill runs `task scan` on files before committing. The CLI scans the issue title and body for tokens,
keys, home directory paths and private IP addresses. A match exits 2 with the sensitive text masked.

For a public tracker or unknown visibility, `task offload` exits 3 with a local preview. Drafts over 40 lines
show the first 30 lines and the path to the full file. Review the whole draft before retrying with `--yes`.

`/tasks:pickup URL` reads the issue from an approved tracker. The CLI checks the recorded branches against
`git ls-remote` and the reviews against their hosts. If the issue closed or the work changed, it exits 3
and reports the differences. After the checks pass or you approve the changes, it comments
`Picked up by SESSION.` The skill resumes the work and closes the issue when the work is done.
