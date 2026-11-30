# The tasks plugin

The `tasks` plugin files an issue from a short description. It writes to the repository's tracker by default. With
`--internal`, it writes to an internal tracker that only the user or their team can read. It can also open a reduced
public copy, which shows that work on a topic is happening and keeps the internals out of view. A person runs it through
the `/tasks:task` skill. Another plugin, dialogue first, runs the `task` CLI directly.

## Goals

- `/tasks:task <description>` files one issue in the right tracker with no further questions in the common case.
- `task create --internal` never writes to a tracker that outsiders can read.
- An internal task can get a public copy with a short title and two or three sentences on what will be fixed, improved,
  added or removed.
- `task onboard` takes an issue that is already public and opens an internal issue for the implementation. The internal
  issue holds all the detail, and pull requests reference the public issue.
- dialogue can file a task with one command and read the result as JSON.

## Non-goals

- Self-hosted GitHub or GitLab. toolfile defines only `gh://` (github.com) and `glab://` (gitlab.com).
- Listing, editing, closing or syncing issues.
- A configurable default tracker. The order below is fixed.
- The dialogue side of the integration. dialogue starts calling `task` in its own change.

## Anti-goals

- Internal detail in a public tracker. One leaked detail cannot be taken back, so every rule that guards this refuses
  and stops. None of them warns and goes on.

## Constraints

- The trackers come from `.toolfile`, specified in [toolfile/toolfile#1](https://github.com/toolfile/toolfile/pull/1),
  rules 17 to 23, with rules 17 and 18 as amended in
  [toolfile/toolfile#5](https://github.com/toolfile/toolfile/pull/5). A reader walks up from a directory, and the nearest file wins key by key. `~/.toolfile` is the lowest
  level.
- Python 3.13 run through `uv`, the same as dialogue. Tests use the standard library `unittest` and run under
  `npm test`.
- The plugin calls `gh` or `glab` and holds no tokens.
- Claude Code puts each enabled plugin's `bin/` on `PATH`, so `task` is a command in any session that has the plugin
  enabled. This is verified for Claude Code only, not for Codex.

## Approaches

- **A CLI for the fixed steps, plus a skill for judgment (chosen).** The CLI resolves the tracker, runs the safety
  checks, calls `gh` or `glab` and prints JSON. The skill writes the title, the body and the public copy, and it shows
  drafts for approval. dialogue calls the same CLI, so the safety rules live in one place.
- **A skill only.** The agent would run `gh issue create` itself. Each run would re-derive the tracker order and the
  safety checks from prose, and dialogue would have no command to call.
- **An MCP server.** It gives typed calls, but it is a process to run and configure for what one command already does.

## Names and layout

The plugin is `tasks`, at `plugins/tasks/` in this repository. The skill is `/tasks:task`. The CLI is `task`, singular,
because each call does one action.

```text
plugins/tasks/
  .claude-plugin/plugin.json
  .codex-plugin/plugin.json
  plugin.json                 generated, as for the other plugins
  bin/task                    uv script; imports lib/cli.py
  lib/                        tracker resolution, safety checks, gh and glab calls
  skills/task/SKILL.md
  tests/
  README.md  CHANGELOG.md  LICENSE
```

`.releasetools.yaml` lists `plugins/tasks`, and `npm run sync` adds it to both catalogs. `package.json` runs its tests.

## Configuration

| Key                           | Set in                                            | Meaning                                                       |
| ----------------------------- | ------------------------------------------------- | ------------------------------------------------------------- |
| `issue_tracker`               | a repository's `.toolfile`                        | The repository's tracker.                                     |
| `internal_issue_tracker`      | `~/.toolfile`, or a nearer `.toolfile` for a team | Where internal tasks go.                                      |
| `[tasks] confirm_public_copy` | `~/.toolfile` only                                | `false` files a public copy without approval. Default `true`. |

The CLI reads the config with the toolfile Python SDK from PyPI, declared as an inline script dependency of `bin/task`.
It needs `toolfile>=0.2.0`: 0.1.0 fails the read when `~/.toolfile` sets `issue_tracker`, and 0.2.0 ignores that key.
The plugin is built and tested against a stand-in for the SDK, and it ships after 0.2.0 is on PyPI. No git pin and no
stopgap reader.

## Which tracker a task goes to

A plain `task create` takes the first of these that is set:

1. `issue_tracker`.
2. `internal_issue_tracker`.
3. The tracker of the `origin` remote of the repository at `--repo`. `github.com` maps to `gh://`, and `gitlab.com`
   maps to `glab://`. Any other host is an error that names the host.

When none is set, the CLI exits 1 and names the keys it looked for.

The project tracker is the first of items 1 and 3 that is set. Item 2 never counts. A public copy goes to the project
tracker, and the safety checks compare against it.

`task create --internal` uses `internal_issue_tracker` only. When that key is unset, the CLI exits 1 and says so. It
never falls back (toolfile rule 20).

## Safety checks for internal filing

Before it files anything with `--internal`, and before `task onboard`, the CLI refuses and exits 2 when either check
fails:

- The internal tracker is the project tracker.
- The tracker host does not report the internal repository as private. `gh repo view --json visibility` must return
  `PRIVATE` or `INTERNAL`. On GitLab, the project's `visibility` must be `private` or `internal`.

A committed repository `.toolfile` may point `internal_issue_tracker` anywhere. That is why the second check exists.

## Lint

Every `task` command checks `~/.toolfile` on its own. When that file sets `issue_tracker`, the command prints a warning
to stderr and goes on. The warning says that `issue_tracker` belongs to a repository and that `internal_issue_tracker`
sets the user's default. `task lint` runs only these checks and exits 0 with no output when none fires.

toolfile rule 17 makes the SDK drop `issue_tracker` from the user file, so the lint cannot see it through the SDK. The
lint parses `~/.toolfile` with `tomllib`, as rule 17 says to.

`confirm_public_copy` is read from that same parse and from nowhere else. A committed repository `.toolfile` can come
from people outside the user's team, so it must not be able to turn off approval of a public copy.

## The CLI

```text
task create --repo PATH --title TEXT --body-file FILE [--internal]
            [--public-title TEXT --public-body-file FILE] [--yes]
task onboard --repo PATH ISSUE --body-file FILE
task lint
```

- `--repo` is required. It is the directory whose `.toolfile` levels and `origin` remote the CLI reads. It may be a
  directory outside any repository. Then only `internal_issue_tracker` can apply.
- `--public-title` and `--public-body-file` are accepted only with `--internal`. They open the public copy in the
  project tracker. Without a project tracker, the CLI exits 1.
- A public copy needs approval. Without `--yes`, and while `confirm_public_copy` is `true`, the CLI files nothing. It
  prints the public draft as JSON and exits 3. The caller shows the draft, gets approval, and runs the command again
  with `--yes`. dialogue gets the same exit code, so it cannot file a public copy unseen.
- `ISSUE` is a tracker URI with a number, `gh://owner/repo#123`, in any repository. The host must report that
  repository as public, and it must not be the internal tracker; otherwise the CLI exits 2. `task onboard` reads the
  public issue's title with `gh issue view` or `glab issue view` and gives the internal issue the same title. The
  internal body starts with a link to the public issue, followed by the body file.
- The internal issue links to the public copy or the onboarded issue. The public issue never links to the internal one.
- With a public copy, the CLI files the public issue first, then the internal issue with the link. When the internal
  call fails, the CLI exits 2 and still prints JSON with `public`, so the caller does not file a second copy. The
  caller finishes the task with `task onboard` on that public issue.

On success the CLI prints one JSON object and exits 0:

```json
{
  "issue": "gh://owner/private#12",
  "url": "https://github.com/owner/private/issues/12",
  "public": {
    "issue": "gh://owner/repo#40",
    "url": "https://github.com/owner/repo/issues/40"
  }
}
```

`public` is present only when a public copy was filed or onboarded.

| Exit | Meaning                                                                                                                                             |
| ---- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0    | Filed.                                                                                                                                              |
| 1    | No tracker is set for this request.                                                                                                                 |
| 2    | Refused or failed: a safety check, an unsupported scheme or host, a `gh` or `glab` error. When a public issue was already filed, the JSON names it. |
| 3    | A public copy waits for approval. Nothing was filed.                                                                                                |

## The skill

`/tasks:task <description>` does the judgment steps and calls the CLI for the rest:

- It finds the repository from the working directory. When more than one repository could match, as in a directory
  that holds several checkouts, it asks the user which one.
- It writes the title and the body from the description and the session. A task filed in a public tracker keeps all
  its detail.
- With "internal" in the request, it adds `--internal`. When the user also wants a public copy, it drafts a short
  title and two or three sentences on what will change, with no internal detail.
- On exit 3 it shows the public draft. It runs the command again with `--yes` only after the user approves.
- For an existing public issue, it runs `task onboard`.
- When it opens a pull request for an onboarded task, it references the public issue in that pull request.

## dialogue integration

dialogue runs `task create` and records the result in the decision record's front matter as
`issue-key: gh://owner/repo#123`. `decision_log.write` already keeps extra front-matter lines when it rewrites a
record, so this needs no change to how records are stored.

## Left to the builder

- How `lib/` splits into modules.
- The exact wording of errors and of the lint warning.
- The GitLab visibility call, through `glab api`.
- How tests stand in for `gh`, `glab` and the toolfile SDK. `npm run test:python` lists each plugin's test directory
  and runs `python3 -m unittest` with no `uv` dependencies installed, so `plugins/tasks/tests` is added there.
- The JSON shape printed with exit 3.
