# Changelog

## 0.10.1 - 2027-01-02

The README names three of the rules: the nine parts of a brief for another agent, the run count and spread that a measured number carries, and the four modes of a tutorial, how-to, reference or explanation.

## 0.10.0 - 2027-01-02

### Added

The agent brief genre has nine parts. The two new parts are the done criterion and the actions that need a stop first. A file that the agent can read goes in the brief as its path, and a brief for a retry carries the original brief, each later instruction and the report of the previous agent.

`quantify` asks for the run count and the spread with each measured number, and for "no measurable difference" when the gap is smaller than the spread.

The tutorial genre describes the four Diátaxis modes (tutorial, how-to, reference and explanation) and limits a document to one mode.

### Choices

The three additions come from the `pstack` plugin of [cursor/plugins](https://github.com/cursor/plugins/tree/main/pstack), read on 2027-01-02: its `poteto-mode`, `principle-explain-the-number` and `technical-writing` skills. No eval ran on them, so their effect on a draft is not measured.

`quantify` does not ask for what limits a measured number or for an error count, which the `benchmark-checklist` skill of `pstack` does. Those are steps of a measurement, and this skill covers only how to report one.

## 0.9.0 - 2027-01-01

### Added

`write-technical-prose` has a genre for LinkedIn posts. It puts the result in the first line and the links in the first comment, and returns both as text to paste.

The blog post genre interviews an author who has no notes, one question at a time, and accepts the transcript of a voice note. It offers two or three openings, and marks a missing reason or opinion as `[Author: your view on X]`. The author's own habits survive the edit for `human_voice`. A rule learned from the author's changes is saved only after they agree to it.

`self_edit` opens each link that supports a claim and looks for the passage that says so. A page that does not open leaves the claim unchecked.

### Choices

Two evals cover the genres, `blog-post` and `linkedin-post`. With Claude Sonnet as writer and judge, all three runs of each passed every check, after one check was narrowed: it had failed replies that told the author which details the post leaves out.

The LinkedIn genre makes no claim about reach, because nothing here measures it. The lengths are working targets.

## 0.8.0 - 2027-01-01

### Added

`write-technical-prose` has a genre for personal blog posts. It starts from the author's rough notes, keeps their sentences, and lists for the author each reason or opinion that they did not supply. It allows contractions, and humor that comes from the author.

### Choices

The genre holds rules that fit any author. One author's habits stay out: the skill reads a post they wrote or like, and matches that. The rules come from two posts by one author, described in `docs/superpowers/specs/2027-01-01-blog-post-style.md`. No eval covers the genre yet.

## 0.7.3 - 2026-12-25

### Fixed

An edit keeps direct quotations and numeric ranges such as 20–25 °C as they are, dashes included. `self_edit` compares the edited text with the text before the humanizer pass and restores each quotation, number, unit and rank that changed. It also checks that a plan, an attempt, a correlation and a conclusion keep their strength.

### Changed

The vendored humanizer is version 5.0.2. It has the same 26 patterns in 3,546 words, down from 5,226.

### Choices

The new `edit-draft` eval edits an existing draft, where every other writing case starts from notes. With Claude Sonnet as writer and judge, both numeric ranges survived in 30 of 30 edits, up from 11 of 18. Quotations and claims survived in every edit of both versions. Three of the 30 edits kept a stock phrase from the draft, against none of 18 before, which is too few to call a difference. A sentence that told the writer to act on one sighting did not lower that count, so it is not in the skill.

Humanizer 5 keeps a bold label that helps the reader compare items, where version 4 said to remove the bold. With version 5 alone, 29 of 58 design docs had bold labels on list items, against 15 of 60 before. `human_voice` now says to remove them, and 5 of 24 design docs had them. Over seven tasks and five models, the neutral checks and the skill's rules passed as often with humanizer 5 as with 4: 572 and 576 of 630, and 1,648 of 2,315 and 1,674 of 2,318.

Humanizer 5 accepts a deliberate dash and lets the editor add a fact that the sources do not mention. `human_voice` and `epistemic` still forbid both and outrank it.

## 0.7.2 - 2026-12-15

### Changed

The README's Works with table names the plugins that add a step to `write-rfc`, dialogue and docket, and the version each was checked against.

## 0.7.1 - 2026-12-06

### Fixed

Postmortems report the interval between observed events when the incident record leaves an outage boundary unknown. They identify the first recorded signal and require evidence for claims about who noticed the incident, monitoring gaps, and how responders found the cause.

The README checker recognizes matching anchors and command names in long lists even when the shell enables pipefail.

### Choices

We kept the edit in the postmortem template. Across four Claude writers, 11 of 12 postmortems passed the no-invention check with this edit, up from 4 of 12. A broader source check left Haiku's full-suite neutral score unchanged. Source review still found unsupported statements in passing documents. [Benchmark results](https://github.com/MihaiBojin/agent-plugins/pull/142#issuecomment-7451772875)

## 0.7.0 - 2026-12-05

### Changed

Every skill and agent checks its prose for the patterns that mark text as machine-written. The `human_voice` rule in `write-technical-prose` names the five that most often survive an edit: a contrast with something nobody claimed, a one-line closer, an em dash or en dash in prose, a forced list of three and a bold label on every item, plus the words that models overuse. `self_edit` reads the vendored humanizer and edits the draft against its 26 patterns, and the `pr-description` agent runs it as an eighth check. A timeline line puts a colon after the time. The vendored humanizer is version 4.0.0.

### Choices

Prose drops the em dash, which 0.1.0 allowed because Google's courses do. The humanizer counts the dash among the five tells that most often survive an edit, and a comma, a colon or a full stop does the same work. A tell is fixed by cutting it or stating the plain claim, never by a new fact, because humanizer 4.0.0 asks for a specific detail where the text is generic, and the skill takes facts only from the source. An inference label and a `[Missing: what is needed]` marker are exempt, though the humanizer lists "likely" as a tell.

## 0.6.1 - 2026-11-30

### Fixed

`write-technical-prose` writes a fact that its source does not give as `[Missing: what is needed]`, and its self-edit traces every name, number, date, identifier, command and URL back to the source. Runbooks, design docs, postmortems, deprecation notices, incident updates and error messages take owners, contacts, dates, codes and links only from the source. Postmortems mark `OUTAGE BEGINS` and `OUTAGE ENDS`, keep names out of Causes, and record a person noticing before an alert as a monitoring gap. Incident updates and deprecation notices say who is not affected, and a trailing clause that claims a benefit, such as ", ensuring zero downtime", is cut.

## 0.6.0 - 2026-11-29

### Added

The `write-rfc` skill takes an idea to an RFC or a design doc. It collects the problem, the readers and the decisions, has the `design-doc` agent write an outline, shows it for approval, has the agent draft the document, and offers to number it in a docket collection.

### Choices

The flow is a skill in this plugin, the way `write-pr-description` hands its facts to the `pr-description` agent. A fourth plugin would need the other three installed; the skill uses dialogue's `thread export` and docket's `archivist` agent only when each is there. The name says RFC because docket's profile is `rfc`, and the description also triggers on design doc and proposal.

## 0.5.1 - 2026-11-29

### Fixed

The decision-record genre says that the dialogue plugin writes the `.decisions/` log, which holds a choice made while coding.

## 0.5.0 - 2026-11-29

### Added

The `design-doc` agent writes the outline or the draft of a design doc from settled decisions, in Claude Code. It returns the document, the section that holds each decision, and the facts it could not find.

### Choices

The agent drafts only from the decisions in its brief, because the design-doc genre warns that a generated draft skips the thinking. The thinking stays in the conversation that settled the decisions. The agent preloads the skill through `skills:` in its front matter, which a test with Claude Code 2.1.332 showed to work with or without the plugin prefix.

## 0.4.4 - 2026-11-24

### Fixed

The handoff, incident-update and status-update genres name SBAR, I-PASS, CUS, CAN and M/ETHANE themselves as sources, rather than dialogue's situations, which dialogue 0.16.0 removed.

## 0.4.3 - 2026-11-24

### Fixed

The decision-record genre sends a choice made while coding to the decisions
plugin's `.decisions/` log, in that plugin's format.

## 0.4.2 - 2026-11-24

### Fixed

The decision-request and status-update genres no longer name dialogue's
decision and progress formats as sources, which dialogue 0.12.0 removed.

## 0.4.1 - 2026-11-23

### Fixed

The release-note genre no longer carries its own rules. When the release
plugin's `release:write` or `release:prepare` loads `write-technical-prose`,
the genre applies the shared rules and `self_edit` to the entries that skill
drafted, and keeps a declared note as written. Any other release-note request
goes to `release:write` or `release:prepare`.

### Choices

The six rules and the layout from Google for a large release were a second
copy of the release plugin's rules, and the layout contradicted its Keep a
Changelog sections. One copy, kept in the plugin that decides what goes in an
entry, cannot drift.

## 0.4.0 - 2026-11-22

### Changed

Install `technical-writer@mihaibojin` and remove `readme@mihaibojin`. Under `technical-writer`, `audit-project-readme` replaces `readme:audit` and reports discrepancies without editing. `write-project-readme` replaces `readme:rewrite` and can also create a README. Update references to the former `technical-writer:technical-writer` and `technical-writer:pr-description` skills to `technical-writer:write-technical-prose` and `technical-writer:write-pr-description`.

### Choices

Writing and auditing are separate skills because only the writer edits the project. Both use the same checker and the same verification steps. Keeping them in one plugin lets README authors reuse the prose rules directly.

## 0.3.0 - 2026-11-22

### Changed

The plugin is technical-writer, and its skill is `technical-writer:technical-writer`. Install it with `/plugin install technical-writer@mihaibojin` and remove `technical-writing@mihaibojin`, which the marketplace no longer lists. The `pr-description` skill is `technical-writer:pr-description`.

## 0.2.0 - 2026-11-21

### Added

Pull request descriptions have their own skill, `pr-description`, and their own agent. The skill collects why the change exists, what was verified, what was not, and what can break. The agent reads the diff, writes the title and the body, checks each claim against the diff, and returns the facts it could not find. The description opens with what the code does after the merge, then gives the reason, the verification and the risk.

### Changed

A postmortem summary has five sentences at most, one each for what happened, the impact, the duration, the trigger and the current status. A timeline line holds the time, the actor and what the actor did or saw.

### Choices

The main skill never loaded for "write the PR description": 0 of 5 eval runs, against 5 of 5 for the skill of its own. Without a skill the agent opened with a "Why" heading in 5 of 5 runs. With the new format, three runs judged by Claude Fable 5.2 passed 27 of 27 graders.

The agent starts from the diff because the session that made the change remembers the attempts, and writes about them. The agent checks its own draft once. A second agent that only reviews would double the cost: one run on a 49-file pull request cost $0.93 at list price with Claude Fable 5.2 and took 61 seconds.

The agent sets `model: inherit`, so it runs on the session's model. It reads the format and the shared rules through `${CLAUDE_PLUGIN_ROOT}`. The `skills` field would preload them, but Claude Code's documentation does not say how that field names a skill of the same plugin.

The Codex instructions come from Codex's source for `spawn_agent`. Nobody has run them in Codex.

The format differs from the one in the worktrees plugin's `describe-pr` skill, which writes one line per visible change and asks for verification only when the repository does. With both plugins installed, two formats apply to one pull request.

The summary limit was "three to five sentences", and 2 of 5 runs wrote six. With one sentence per named item, 5 of 5 runs wrote five. One timeline in five carried a verdict, "The provider was not the cause"; after the change none of five did.

## 0.1.2 - 2026-11-13

### Fixed

Release-note requests use `release:write` for one change and `release:prepare` for a release when the release plugin is installed. Both skills read the shared rules internally.

## 0.1.1 - 2026-11-13

With the `release` plugin installed, the release-note genre sends the agent
to its `write` skill. The genre named the `release-notes` plugin, which
`release` replaced, so the agent wrote release notes from the genre file
instead.

## 0.1.0 - 2026-11-12

The first release: one skill that picks the shape of a piece of software writing from its reader, and sentence rules for all of it. A genre file covers each of bug reports, postmortems, incident updates, design docs and RFCs, decision records, runbooks, error messages, PR descriptions, commit messages, code comments, READMEs and tutorials, status updates, review comments, deprecation notices, decision requests, escalations and handoffs, agent briefs, release notes, and short forms such as alt text and CLI help. The agent loads the skill when asked to write or review one of them, and reads only the genre file it needs.

The rules adapt ASD-STE100 Issue 9 and four of Google's technical writing courses, and each one has an ID that a review can cite. Twenty-two of them are the dialogue plugin's guidelines, with the same IDs and first lines. Four cover documents only: `self_edit`, `no_visual_only`, `navigable` and `inclusive_language`.

### Choices

The 22 shared rules are copies, and `__tests__/shared-rules.test.mjs` keeps each first line identical to dialogue's. A plugin cannot read another plugin's files. Having dialogue tell the agent to load this skill instead would make every chat reply depend on the model invoking it after each compaction, and dialogue installed alone would lose those rules.

The skill is model-invoked, unlike dialogue, so an agent asked for a postmortem loads it without being told. Each genre lives in its own file so that only the one in use enters the context.

The release-note genre states the release-notes plugin's rules in brief and defers to that plugin, which owns them.

Dialogue's `plain_punctuation` and `no_frame` stay out of the shared rules. Google's courses allow em-dashes, and a repository that bans them says so in its own rules, which outrank the skill. `no_frame` would forbid the summary that a postmortem and a design doc open with.

ASD-STE100 may not be reproduced, so the skill cites its rule numbers and paraphrases them. The Google courses are CC BY 4.0, and `NOTICE` carries their attribution.
