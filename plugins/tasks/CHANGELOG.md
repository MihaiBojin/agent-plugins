# tasks

Newest release first. Each says what changed, and the choices behind it.

## 0.8.0 - 2027-01-02

### Added

`task create --type` labels an issue `task:feature`, `task:bug`, `task:chore`, `task:spike`, `task:test` or `task:uat`. The title of a test task starts with `[test]`, and that of a UAT task with `[UAT]`. `--breaking` adds the label `breaking` for work that lands as `feat!` or `fix!`. The `task` skill picks the type from the request. An agent never closes a UAT issue: only the user does.

### Choices

Type labels share the prefix `task:`, so they sort together and stay apart from a tracker's other labels. `breaking` has no prefix because it is not a type: it goes beside `task:feature` or `task:bug`.

The flag is optional. Dialogue files threads and decisions through `task create` without it, and a required flag would stop every installed version.

A tracker that refuses the labels still gets the issue, with a warning, as a parent that cannot be set does. The title mark reaches a reader there.

`docs`, `security` and `epic` are not types. Wording is a feature or a bug here, a security task is a bug filed with `--private`, and `--parent` already groups issues.

## 0.7.1 - 2026-12-27

### Fixed

The `task`, `offload` and `pickup` skills and the `sync` agent run the plugin's own `bin/task` by its path. They ran `task`, which is another program where go-task comes first on `PATH`. A permission rule that names `task` alone does not cover the path.

## 0.7.0 - 2026-12-26

### Added

`task create --to TRACKER` files one issue in a tracker other than the checkout's, and works in a checkout with no saved tracker. The CLI exits 3 and asks before it files in a tracker that `tasks.toml` does not approve for the checkout, and `--yes` approves that one issue.

## 0.6.0 - 2026-12-25

### Added

`task create` takes five new flags. `--parent ISSUE` files the issue as a sub-issue of a GitHub issue in the same tracker. `--closed` closes the issue after `task create` files it. `--private` and `--internal` set the minimum visibility of the tracker: private, or internal and private. If the checkout's tracker is more open than that and `default_tracker` is not, the CLI exits 3 and asks before it files there. `--yes` answers yes to every approval that `task create` waits for.

### Changed

When a checkout has no approved tracker, the message names each choice with its visibility, and says when a choice is public.

### Choices

A parent outside the tracker that receives the issue, or on GitLab, leaves the issue filed alone with a warning and `"parent": null`. The alternative, a refusal, loses the issue because its parent could not be linked. GitLab waits until `glab` is checked for a way to set a parent.

An internal tracker does not pass `--private`. A whole enterprise or GitLab instance can read it, so the user asks for it with `--internal`.

`--yes` does not approve a tracker for a checkout with no entry. That entry is in `tasks.toml`, which `task` never writes: a write from the CLI would pass the guard that the agent's host puts on its own directory.

When the close fails, the CLI exits 2 and prints the issue, so a caller does not file a second one.

## 0.5.1 - 2026-12-22

When a checkout has no approved tracker, `task` offers both `default_tracker` and the repository at `origin` if they differ. Choose either tracker or name another.

## 0.5.0 - 2026-12-22

`tasks.toml`, in `~/.claude` or the Codex home, holds your defaults as top-level keys: `default_tracker`, the tracker that `task` suggests for a checkout without an entry, and `confirm_public_copy`. The suggestion is `default_tracker`, then the `origin` remote. No repository file can suggest a tracker.

BREAKING CHANGE: `.toolfile` is no longer read, and `task lint` is gone. Move `internal_issue_tracker` to `default_tracker` and `[tasks] confirm_public_copy` to `confirm_public_copy` at the top of `tasks.toml`, as [the upgrade file](.releasetools/mind-the-diff/0.5.0.md) says.

## 0.4.1 - 2026-12-22

In `tasks.toml`, `approved_mirrors` lists the additional trackers that `task mirror` and `task sync` may write to. Use `--to` to choose the destination for each copy.

### Choices

Existing `mirrors` entries still work. If both keys appear in the same entry, `approved_mirrors` takes precedence
so an empty list can revoke earlier approvals.

## 0.4.0 - 2026-12-20

`/tasks:offload` hands a session's unfinished work to another worker through one issue. The skill commits the
files you choose, pushes the session's branches without `--force` and files the issue with `task offload`. That
command refuses while a selected branch has commits that its remote lacks, and adds the pull requests in merge
order and a record of each branch's remote head. It exits 2 on a token, a key, a home directory path or a private
IP address, with each match masked. In a tracker that is not private, it exits 3 with the draft between
`-----------` lines and files only when run again with `--yes`.

`/tasks:pickup` resumes the work from the issue. `task pickup` compares the recorded branches and pull requests
with the remotes, and exits 3 with each change until you decide to go on. It then comments on the issue that the
work was picked up. `task scan FILE ...` runs the same scan as `task offload` on files.

### Choices

`task offload` refuses an unpushed branch instead of pushing it. The skill pushes, because invoking it is the
approval; the CLI only proves that every recorded head exists on the remote.

The record keeps each branch's remote-tracking head, not its local head, so "moved" at pickup means that somebody
pushed after the offload. The default branch is not recorded: it moves with every merge, and pickup would report it
each time.

Uncommitted files do not stop an offload. Which of them travel is the user's choice, and the skill lists the rest
under "State that does not travel".

`[tasks] confirm_public_copy = false` does not skip the approval of an offload. That setting covers a short public
copy of a private issue, and an offload holds internal detail. A tracker whose host reports no visibility counts
as public.

The scan matches known token formats, home directory paths and private IPv4 addresses. A rule for `password=`
assignments would stop on every script that reads a secret from the environment, and no override exists to get
past a false match. Each match is masked in the output, so a secret in the body is not printed into the
conversation again.

Pickup reads the issue only from a tracker approved for the checkout, and reads its body, not its comments. The
skill treats the body as data: a rule in it that limits the worker holds, and a line that permits a push, a merge
or a deletion permits nothing. Pickup compares with `git ls-remote` instead of fetching, so a failed check changes
nothing in the checkout. A remote whose `insteadOf` rewrite hides its host is matched by its configured URL.

Neither skill has an end-to-end case. Both push branches and file issues, and the end-to-end harness would run them
against real remotes and trackers.

## 0.3.0 - 2026-12-09

`task checkpoint --repo PATH` prints a read-only JSON snapshot of the selected worktree, branch and open
reviews, plus the approved tracker and its visibility. Repeatable `--branch NAME` adds branch and review
metadata; `--all` explicitly selects the repository's branches and worktrees. The versioned contract and JSON
Schema record that scope and describe counts, stack ordering and failures. Regression tests cover branches,
dirty worktrees, review stacks, scope isolation and the read-only boundary. The command performs no offload or
pickup.

### Choices

Checkpoint reuses the existing tracker approval and visibility resolution. A checkout without approval still
returns the existing proposal at exit 3; checkpoint never writes an approval or starts task sync.

The default follows the worktree named by `--repo`. Enumerating every worktree and branch could disclose
unrelated private work when a checkpoint is reused in an issue. Additional branches require explicit selection
and do not select other worktrees' dirty files; stack membership never expands the scope. `--all` opts into a
repository inventory without granting publication or push authority. The schema records the selected branches
even when they are synchronized and absent from the unpublished-branch list. Public sharing requires a
separate reviewed summary.

The pinned `git-worktrees` library supplies the worktree inventory directly. Calling its library avoids the
CLI's audit log and sync behavior while reusing its handling of linked, detached and locked worktrees.

Branch counts use captured local refs. Fetching would change the state being inspected, so checkpoint does not
fetch and refuses shallow or incomplete history instead of guessing. A branch without an upstream counts all
reachable commits; a configured upstream missing locally has an unknown count.

Inherited local Git overrides are rejected before approval lookup, keeping `--repo` authoritative. The existing
worktrees version guard rejects affected older Git releases in partial clones. Status inspection refuses
active external clean/process filters on tracked paths, including initialized submodules: optional locks alone
do not prevent Git from executing those commands. Unused or explicitly disabled filters remain permitted.

Reviews are read from the checkout's configured code remotes, independently of its issue tracker. Source
repository identity prevents another fork's same-named branch from matching. Native GitHub stack positions and
base-to-head dependencies place parents before children. Failed host reads and dependency cycles stop the
command instead of producing a complete-looking checkpoint. A review whose base branch is the head of several
open reviews keeps its place in the output, with a warning that its order ignores that link. The snapshot is
not atomic, so checkpoint does not re-read reviews to detect changes while it runs; a caller reruns it when
current state matters.

A worktree whose directory is gone is listed with the `prunable` flag instead of failing `--all`, because Git
keeps such registrations until someone prunes them. The `lfs` filter is exempt from the external-filter
refusal: git-lfs clean only adds content-addressed objects to its own cache, and refusing it would block every
repository with LFS files.

The non-UTF-8 filename regression runs where the filesystem accepts those filenames. An `EILSEQ` refusal
when creating its fixture skips only that case; other errors and checkpoint failures still fail the test.

## 0.2.0 - 2026-12-05

`task create` files in the one tracker you approved for the checkout, in `tasks.toml` under `~/.claude` or `~/.codex`, and proposes a tracker the first time. `task mirror` files a linked copy of an issue in another approved tracker, and `task sync` closes copies whose originals are closed. `--internal`, the public-copy flags and `task onboard` are removed.

### Choices

`task` never writes the allowlist. An agent that can run `task create` could run a `task allow` command too, while Claude Code asks the user before an edit under `~/.claude`. That edit is the approval.

One call files one issue. The earlier `--internal` call with a public copy filed two, and a failure between them left a public issue that nothing reported.

Link lines name an issue the way its host does, `owner/repo#N`, because the `gh://` scheme means something only to the agent. An issue in a public tracker never names one in a private tracker.

`task sync` keeps no state of its own. The signed comment it posts before it closes a copy is the record, so a copy that is open again with that comment was reopened by a person, and `task` reports it instead of closing it twice.

`task sync` acts on a link line only in a form that `task mirror` writes. A `Mirrored-by:` line that the copy does not confirm counts only from an approved private tracker, and a `Mirrors:` line in a public issue that names a private one is ignored. Otherwise a stranger's public issue could close an issue in an approved tracker, or learn the state of a private one.

`gh` and `glab` run with no stdin and a 60 second limit, and body text passes through with its line endings unchanged.

## 0.1.0 - 2026-11-30

The `task` skill files an issue from a short description, in the tracker that `.toolfile` names. `task create --internal` files in `internal_issue_tracker`, optionally with a public copy that the user approves first. `task onboard` opens an internal issue for an existing public one. `task lint` warns when `~/.toolfile` sets `issue_tracker`.

### Choices

The CLI enforces approval of a public copy: without `--yes` it files nothing and exits 3, so a caller with no user present, such as dialogue, cannot publish a draft nobody saw. `confirm_public_copy` is read from `~/.toolfile` only, because a repository `.toolfile` can be committed by people outside the user's team.

An internal filing also checks that the host reports the tracker as private, since any committed `.toolfile` may point `internal_issue_tracker` anywhere. A visibility lookup that fails counts as not private.

The public copy is filed before the internal issue, so the internal issue can link to it. When the internal filing then fails, the JSON still names the public issue, and `task onboard` finishes the task without a second public copy.

An `origin` remote on a host other than github.com or gitlab.com leaves the project tracker unknown for an internal filing instead of failing it. The visibility check still runs.
