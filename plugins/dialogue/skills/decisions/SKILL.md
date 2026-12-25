---
name: decisions
description: >
  Answer what was decided about a topic and why, from the repository's
  decision log in .decisions/ or from the decision issues in its tracker.
  Triggers on: why did we choose, what did we decide about, decision log,
  .decisions. `thread choose` writes the log; this skill only reads it.
---

# decisions: read the log

The log is `.decisions/` at the repository root. `thread choose` writes it: it
records each thread it closes when `.dialogue.toml` sets `decisions = true`. This skill writes nothing.

With `decisions_to = "tracker"`, `thread choose` files each record as a closed
issue in the tracker that the tasks plugin approves for the checkout, and
writes no file.

## Three shapes of record

- `.decisions/<date>/<session-id>/<nnn>-<slug>.md`, written by dialogue. The
  front matter holds `ref:`, the record's reference, and sometimes
  `issue-key:`. Under the title, `a:` is the chosen option, `why:` is the
  reason the user gave when they chose it, and each `alt:` is an option that
  was not chosen. An `alt:` that starts with `(recommended)` was the agent's
  recommendation, and the user chose against it. The thread's context and body
  follow; the body was written before the choice.
- `.decisions/<unix-timestamp>-<slug>.md`, from the decisions plugin before
  0.4.0. One file holds a topic, with `q:`, `a:`, `why:` and `alt:` lines
  under each date.
- A closed issue titled `decision: <title>`. Its body holds the same `a:`,
  `why:` and `alt:` lines, the thread's context and body, sometimes a
  `Replaces:` line that names the decision issue it supersedes, and the
  session and thread it came from.

## Answering

Search `.decisions/` for the topic in both file shapes. When `task` is on
PATH, search the tracker too: `task checkpoint --repo .` prints the checkout's
`tracker`, and for `gh://OWNER/REPO` the search is
`gh issue list -R OWNER/REPO --state closed --search 'decision: TOPIC in:title,body'`.
Keep the tracker's name and its issue URLs out of anything public: the tracker
is private. An issue that a later one names in `Replaces:` is no longer the
answer.

Answer with the choice, its reason and the options that lost. Cite each record
by its `ref:`, by its path for the older shape, or by its issue. Outside the repository, put `owner/repo:` in front of the
reference. The reason is the record's `why:` line. A record with no `why:`
line does not hold the reason: say so, and never supply a reason yourself. A
body that argues for a `(recommended)` alternative is the case for the option
that lost, not the reason for the answer.
