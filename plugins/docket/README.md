# docket

Docket gives a team a predictable way to turn a working document into a
permanent record.

It keeps documents in numbered collections, lets people discuss them where
they already work, and freezes the final version as an immutable, hashed
Markdown snapshot in an archive repo. RFCs are the first built-in workflow,
but they are not the only thing docket can manage. Shorter decisions, policy
proposals, and other documents that need a clear history fit too.

The name comes from a docket's two meanings: a numbered register of matters
under review, and a list of what belongs in a package.

## Where the idea comes from

**Oxide RFDs** provide the basic shape: a numbered series of engineering
documents, stable addresses, and a named lifecycle from early discussion to
a committed decision. Docket also borrows the nice recursive habit of putting
the process's own description through the process first.

**IETF RFCs** provide the rule for finished documents: once published, the
text does not change. Corrections are recorded as errata, while a substantive
change becomes a new document that supersedes the old one. Docket follows the
same rule after a document is frozen.

**Rust's final comment period** inspires the `fcp` stage in the `rfc` profile.
During this window, edits should only address review comments. Any unresolved
dissent is written into the document before it freezes, rather than quietly
disappearing from the record.

**Architecture decision records** provide the smaller form: context, a
decision, its consequences, and a status that can eventually become
superseded. Docket's `decision` profile uses that simpler draft-to-frozen path
for choices that do not need a full RFC cycle.

## How it works

A document starts wherever your team can comment on it: Notion, Google Docs,
or a pull request. It then moves through a small set of named stages. When the
discussion is done, docket exports the body to Markdown, hashes it, and writes
it to the archive as `<collection>/<nnnn>.md`.

The file's frontmatter records its number, dates, source reference, and
`content_sha256`. Each number is a git tag, `docket/<collection>/<nnnn>`, on
a committed stub file. The remote accepts a tag only once, so two writers
cannot take the same number. The tag carries a message, so git signs it when
your configuration sets `tag.gpgsign`, and `docket/<collection>/<nnnn>^{commit}`
names the commit it marks. When git cannot create the tag, for example because
the signing key is locked, `reserve` removes the stub and stops with git's
error. `/docket:scaffold` offers to add a GitHub tag
ruleset, so that a force push cannot move or delete a number's tag. Numbers are never reused, and any gaps remain
part of the history.

Docket also scaffolds a CI check for the archive repo. On every pull request,
it makes sure a frozen document's body has not changed. Only `status`,
`superseded_by`, and `errata` may be updated afterward.

The same scaffold writes `AGENTS.md` into the collection, stating those rules
where the documents are. The check reports a broken rule; the file is what
tells somebody before they break it.

If the [mutex plugin](https://github.com/releasetools/mutex) is available,
docket uses `doc/<collection>/<nnnn>` during lifecycle changes. Without it,
docket warns that another writer could make a conflicting change and waits
for you to decide whether to continue.

## Profiles

| Profile    | Stages                                                                         |
| ---------- | ------------------------------------------------------------------------------ |
| `rfc`      | draft, discussion, fcp, frozen - plus withdrawn, and superseded after the fact |
| `decision` | draft, frozen                                                                  |

The `decision` profile is for a record that a team approves and that nobody
edits afterward. A choice made while coding goes in the `.decisions/` log that
the [dialogue plugin](../dialogue/README.md#the-decision-log) writes. The technical-writer plugin's
decision-record genre supplies the body of a docket decision.

## Backends

Each collection chooses its drafting and discussion backend in `docket.toml`.
Docket does not probe every backend up front. If the current step needs a
service it cannot reach, it tells you which capability is missing and stops
there.

| Backend     | Discussion               | Freeze enforcement                                           |
| ----------- | ------------------------ | ------------------------------------------------------------ |
| Notion      | page comments, via MCP   | `is_locked: true` on the page                                |
| Google Docs | doc comments, via MCP    | Drive contentRestrictions read-only; verify when implemented |
| git         | a PR on the archive repo | the merge is the freeze; nothing external                    |

## Commands

| Command                                             | What it does                                       |
| --------------------------------------------------- | -------------------------------------------------- |
| `/docket:new <collection> "<title>"`                | Assign the next number and open a draft            |
| `/docket:status <collection> <n>`                   | Show the stage, backend, and open review threads   |
| `/docket:freeze <collection> <n>`                   | Run the final checks and export the frozen record  |
| `/docket:supersede <collection> <old> <new>`        | Link the old document to its replacement           |
| `/docket:scaffold <collection> [profile] [backend]` | Create the collection, its rules, and the CI check |

In Claude Code, the `archivist` agent runs one of three operations on one
document: `new` with a title and a body, `status`, or `freeze`. It freezes
only when its brief quotes your request for the freeze. The technical-writer
plugin's `design-doc` agent writes the body that `new` takes.

Docket handles the mechanics, but it does not pretend the important calls are
mechanical. Deciding whether a thread is truly resolved, how to work with the
available backend, or whether a change deserves a new document still requires
judgment. The guidance for those calls lives in
[the skill](./skills/docket/SKILL.md), with implementation details in
[the reference](./skills/docket/reference.md).

## Works with

Docket runs alone. The plugin below adds a step when it is installed.

| Plugin                                                                                | What it adds                                                                 | Checked against |
| ------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- | --------------- |
| [mutex](https://github.com/releasetools/agent-plugins/tree/main/plugins/mutex#readme) | Holds `doc/<collection>/<nnnn>` while a lifecycle command changes a document | 0.5.0           |

## Install

```
/plugin marketplace add MihaiBojin/agent-plugins
/plugin install docket@mihaibojin
```
