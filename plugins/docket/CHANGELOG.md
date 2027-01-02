# docket

Newest release first. Each says what changed, and the choices behind it.

## 0.5.4 - 2027-01-02

The README says that a number tag carries a message, that git signs it when `tag.gpgsign` is set, and that `reserve` stops with the error from git when the tag cannot be created.

## 0.5.3 - 2027-01-02

### Fixed

`reserve` works when your git configuration sets `tag.gpgsign`. The number tag now carries a message, so git can sign it. Before, git refused the tag, and `reserve` read the refusal as a number already taken.

A tag that git cannot create for another reason, such as a signing key that is locked, stops `reserve` with the error from git and leaves no stub behind.

The tags that `reserve` creates are annotated tags. To read the commit of one, use `docket/<collection>/<nnnn>^{commit}`.

### Choices

The tag takes a message and not `--no-sign`. A user who asks git to sign tags gets signed number tags, and the number stays checkable against their key. The agent recommended `--no-sign`; the user chose the message.

`reserve` tells a taken number from a failed tag by asking git whether the tag exists, and not by reading git's error text, which changes with the user's language.

An archive that ran `/docket:scaffold` holds its own copy of the helper at `.github/scripts/docket.mjs`. That copy runs `ci-check` in CI and never runs `reserve`, so it needs no update for this fix.

## 0.5.2

The README's Works with table names the plugin that adds locking to docket, mutex, and the version it was checked against.

## 0.5.1

The README says that the dialogue plugin writes the `.decisions/` log, which holds a choice made while coding.

## 0.5.0

The `archivist` agent runs one docket operation on one document, in Claude
Code: `new` with a title and a body, `status`, or `freeze`. It returns what
it did, the open review threads and what blocked it.

`/docket:status` treats a document as archived when its file records a
`content_sha256`. Since 0.3.0 a reserved draft also has a file, which the
command read as archived.

### Choices

- The agent freezes only when its brief quotes the user's request. The skill
  says the user decides when discussion is over, and a brief written by
  another agent is not the user.
- The agent takes every tool of the session, because the Notion and Drive
  backends are reached through MCP tools whose names differ by session.

## 0.4.1

`set status` refuses to move a frozen or superseded file to any other status.
Before, `set <file> status draft` thawed a frozen file, and only the CI check
in the pull request caught it.

## 0.4.0

`/docket:scaffold` says that a force push can move or delete a number's tag,
and offers to create a GitHub tag ruleset on `refs/tags/docket/**` that
blocks both. The reference gives the ruleset.

### Choices

- Scaffold creates the ruleset only on the user's yes. A ruleset changes the
  archive's settings and takes admin rights, and the three settings for the
  check stay named, not applied.

## 0.3.0

Breaking: the helper's `next` command is gone. `reserve` takes the next number
with a git tag, `docket/<collection>/<nnnn>`, on a committed stub
`<nnnn>.md`, and pushes the tag. A writer whose push is rejected fetches the
tags and takes the next number. Two drafts in flight no longer get the same
number, and a withdrawn draft's number stays burned. `freeze` replaces a
draft of the same number, so the git backend can freeze its own draft file.
`/docket:new` no longer takes the `doc/<collection>/allocator` lock.

### Choices

- A tag rather than a registry file: the remote refuses a second tag of the
  same name, so the tag is the lock and the register at once, for every
  backend, with no commit on the default branch.
- Each stub commit carries a random `Docket-Reservation` token. Without it, two
  writers committing in the same second build the same commit, and the second
  push succeeds as "up-to-date".

## 0.2.3

`/docket:scaffold` ends by naming the three archive settings that make the
immutability check binding: the `immutability` job as a required status
check, direct pushes to the default branch blocked, and a `CODEOWNERS` entry
for the copied helper and workflow. The reference says why each is needed.

### Choices

- Scaffold names the settings rather than applying them. Branch protection
  and code owners belong to the archive's owner, and changing them takes
  admin rights a session may not have.

## 0.2.2

The README says when a choice belongs in the `decision` profile and when it
belongs in the decisions plugin's `.decisions/` log.

## 0.2.1

The README says how to install the plugin, the way `decisions` and `readme`
already do.

## 0.2.0

- `/docket:scaffold` writes `<collection>/AGENTS.md`, a fourth file beside
  `docket.toml` and the two CI files. It states the rules the check enforces: a
  frozen body never changes, numbers are never reused, only `status`,
  `superseded_by` and `errata` move after the freeze, and formatters stay out
  of the directory.
- `/docket:freeze` says where `--created` comes from: the Notion page's or the
  Google Doc's creation time, the first commit on the draft's branch under the
  git backend, and the user when the backend cannot say. The helper only ever
  checked the date's shape, so a guess archived as fact.

### Choices

- The rules land as a file copied verbatim rather than prose the command
  writes. `docket.mjs` and `docket-ci.yml` are already copied that way, and a
  summary rewritten per collection is one more wording of the same rules to
  keep true.
- It is `AGENTS.md` rather than `CLAUDE.md`. The archive is read by whatever
  agent its contributors run, and the repositories that carry a `CLAUDE.md`
  point it at `AGENTS.md` already.
- Scaffold still changes nothing in a directory that is already a collection,
  so a collection made by 0.1.1 gets the file only when somebody scaffolds it
  again. Writing into an existing collection would make a command whose guard
  promises to change nothing change something.
- A minor rather than a major. Scaffold writes one more file and every other
  command behaves as it did, so nothing an existing caller depends on moved.

## 0.1.1

The first release: numbered collections, a named lifecycle, and an archive
whose frozen documents cannot change.

- `/docket:new` allocates the next number from the archive directory and opens
  the draft in the collection's backend.
- `/docket:status` reports a document's stage, backend and open comment
  threads, and verifies the hash once it is archived.
- `/docket:freeze` checks that every thread is resolved or answered, then
  exports the body, records its sha256, and commits `<collection>/<nnnn>.md`.
- `/docket:supersede` points a frozen document at its successor without
  editing either body.
- `/docket:scaffold` creates the collection's `docket.toml` and copies the
  immutability check into the archive repo.
- `docket.mjs` is the deterministic half: `next`, `freeze`, `verify`, `set`
  and `ci-check`, all local, with no network.
- Profiles are `rfc` (draft, discussion, final comment period, frozen) and
  `decision` (draft, frozen). Backends are Notion, Google Docs and git.

### Choices

- The CI check is copied into the archive repo rather than run from the
  plugin. The archive's guarantee must hold for a contributor who never heard
  of docket.
- There is no registry. The archive directory's listing is the register, the
  next number is one past the highest filename, and a withdrawn document's gap
  stays in the history.
- No preflight. A step that needs the Notion MCP, the Drive MCP or push access
  names what is missing and stops, rather than probing every backend up front.
- The mutex plugin is optional. Without it docket says plainly that numbering
  and edits are unguarded against concurrent writers, rather than refusing to
  run.
