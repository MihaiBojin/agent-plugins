# technical-writer

Write software documentation and pull request descriptions, or check a project
README by running the steps it describes. Install `technical-writer@mihaibojin`
to use all four skills.

| Skill                                                          | When to use it                                                                              |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| [write-technical-prose](skills/write-technical-prose/SKILL.md) | Draft or review a runbook, design doc, postmortem or another kind of software prose.        |
| [write-pr-description](skills/write-pr-description/SKILL.md)   | Write or revise a pull request title and body using the diff and the author's verification. |
| [write-rfc](skills/write-rfc/SKILL.md)                         | Take an idea and its settled decisions to an RFC or design doc: outline, draft, number.     |
| [write-project-readme](skills/write-project-readme/SKILL.md)   | Create or rewrite a README. Verify what the project does and check the finished draft.      |
| [audit-project-readme](skills/audit-project-readme/SKILL.md)   | Report which claims disagree with the project, with evidence for each finding.              |

## What it covers

The prose skill selects a format for the reader and the task. It covers these kinds of writing:

- Release notes, worded for the release plugin, which decides what goes in them
- Bug reports and problem statements
- Postmortems and incident updates
- Design docs, RFCs and decision records
- Runbooks and procedures
- Error messages
- Commit messages and code comments
- Tutorials, how-tos and references
- Personal blog posts and LinkedIn posts, from the author's own notes
- Status updates, review comments and decision requests
- Deprecation and breaking-change notices
- Escalations and handoffs, in SBAR, I-PASS or CUS form
- Briefs for another agent
- Short forms: security advisories, API and CLI reference, log messages, FAQs,
  meeting notes, interview questions and alt text

The agent loads the skill when asked to write or review one of these, and
reads only the genre file it needs. Every rule has an ID, such as `direct` or
`no_visual_only`, so that a review can cite the rule a sentence breaks. Before
it hands a document over, the agent searches it for the patterns that mark
text as machine-written, such as a not-X-but-Y contrast or a dash between
clauses, and removes them.

Three of the rules, as examples of what the skill asks for:

- A [brief for another agent](skills/write-technical-prose/genres/agent-brief.md)
  has nine parts. It gives a file that the agent can read as a path, states
  the check that shows the work is done, and lists the actions that the agent
  stops before, such as a deploy or a force-push to a shared branch.
- A number that you measured carries its run count and its spread, under the
  `quantify` rule. When the gap between two results is smaller than the spread
  between runs, the document reports no measurable difference.
- A [tutorial, a how-to, a reference and an explanation](skills/write-technical-prose/genres/tutorial.md)
  are four modes, and a document keeps to one. A draft that mixes two is split
  into two documents that link to each other.

A repository's own writing rules outrank the skill: it reads `AGENTS.md`,
`CLAUDE.md`, `CONTRIBUTING.md` and any style guide first.

## Pull request descriptions

A pull request description has its own skill, `write-pr-description`, and its own
agent. The skill collects the four facts that a diff cannot show: why the
change exists, what was verified, what was not, and what can break. When the
change can be read as a diff, the skill hands those facts to the
`pr-description` agent. The agent reads the diff, writes the title and the
body, checks each claim against the diff, and returns the facts it could not
find instead of guessing them. It runs on the session's model.

## RFCs and design docs

The `write-rfc` skill takes an idea to an RFC, a design doc or a design
proposal, which are one genre here. It runs four steps:

1. It collects the problem, the readers and the decisions. The decisions
   come from the dialogue plugin's `thread export` when dialogue is enabled,
   from the `.decisions/` log when the repository has one, or from you.
2. It hands them to the `design-doc` agent, which returns an outline, and
   shows you the outline and the facts the agent could not find.
3. Once you accept the outline, the agent drafts the document. It writes no
   file, and it invents no reason for a decision.
4. When the docket plugin is installed, it offers to number the document in
   a collection, through docket's `archivist` agent.

The skill works without dialogue and without docket.

The description opens with what the code does after the merge, then gives the
reason, the verification and the risk. The [PR description format](skills/write-technical-prose/genres/pr-description.md) gives the full structure and its sources.

## Project READMEs

Both README skills accept a path and default to `README.md` in the current
directory. The audit compares the README with the CLI, generated files,
quickstart results, links and workflow badges. It reports wrong claims,
broken references, omissions, structural issues and prose findings in that
order. The writer uses the same checks before editing an existing README
and on the final draft. For a new README it starts from the repository.

The [checker](bin/readme) measures the file and checks links, badges and
inbound anchors with `bin/readme all [file]`. Use
`bin/readme commands <cli> [file]` to compare documented commands with
the command list in the CLI's help. Findings and their total go to stdout.
The individual checks print progress counts to stderr. A successful check
can report findings.

## How it fits with the other plugins

Each skill runs alone. Each plugin below adds a step when it is installed.

| Plugin                            | What it adds                                                                | Checked against |
| --------------------------------- | --------------------------------------------------------------------------- | --------------- |
| [dialogue](../dialogue/README.md) | `write-rfc` takes the settled decisions from `thread export`                | 0.21.1          |
| [docket](../docket/README.md)     | `write-rfc` numbers the document in a collection through `docket:archivist` | 0.5.2           |

- The dialogue plugin applies some of the same rules to chat replies. Each
  shared rule has the same ID and the same first line in both plugins, and a
  test in this repository fails when the two differ.
- The release plugin, from the
  [release-tools marketplace](https://github.com/releasetools/agent-plugins),
  owns release notes and changelog entries. Its `release:write` skill writes
  one change's note; `release:prepare` drafts a release's changelog entry.
  Both load `write-technical-prose` to word the entries they draft.
- The docket plugin handles the lifecycle of design docs and decision records,
  and this skill supplies their body.

## Credit

The rules adapt Google's
[Technical Writing One](https://developers.google.com/tech-writing/one),
[Technical Writing Two](https://developers.google.com/tech-writing/two),
[Writing Helpful Error Messages](https://developers.google.com/tech-writing/error-messages)
and
[Tech Writing for Accessibility](https://developers.google.com/tech-writing/accessibility),
CC BY 4.0. ASD-STE100 may not be reproduced, so the skill cites its rule
numbers and paraphrases them. [NOTICE](NOTICE) has the full attribution.

Every skill checks its prose against the patterns from
[blader/humanizer](https://github.com/blader/humanizer) 5.0.2, MIT, © 2025
Siqi Chen. See the [license](skills/write-project-readme/references/humanizer-LICENSE)
and [source revision](skills/write-project-readme/references/humanizer-VENDOR.json).
The patterns draw on Wikipedia's
[Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing),
maintained by WikiProject AI Cleanup under CC BY-SA 4.0.

## Install

```
/plugin marketplace add MihaiBojin/agent-plugins
/plugin install technical-writer@mihaibojin
```
