# Checkpoint JSON contract

```text
task checkpoint --repo PATH [--branch NAME ... | --all]
```

`PATH` is a directory inside the main checkout or one of its linked worktrees. By default, the command reads only
that worktree's status, its checked-out branch and matching open reviews. It prints one JSON object on stdout
without writing a checkpoint file. A caller can capture stdout when it wants to keep the result.

The success shape is defined by [checkpoint.schema.json](checkpoint.schema.json), using JSON Schema Draft
2020-12. Its `schema_version` is `1`, independently of the plugin version. Consumers should check that version
before interpreting the fields. Array ordering and relationships between records are specified below as well
as the field types in the schema.

## Selection and privacy

```shell
task checkpoint --repo /work/project-top
task checkpoint --repo /work/project-top --branch stack/base --branch stack/middle
task checkpoint --repo /work/project --all
```

The first command selects the worktree containing `--repo` and its checked-out branch. A subdirectory selects
the same containing worktree; the shell's working directory does not change this selection. A detached checkout
has no selected branch unless one is added explicitly. An unborn checkout contributes its branch name to the
scope, but has no commit or branch-tip record to invent.

Each `--branch NAME` adds an exact local branch name to the selected set. Repeated names are deduplicated.
Additional branches contribute branch and review metadata only: selecting a branch does not inspect the status
or filenames of another worktree holding it. Use a separate `--repo` invocation to inspect that checkout.
Invalid explicit branch names fail at exit 2 without querying open reviews.

`--all` explicitly selects every local branch and every non-bare worktree registered with the repository. It
cannot be combined with `--branch`. Unselected worktrees are excluded before status inspection, so a dirty,
missing or filtered worktree outside the selection neither contributes data nor blocks the default checkpoint.
Neither branch dependencies nor native review-stack membership expands the selection automatically.

The required `scope` object records exactly what was selected:

| Field       | Meaning                                                                                             |
| ----------- | --------------------------------------------------------------------------------------------------- |
| `mode`      | `selected` for the default and `--branch`, or `all` for `--all`.                                    |
| `branches`  | Sorted, unique selected branch names, including synchronized branches and an unborn current branch. |
| `worktrees` | Selected absolute worktree paths, in the same order as the top-level `worktrees` array.             |

Every top-level branch `name` and review `head` belongs to `scope.branches`; every dirty path belongs to
`scope.worktrees`. The `branches` array can be empty even when `scope.branches` is nonempty because a selected
branch may already be synchronized. In `selected` mode, `scope.worktrees` and `worktrees` contain exactly the
one checkout selected by `--repo`.

Treat the result as private local information. Selected branch names, filenames, absolute paths and private
review or tracker URLs can still be sensitive. Tracker approval, checkpoint success and opting into `--all`
grant no permission to push branches, publish a checkpoint or attach it to an issue. A public handoff needs a
separate minimal summary whose exact content and destination the user approves.

## Result and exit status

| Exit | Stdout                                                               | Meaning                                                                                                     |
| ---- | -------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| 0    | A checkpoint object matching schema version 1                        | Selected Git and review reads succeeded; visibility may be `null`. Inspect `warnings` for discovery limits. |
| 2    | No success object                                                    | Refused or failed; stderr explains the reason.                                                              |
| 3    | The existing `{"allow": {"path", "tracker", "visibility"}}` proposal | No tracker is approved for the checkout. The command writes no approval.                                    |

The exit-3 object is the same approval response as `task create` and is not a checkpoint object. Conflicting
entries in the approval files fail at exit 2. A public tracker requires no additional public-copy approval for
this read-only command.

Inherited local Git overrides, such as `GIT_DIR` or `GIT_INDEX_FILE`, fail at exit 2 before approval lookup so
`--repo` selects both the checkout and its approval. The error names the variables to unset before retrying.

| Field            | Type             | Meaning                                                                               |
| ---------------- | ---------------- | ------------------------------------------------------------------------------------- |
| `schema_version` | integer          | Always `1` for this contract.                                                         |
| `scope`          | object           | The selected branch names and worktree paths, with selection mode.                    |
| `branches`       | array            | Selected branches ahead of their upstream, or without a usable upstream ref.          |
| `dirty`          | array            | Selected worktrees with changed or untracked files, with filenames only.              |
| `pulls`          | array            | Open reviews with selected head branches, ordered with parents first.                 |
| `worktrees`      | array            | The selected checkout, or all registered non-bare worktrees when `--all` is supplied. |
| `tracker`        | string           | The approved tracker URI, exactly as `task create` resolves it.                       |
| `visibility`     | string or null   | `public`, `private`, `internal`, or `null` when the host cannot report it.            |
| `warnings`       | array of strings | Discovery limits, such as an absent or unsupported remote.                            |

All fields are present on success, including empty arrays and explicit nulls. The approved tracker is
authoritative even when `default_tracker` has since changed. It may be a separate private task repository; review
discovery uses the checkout's code remotes independently.

## Branches

Each item has `name`, `head_sha`, `upstream`, `upstream_status` and `commits`. Items are sorted by branch name.
`head_sha` is the captured local branch head, as a full lowercase 40- or 64-digit hexadecimal object ID.
`upstream` is a full local ref, such as `refs/remotes/origin/feature` or `refs/heads/main`, or `null`.

| `upstream_status` | `upstream`                     | `commits`                                                                          | Inclusion rule                                               |
| ----------------- | ------------------------------ | ---------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| `present`         | Configured ref present locally | Commits reachable from the captured branch head but not the captured upstream head | Include only when the count is greater than zero.            |
| `none`            | `null`                         | All commits reachable from the branch head                                         | Include every selected branch without a configured upstream. |
| `missing`         | Configured ref absent locally  | `null`                                                                             | Include the branch; the missing ref prevents a comparison.   |

A divergent branch is included when it has commits ahead, even if it is also behind. A fully synchronized or
behind-only branch is absent. Only names in `scope.branches` are considered; explicitly selected branches need
not be checked out in a worktree. A detached HEAD is represented in `worktrees` rather than invented as a branch.

Counts describe local history. They do not prove which commits a remote has now: checkpoint never fetches.
For `none`, the count includes shared ancestors and is not a claim that every counted commit is unpublished.
Shallow history or unavailable objects prevent exact counts and cause exit 2 instead of a partial count or
implicit fetch.

## Worktrees and dirty files

Each `worktrees` item has:

| Field      | Meaning                                                                                                         |
| ---------- | --------------------------------------------------------------------------------------------------------------- |
| `path`     | Absolute local path.                                                                                            |
| `branch`   | Branch name, or `null` when detached.                                                                           |
| `head_sha` | Full local head object ID, or `null` for an unborn checkout.                                                    |
| `main`     | Whether this is the original checkout.                                                                          |
| `flags`    | Worktree flags: `detached`, `locked`, or `prunable`. The inventory recognizes `bare` records and excludes them. |

When selected, the main checkout comes first, followed by selected linked worktrees in path order. A worktree
from a different repository is not included merely because it shares a parent directory. A worktree whose
directory no longer exists is listed with the `prunable` flag and has no status, so it never appears in `dirty`.
Any other inaccessible selected worktree fails the checkpoint: the command cannot establish that it is clean.
Registration metadata locates the worktrees; status inspection is limited to the selected paths. A bare
repository also fails.

Each `dirty` item is `{"path": ABSOLUTE_PATH, "files": [RELATIVE_PATH, ...]}`. Only dirty worktrees appear.
`files` contains sorted, unique names relative to that worktree, including staged changes, unstaged changes,
conflicts and all untracked files. A rename reports both its source and destination. Ignored files are excluded.

File contents, diffs and commit messages are not read into the result. Unignored `.env` filenames can appear
like other filenames; their contents do not. Git's NUL-delimited records preserve names with spaces, tabs,
newlines and non-ASCII characters. JSON escaping does not change those names after decoding. Worktree paths
remain local absolute paths; this output has not been redacted for public issue filing.

## Open reviews and stack order

Each `pulls` item has:

| Field             | Meaning                                                               |
| ----------------- | --------------------------------------------------------------------- |
| `repository`      | Target repository URI, `gh://owner/repo` or `glab://group/project`.   |
| `number`          | Positive pull request or merge request number within that repository. |
| `url`             | Review URL on the host.                                               |
| `base`            | Target branch name.                                                   |
| `head`            | Source branch name.                                                   |
| `head_sha`        | Full source head SHA reported by the host.                            |
| `head_repository` | Source repository URI.                                                |
| `stack_order`     | Zero-based index of this review in the complete `pulls` array.        |
| `stack`           | Native GitHub stack metadata, or `null`.                              |

Discovery reads configured fetch remotes on supported hosts, GitHub.com and GitLab.com. It considers only
selected branch names, including fully pushed branches absent from `branches`. A review must identify a known
source repository as well as a matching branch name; an unrelated fork's same-named branch does not match.
Draft reviews are included. A local head may be ahead of or otherwise differ from the host's `head_sha`; that
difference does not hide the review. The two SHAs identify different observations.

Only reviews whose head is in `scope.branches` appear. `stack` comes from each selected GitHub pull request's
own native stack metadata. A non-null `stack` has positive integer fields `id`, `number`, `position` and
`size`; `position` is one-based within that native stack. It may have gaps between displayed reviews when other
stack members are unselected. GitLab and GitHub reviews outside a native stack have `stack: null`. The selected
review's base and native stack metadata remain facts about that review; they do not select additional members.
Other open reviews in the listing establish ordering without adding their records or worktrees to the
checkpoint.

Native membership and branch dependencies place parents before children. A dependency compares both repository
identity and branch name: the child's base in its target repository matches the parent's head in its source
repository. Ordering is deterministic across independent stacks. `stack_order` is a global display order,
not a native stack position or permission to merge. Selected reviews in the same native stack are ordered by
`position`. Cycles between branch and stack order fail at exit 2. When several open reviews share the head
branch that a review targets, that link is ambiguous: `stack_order` ignores it and `warnings` says so.

Absent, unsupported or unrecognized remotes are reported in `warnings`; no supported remotes can therefore
produce an empty `pulls` array with a warning. With no selected branches, review discovery is skipped. A host
timeout, failed read or malformed required review data instead fails at exit 2. These cases are not reported as
proof that no open reviews exist.

## Read-only boundary and snapshot limits

Checkpoint reuses the tasks approval and visibility functions and the pinned `git-worktrees==0.16.0` library's
worktree inventory. It does not call worktrees commands that sync, create audit logs or write caches. Git reads
disable optional writes and implicit object fetching. Host requests only read repository visibility, GitLab
project IDs and open reviews.

Partial clones must use a Git version that honors lazy-fetch suppression; the existing worktrees version guard
refuses affected older releases. Before status inspection, checkpoint checks selected worktrees' tracked paths,
including those in initialized submodules, for active external clean/process filters. Git can execute these
filters even with optional writes disabled, so their use causes exit 2. The `lfs` filter is the exception:
git-lfs clean only adds content-addressed objects to its own cache under `.git/lfs`, so repositories with Git
LFS files stay readable. Unused or explicitly disabled filters do not block the checkpoint. The command does
not change repository configuration to lift these refusals.

The command does not fetch, push, commit, stage, stash, switch branches, prune worktrees, write approvals, create
or edit issues, comment, merge, or run `task sync`. Offload, pickup, secret scanning and collection of files
outside the repository are outside this command.

This is a sequence of reads, not an atomic transaction across Git and the hosts. Another process can change a
branch, worktree or review while the command runs. Captured heads make the observations explicit; rerun the
checkpoint when current state matters. Successful output with warnings must not be interpreted as complete
coverage of unsupported repositories or data outside the recorded scope.

## Example

This example runs `task checkpoint --repo /work/project-top --branch stack/base`. The current branch is
`stack/top`; `stack/base` was explicitly added. The lower review is already pushed and therefore absent from
`branches`, while remaining in `scope.branches` and `pulls`. The upper review's host head is one commit behind
the local branch head. Only `/work/project-top` contributes worktree status. The private issue tracker differs
from the code repository.

```json
{
  "schema_version": 1,
  "scope": {
    "mode": "selected",
    "branches": ["stack/base", "stack/top"],
    "worktrees": ["/work/project-top"]
  },
  "branches": [
    {
      "name": "stack/top",
      "head_sha": "5555555555555555555555555555555555555555",
      "upstream": "refs/remotes/origin/stack/top",
      "upstream_status": "present",
      "commits": 1
    }
  ],
  "dirty": [
    {
      "path": "/work/project-top",
      "files": ["notes.txt", "src/main.py"]
    }
  ],
  "pulls": [
    {
      "repository": "gh://owner/project",
      "number": 41,
      "url": "https://github.com/owner/project/pull/41",
      "base": "main",
      "head": "stack/base",
      "head_sha": "3333333333333333333333333333333333333333",
      "head_repository": "gh://owner/project",
      "stack_order": 0,
      "stack": { "id": 500, "number": 7, "position": 1, "size": 2 }
    },
    {
      "repository": "gh://owner/project",
      "number": 42,
      "url": "https://github.com/owner/project/pull/42",
      "base": "stack/base",
      "head": "stack/top",
      "head_sha": "4444444444444444444444444444444444444444",
      "head_repository": "gh://owner/project",
      "stack_order": 1,
      "stack": { "id": 500, "number": 7, "position": 2, "size": 2 }
    }
  ],
  "worktrees": [
    {
      "path": "/work/project-top",
      "branch": "stack/top",
      "head_sha": "5555555555555555555555555555555555555555",
      "main": false,
      "flags": []
    }
  ],
  "tracker": "gh://owner/private-tasks",
  "visibility": "private",
  "warnings": []
}
```
