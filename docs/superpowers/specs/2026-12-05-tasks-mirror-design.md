# tasks 0.2.0: one destination, mirrors and sync

`task create` files one issue in one tracker that the user approved for the
checkout. `task mirror` files a linked copy of an existing issue in another
approved tracker, and `task sync` closes copies whose originals are closed.
The dialogue plugin files a thread as a task with the marker `5#`.

## Why

- One call files one issue. A call that files two can fail between them and
  leave a public copy that nothing reports.
- A committed `.toolfile`, or text an agent was tricked into following, must
  not be able to send issues to a tracker the user never approved.
- A task in one tracker often needs a second issue elsewhere: a short public
  issue for the world to watch, or a copy of somebody's public issue in the
  user's own tracker. Either side may be public or private.

## Goals

- `task create` has one destination for each checkout.
- Every tracker that `task` writes to is on a per-machine allowlist that only
  the user can extend.
- Mirrored issues name each other in their bodies, and `task sync` follows
  those names.
- One function reads an issue, one reads a body file, and one module reads
  and writes the link lines.

## Non-goals

- Syncing titles, bodies or comments.
- Reopening a copy. `task sync` reports a mismatch and leaves it to the user.
- A scheduled sync. `task sync` runs when asked.
- A private variant of the dialogue marker.

## Anti-goals

- `task` writing the allowlist, by any command or flag.
- A prompt on every filing. The user approves a tracker once for a checkout.

## Approaches

| Approach                                                     | Trade-off                                                                              | Chosen    |
| ------------------------------------------------------------ | -------------------------------------------------------------------------------------- | --------- |
| Allowlist file in the harness directory, read-only to `task` | The harness already asks before an edit there, so the edit is the approval             | Yes (14a) |
| Plugin `userConfig`                                          | An executable in `bin/` cannot read it                                                 | No        |
| `task allow` command                                         | An agent that can run `task create` can run it too                                     | No        |
| First approval records the destination                       | Covers a private destination for a repository whose `.toolfile` names a public tracker | Yes (15a) |
| Destination always from `.toolfile`                          | No private task for such a repository                                                  | No        |
| Sync covers the open or closed state                         | Code cannot rewrite a summary, and comments would carry private text                   | Yes (16a) |
| `task sync` on demand, no local state                        | Runs from any machine; nothing to install                                              | Yes (17a) |

## The allowlist

`task` reads `~/.claude/tasks.toml` and `$CODEX_HOME/tasks.toml` (`~/.codex`
when `CODEX_HOME` is unset). It never writes either file. A missing file is
empty.

```toml
["/Users/me/git/owner/repo"]
tracker = "gh://owner/private-tasks"
mirrors = ["gh://owner/repo"]
```

- The table name is the checkout key: the root of the main checkout around
  `--repo`, so linked worktrees share one entry. Outside a repository the key
  is the resolved `--repo` directory.
- `tracker` is where `task create` files.
- `mirrors` lists the other trackers that `task mirror` and `task sync` may
  write to. It is optional.
- An entry in either file counts. `mirrors` from both files are joined. Two
  different `tracker` values for one key exit 2 and name both files.
- A value that is not a tracker URI exits 2 and names the file.

The agent adds an entry with its Edit tool, in the file of the harness it
runs in, after the user approves. Claude Code asks the user before an Edit or
a Write under `~/.claude` in its default and acceptEdits modes, an allow rule
cannot pre-approve it, and its sandbox blocks a Bash write there.

Known limits: `bypassPermissions` mode does not ask, a Bash write without the
sandbox passes through the ordinary Bash permission, and nobody has confirmed
that Codex guards `$CODEX_HOME` the same way.

A command that finds no entry for the checkout files nothing, exits 3 and
prints the `allow` proposal that `task create` describes below. This holds
for `create`, `mirror` and `sync`.

## Commands

| Command                                                                        | Does                                                    |
| ------------------------------------------------------------------------------ | ------------------------------------------------------- |
| `task create --repo PATH --title T --body-file F`                              | Files one issue in the checkout's `tracker`.            |
| `task mirror --repo PATH ISSUE --to TRACKER --body-file F [--title T] [--yes]` | Files a copy of `ISSUE` in `TRACKER` and links the two. |
| `task sync --repo PATH [ISSUE]`                                                | Closes open copies whose originals are closed.          |
| `task lint`                                                                    | Warns when `~/.toolfile` sets `issue_tracker`.          |

`--internal`, `--public-title`, `--public-body-file` and `task onboard` do not
exist. `internal_issue_tracker` stays a toolfile key: it is one source of the
tracker that `task` proposes.

| Exit | Meaning                                                                                     |
| ---- | ------------------------------------------------------------------------------------------- |
| 0    | Done. JSON on stdout.                                                                       |
| 2    | Refused or failed. The reason is on stderr.                                                 |
| 3    | Something waits for the user's approval, and nothing was written. JSON on stdout says what. |

### task create

With an entry for the checkout, `task create` files in its `tracker` and
prints `{"issue": "gh://o/r#12", "url": "https://..."}`.

Without one it files nothing, exits 3 and prints:

```json
{
  "allow": {
    "path": "/Users/me/git/owner/repo",
    "tracker": "gh://owner/repo",
    "visibility": "public"
  }
}
```

`tracker` is the proposal: the closest `issue_tracker`, else
`internal_issue_tracker`, else the tracker of the `origin` remote, else
`null`. A `null` proposal still exits 3, and the user names a tracker. `visibility` is what the host reports for it, or `null` when the host
does not answer. The skill shows both to the user, who approves the proposal
or names another tracker. A later change to `.toolfile` does not move the
destination.

`task` runs no privacy check of its own on the destination. The visibility in
the proposal is what the user approves.

### task mirror

`ISSUE` is the original, such as `gh://owner/repo#12`. `--to` must be the
checkout's `tracker` or one of its `mirrors`. When it is neither, `task`
exits 3 with `{"allow": {"path": ..., "mirror": "gh://...", "visibility": ...}}`.
`--to` equal to the original's tracker exits 2. So does an original that
already has a `Mirrored-by` line in the `--to` tracker: the copy exists.

`--title` defaults to the original's title. The skill decides what the body
holds: all the detail, or a short summary.

A link line that names an issue in a tracker that is not public is never
written into an issue in a public tracker. A tracker whose visibility the
host does not report gets the strict reading on both sides: it is not named
in a public issue, and its issues name nothing that might not be public.

| Line                           | Written when                                                                                              |
| ------------------------------ | --------------------------------------------------------------------------------------------------------- |
| `Mirrors:` in the copy         | the original's tracker is public, or the copy's tracker is private or internal                            |
| `Mirrored-by:` in the original | the original's tracker is on the allowlist, and it is private or internal or the copy's tracker is public |

When neither line can be written, `task` exits 2 before it files anything.

A copy without a `Mirrors:` line is a public copy of an issue that is not
public, and it needs approval. Without `--yes`, `task` exits 3 with
`{"approval": {"tracker": ..., "title": ..., "body": ...}}`. `body` is the
exact text that `task` will file. `[tasks] confirm_public_copy = false` in
`~/.toolfile` skips this approval.

`task` files the copy first, then reads the original again and edits it.
When the copy has a `Mirrors:` line, a failed edit leaves a correct pair:
`task` warns on stderr, exits 0 and prints the copy with
`"mirrored_by": false`. When the copy has no `Mirrors:` line, a failed edit
exits 2, and the JSON names the copy and the line to add to the original by
hand.

Without a `Mirrored-by:` line on the original, `task` cannot see an earlier
copy, and a second `task mirror` files a second one.

### Link lines

The link lines are the first lines of an issue body, up to the first blank
line. Each is `Mirrors: URI` or `Mirrored-by: URI`. A body can hold several of
each. The value names an issue the way its host does, because the `gh://`
and `glab://` schemes mean something only to the agent:

- `owner/repo#N` when both issues are on the same host;
- the issue's `https://` URL when they are on different hosts.

`task` reads all three forms: the short one, the URL, and a `gh://` or
`glab://` URI.

`lib/links.py` holds the two functions that touch them:

- `parse(body, holder) -> (mirrors, mirrored_by)`, two lists of issues. `holder`
  is the tracker of the issue that has the body, which gives a short value
  its host.
- `add(body, name, value) -> body`, which leaves a body that already has the
  line unchanged.

### task sync

With `ISSUE`, the walk starts at that issue. Without it, the walk starts at
every issue that carries a link line, open or closed, among the most recently
updated issues of the checkout's `tracker` and `mirrors`: 1000 on GitHub and
100 on GitLab. A closed original counts as a start, because a public copy of
a private original carries no line of its own.

The walk follows both kinds of link line from each issue it reads. It reads
each issue once in a run, so a loop of links ends where it began. An issue
that `task` cannot read is listed under `skipped`.

A pair is known from either side: the copy's `Mirrors:` line or the
original's `Mirrored-by:` line. Anybody can write a link line in a public
tracker, so `task sync` acts on a line only in a form that `task mirror`
writes:

- The copy's tracker is on the checkout's allowlist. Other copies are
  ignored.
- A `Mirrors:` line counts unless it is in a public issue and names an issue
  in a tracker that is not public.
- A `Mirrored-by:` line that the copy does not confirm counts only when the
  original's tracker is on the allowlist and the host reports it as private.

After the walk, `task` closes each open copy whose every original was read
and is closed. It repeats this until nothing changes, so a
chain of copies closes in one run. `task sync` never reopens an issue.

Before `task` changes the state of an issue it posts a comment on that issue:

```markdown
Closing because owner/repo#12 is closed.

<sub>Processed with care by [tasks](https://github.com/MihaiBojin/agent-plugins/tree/main/plugins/tasks).</sub>
```

The word after "with" comes from a short list (care, patience, caffeine, mild
stubbornness), picked by the issue number. `<sub>` renders the line as small
text on GitHub and GitLab. The link is the signature: a
comment that holds it is a record that `task` closed the issue.

`task sync` reports a pair whose states do not match what it expects, and
changes nothing more on it:

- an open copy whose originals are all closed and that already has a signed
  comment written by the logged-in user: somebody reopened it after `task`
  closed it, or an earlier close failed after its comment;
- a closed copy with an open original;
- a copy that `task` could not comment on or close. The run goes on.

A tracker that cannot be listed is named under `skipped`.

It prints:

```json
{
  "checked": 7,
  "closed": ["gh://..."],
  "skipped": ["gh://..."],
  "mismatched": [
    { "issue": "gh://...", "problem": "reopened after task closed it" }
  ]
}
```

The skill shows every `mismatched` entry to the user.

A walk that starts at a public issue with no link line finds nothing: its
pair is named only on the private side. `task sync` ignores the
`Public issue:` line that 0.1.0 wrote.

## Shared code

- `hosts.issue(tracker, number) -> {"title", "body", "state"}` is the only
  function that reads an issue. `mirror` and `sync` call it. `state` is `open`
  or `closed`. It also returns the texts of the issue's comments.
- `hosts.run` passes no stdin and stops a `gh` or `glab` call after 60
  seconds with a `HostError`.
- `cli.body(path)` is the only function that reads a body file. It keeps the
  bytes: no line-ending translation. `hosts.create` and the body edit write
  the temporary file the same way.
- `lib/allowlist.py` reads the two files and answers for one checkout key.

## The skill and the sync agent

The `/tasks:task` skill:

- shows the `allow` proposal with its visibility, and adds the entry with the
  Edit tool once the user answers;
- shows the `approval` draft together with its target tracker;
- for a public copy of a private task, writes a short title and two or three
  sentences with no internal detail;
- starts `task sync --repo PATH` through the `tasks:sync` agent and does not
  wait for it;
- before it closes or reopens an issue, or reports an issue's state as fact,
  waits for a running sync, and after it closes an issue runs
  `task sync --repo PATH ISSUE` and waits for the result.

`agents/sync.md` defines the `tasks:sync` agent. It runs `task sync` and
reports the closed and skipped issues. In Codex the skill calls `spawn_agent`
and tells the new agent to take the role in that file, as the
technical-writer skills do.

## dialogue

- `5#` runs `thread task 5`. `5#a` runs `thread task 5 a`.
- `thread task ID [LETTER]` takes an open thread that has no issue yet. It
  writes the thread's title, body, context, live options, the session ID and
  the thread ID to a temporary file. With `LETTER` it adds the chosen option. It then runs
  `task create --repo CWD --title TITLE --body-file FILE`.
- Exit 0: dialogue saves the `issue` on the thread. With `LETTER` it then
  records the choice exactly as `thread choose` does.
- Exit 3: dialogue prints the JSON and says to approve the destination
  through `/tasks:task`, then to repeat the marker. It saves nothing and
  records no choice.
- Any other exit, or no `task` on `PATH`: dialogue prints the reason and
  saves nothing.
- A thread with an issue shows its key under the title in `thread show`,
  `thread list --details` and `thread export`. A filed thread without a
  choice stays open.
- `decision_log.write` adds `issue-key: gh://owner/repo#12` to the front
  matter of a decision whose thread has an issue. It replaces an `issue-key`
  line that is already there.

## Delivery

Two pull requests: tasks 0.2.0 first, then the next dialogue release, which needs
`task` 0.2.0 on `PATH`.

## Left to the builder

- The `gh` and `glab` calls for reading, editing, closing, commenting and
  listing issues, each pinned to `github.com` or `gitlab.com`.
- The wording of messages and of the skill.
