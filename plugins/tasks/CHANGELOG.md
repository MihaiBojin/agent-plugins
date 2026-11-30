# tasks

Newest release first. Each says what changed, and the choices behind it.

## 0.1.0 - 2026-11-30

The `task` skill files an issue from a short description, in the tracker that `.toolfile` names. `task create --internal` files in `internal_issue_tracker`, optionally with a public copy that the user approves first. `task onboard` opens an internal issue for an existing public one. `task lint` warns when `~/.toolfile` sets `issue_tracker`.

### Choices

The CLI enforces approval of a public copy: without `--yes` it files nothing and exits 3, so a caller with no user present, such as dialogue, cannot publish a draft nobody saw. `confirm_public_copy` is read from `~/.toolfile` only, because a repository `.toolfile` can be committed by people outside the user's team.

An internal filing also checks that the host reports the tracker as private, since any committed `.toolfile` may point `internal_issue_tracker` anywhere. A visibility lookup that fails counts as not private.

The public copy is filed before the internal issue, so the internal issue can link to it. When the internal filing then fails, the JSON still names the public issue, and `task onboard` finishes the task without a second public copy.

An `origin` remote on a host other than github.com or gitlab.com leaves the project tracker unknown for an internal filing instead of failing it. The visibility check still runs.
