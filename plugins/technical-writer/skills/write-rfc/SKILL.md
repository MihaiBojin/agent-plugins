---
name: write-rfc
description: >
  Use when the user asks to turn an idea or a set of settled decisions into
  an RFC, a design doc, a design proposal or a technical design. Triggers
  on: write the RFC, write this up as a design doc, draft a proposal for
  this, turn these decisions into a design. Collects the problem, the
  readers and the decisions, has the outline approved, drafts the document,
  and offers to number it in a docket collection.
---

# Write an RFC

An RFC, a design doc and a design proposal are one genre here. Reviewers read
it to decide whether to approve, and implementers read it later.
[The format](../write-technical-prose/genres/design-doc.md) serves both. Read
it before you write or judge one.

The document records decisions. It does not make them. A choice that nobody
has made is an open question in the document, or a question for the user
now.

## 1. Collect what the document rests on

| Fact      | What it holds                                          | Where it comes from                 |
| --------- | ------------------------------------------------------ | ----------------------------------- |
| Problem   | What is wrong or missing, and for whom, in numbers     | The user                            |
| Readers   | Who approves, who builds, and what they already know   | The user                            |
| Decisions | Each choice with its outcome, its reason and what lost | The first source below that has any |
| Open      | Each question that is not settled                      | The same source                     |

Take the decisions from the first of these that holds any:

1. The dialogue plugin, when it is enabled in this session: run its tool with
   `thread export` and use the output as it is.
2. The decision log, when the repository has a `.decisions/` directory: the
   records that concern this problem.
3. The user: ask for each choice and its reason.

Ask the user for a missing problem or missing readers. A plausible reason
that nobody gave is an invention, so a decision without a reason stays
without one.

## 2. Get the outline approved

Hand the writing to the `design-doc` agent with this brief, each line filled
in:

```text
Mode: outline
Problem: <fact>
Readers: <fact>
Decisions:
<the export, the records or the user's list, with open questions marked>
```

- Claude Code: call the Agent tool with the agent type
  `technical-writer:design-doc` and the brief as its prompt. Set no model.
- Codex: call `spawn_agent` with `fork_turns` set to `none` and no `model`.
  Start the message with "Take the role in `PLUGIN/agents/design-doc.md`,
  where `${CLAUDE_PLUGIN_ROOT}` means `PLUGIN`", with the path of this plugin
  for `PLUGIN`. Then give the brief.
- When you cannot start an agent, write the outline yourself in the format's
  nine sections, with one line for each point.

Show the user the outline and the gaps. Take each gap to the user, and do
not fill one yourself. Go on only when the user accepts the outline.

## 3. Draft it

Send the same brief with `Mode: draft`, the accepted outline and the answers
to the gaps. Show the user the draft, where each decision landed, and the
gaps that remain.

The agent returns text and writes no file. Write the draft to a file only
when the user names the place.

## 4. Offer the number

When the docket plugin is installed and the repository has a collection, a
directory with a `docket.toml`, offer to number the document there. On the
user's yes:

- Claude Code: write the body to a file, then call the Agent tool with the
  agent type `docket:archivist` and a brief that names the collection, the
  operation `new`, the title and the file.
- Codex: run `/docket:new <collection> "<title>"` and put the body in the
  draft it opens.

Report the number and where the draft lives. Discussion, the final comment
period and the freeze belong to docket and to the user. Never start one from
this skill.
