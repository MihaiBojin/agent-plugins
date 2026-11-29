---
name: decisions
description: >
  Answer what was decided about a topic and why, from the repository's
  decision log in .decisions/. Triggers on: why did we choose, what did we
  decide about, decision log, .decisions. The dialogue plugin writes the log;
  this skill only reads it.
---

# decisions: read the log

The log is `.decisions/` at the repository root. The dialogue plugin writes
it: `thread choose` records each thread it closes, once its tool has run
`decisions enable`. Turn the log on or off with that tool, never by hand.

## Two shapes of record

- `.decisions/<date>/<session-id>/<nnn>-<slug>.md`, written by dialogue. The
  front matter holds `ref:`, the record's reference, and sometimes
  `issue-key:`. Under the title, `a:` is the chosen option and each `alt:` is
  an option that was not chosen. The thread's context and body follow.
- `.decisions/<unix-timestamp>-<slug>.md`, from the decisions plugin before
  0.4.0. One file holds a topic, with `q:`, `a:`, `why:` and `alt:` lines
  under each date.

## Answering

Search both shapes for the topic, and answer with the choice, its reason and
the options that lost. Cite each record by its `ref:`, or by its path for the
older shape. Outside the repository, put `owner/repo:` in front of the
reference. A record does not hold the reason when nobody gave one: say so,
and never supply a reason yourself.
