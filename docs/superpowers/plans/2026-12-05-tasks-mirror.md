# tasks 0.2.0 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `task create` files in one allowlisted tracker for each checkout, `task mirror` files a linked copy, and `task sync` closes copies whose originals are closed.

**Architecture:** `lib/cli.py` holds the three commands. `lib/allowlist.py` reads the per-machine files, `lib/links.py` reads and writes link lines, and `lib/hosts.py` holds every `gh` and `glab` call. Tests run the CLI as a subprocess against the fake `gh` and `glab` in `tests/fakes.py`.

**Tech Stack:** Python 3.13 standard library, `toolfile>=0.2.0`, `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-05-tasks-mirror-design.md`

## Global Constraints

- Exit codes: 0 done, 2 refused or failed, 3 waits for approval with JSON on stdout.
- `task` never writes `~/.claude/tasks.toml` or `$CODEX_HOME/tasks.toml`.
- Every `gh` and `glab` call names `github.com` or `gitlab.com`.
- A link line naming an issue in a tracker that is not public is never written into an issue in a public tracker.
- Body text passes byte for byte: files open with `newline=''`.
- Signature link: `https://github.com/MihaiBojin/agent-plugins/tree/main/plugins/tasks`.
- Test command for every task: `python3 -B -m unittest discover -s plugins/tasks/tests`.

## Review Focus

- A loop of link lines (A mirrors B, B mirrors A): `task sync` must end and read each issue once.
- A body with CRLF line endings and link lines: `links.add` must keep every byte of the rest.
- An allowlist table for the main checkout, with `--repo` pointing at a linked worktree.
- A `Mirrored-by` edit that fails after the copy is filed, with and without a `Mirrors` line in the copy.
- A copy reopened after `task` closed it: reported, not closed again.

---

### Task 1: Issue references and link lines

**Files:** modify `plugins/tasks/lib/trackers.py`; create `plugins/tasks/lib/links.py`, `plugins/tasks/tests/test_links.py`; modify `plugins/tasks/tests/test_trackers.py`.

**Interfaces:**

- Produces: `trackers.ref(tracker, number, holder) -> str` (`owner/repo#N` when `tracker.scheme == holder.scheme`, else `issue_url`).
- Produces: `trackers.parse_ref(text, holder) -> (Tracker, int)`; accepts `owner/repo#N`, a github.com or gitlab.com issue URL, and a `gh://` or `glab://` URI; raises `ValueError`.
- Produces: `links.parse(body, holder) -> (list, list)` of `(Tracker, int)`; a value that cannot be read is skipped.
- Produces: `links.add(body, name, value) -> str`; `name` is `Mirrors` or `Mirrored-by`.

- [ ] Tests: `ref` same host and cross host; `parse_ref` for the three forms and a bad value; `parse` with several lines of each kind, with CRLF, and with link-like lines below the first blank line ignored; `add` to a body with no lines, to a body with lines, twice (unchanged), and with CRLF below it preserved.
- [ ] Run, see them fail, implement, run, commit.

### Task 2: The allowlist

**Files:** create `plugins/tasks/lib/allowlist.py`, `plugins/tasks/tests/test_allowlist.py`.

**Interfaces:**

- Produces: `allowlist.key(repo: Path) -> str`, the main checkout root from `git rev-parse --path-format=absolute --git-common-dir`, else the resolved directory.
- Produces: `allowlist.files(home: Path) -> list[Path]`.
- Produces: `allowlist.read(key, files) -> Entry | None`; `Entry.tracker: Tracker`, `Entry.mirrors: list[Tracker]`, `Entry.allowed() -> list[Tracker]`; raises `ValueError` naming the file.

- [ ] Tests: no files gives `None`; one entry; mirrors joined from both files; two different trackers raise and name both files; a bad URI raises and names the file; bad TOML raises; `key` of a linked worktree is the main checkout; `key` outside a repository is the directory; `CODEX_HOME` moves the second file.
- [ ] Run, see them fail, implement, run, commit.

### Task 3: Host calls

**Files:** modify `plugins/tasks/lib/hosts.py`, `plugins/tasks/tests/test_hosts.py`, `plugins/tasks/tests/fakes.py`.

**Interfaces:**

- Produces: `hosts.issue(tracker, number) -> {'title', 'body', 'state'}`, `state` is `open` or `closed`. It replaces `hosts.title`.
- Produces: `hosts.edit_body(tracker, number, body)`, `hosts.comment(tracker, number, text)`, `hosts.close(tracker, number)`.
- Produces: `hosts.comments(tracker, number) -> list[str]`, `hosts.linked(tracker) -> list[int]` (open issues whose body has a link line).
- Changes: `hosts.run` passes `stdin=subprocess.DEVNULL` and `timeout=60`; a timeout raises `HostError`. `hosts.create` writes the temporary file with `newline=''`.

- [ ] Tests: `issue` for gh (`OPEN`) and glab (`opened`, `description`); `create` and `edit_body` pass a CRLF body unchanged; `comment`, `close`, `comments`, `linked` call the pinned host; a hung executable raises `HostError` (patch the timeout to 1 second); stdin is not inherited.
- [ ] Run, see them fail, implement, run, commit.

### Task 4: task create through the allowlist

**Files:** modify `plugins/tasks/lib/cli.py`, `plugins/tasks/tests/test_cli.py`.

**Interfaces:**

- Consumes: Tasks 2 and 3.
- Produces: `cli.body(path) -> str`; `cli.entry(repo, config, remote) -> Entry`, which raises `Stop(3, ..., {'allow': {'path', 'tracker', 'visibility'}})`.
- Removes: `--internal`, `--public-title`, `--public-body-file`, `onboard`, `check_internal`, `internal_and_project`, `need`.

- [ ] Tests: no entry exits 3 with the proposal in the order issue_tracker, internal_issue_tracker, origin, `null`, and files nothing; an entry files in its tracker whatever `.toolfile` says; a CRLF body arrives unchanged; `--internal` is rejected by the parser; conflicting files exit 2; lint and the missing-repo and missing-host tests still pass.
- [ ] Run, see them fail, implement, run, commit.

### Task 5: task mirror

**Files:** modify `plugins/tasks/lib/cli.py`, `plugins/tasks/tests/test_cli.py`.

**Interfaces:** consumes Tasks 1 to 4. `task mirror --repo PATH ISSUE --to TRACKER --body-file F [--title T] [--yes]`.

- [ ] Tests: `--to` not allowed exits 3 with `allow.mirror`; `--to` equal to the original's tracker exits 2; an existing `Mirrored-by` in `--to` exits 2; public to private writes `Mirrors` only; public to public writes both; private to public exits 3 with the exact body, then with `--yes` files a copy with no `Mirrors` line and writes `Mirrored-by`; private to public with the original's tracker off the allowlist exits 2 before filing; `confirm_public_copy = false` skips the approval; the title defaults to the original's; a failed edit with a `Mirrors` line exits 0 with `mirrored_by: false`; a failed edit without one exits 2 and names the copy and the line.
- [ ] Run, see them fail, implement, run, commit.

### Task 6: task sync

**Files:** modify `plugins/tasks/lib/cli.py`, `plugins/tasks/tests/test_cli.py`.

**Interfaces:** consumes Tasks 1 to 5. `task sync --repo PATH [ISSUE]` prints `{'checked', 'closed', 'skipped', 'mismatched'}`.

- [ ] Tests: a closed original closes its copy, comment first, with the signature; a pair known only from `Mirrored-by` closes; a chain closes in one run; a loop ends and reads each issue once; several originals with one open closes nothing; an unreadable issue is skipped; a copy in a tracker off the allowlist stays open; a reopened copy with a signed comment is reported and not closed; a closed copy with an open original is reported; without `ISSUE` the walk starts from `hosts.linked` of each allowed tracker.
- [ ] Run, see them fail, implement, run, commit.

### Task 7: Skill, agent, docs and version

**Files:** modify `plugins/tasks/skills/task/SKILL.md`, `README.md`, `CHANGELOG.md`, both plugin manifests (0.2.0); create `plugins/tasks/agents/sync.md`; run `npm run sync`.

- [ ] Write the skill and the agent as the spec's "The skill and the sync agent" section says.
- [ ] `npm run check` exits 0. `claude plugin validate plugins/tasks` passes. Commit.
