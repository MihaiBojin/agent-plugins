# tasks

Newest release first. Each says what changed, and the choices behind it.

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
