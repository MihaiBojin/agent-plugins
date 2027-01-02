# Changelog

## 0.31.0 - 2027-01-02

### Added

The `pyramid` and `direct` profiles include `claim_labels`: the agent labels a claim that it did not verify as inferred or as a guess, and does not hand you a check that it can run. To turn it off, add `claim_labels = false` under `[guidelines]` in `.dialogue.toml`.

### Choices

Dialogue 0.30.0 kept the guideline out of every profile, because one model had run it. A second run on 2027-01-02 used `claude:sonnet`: the `ablation` suite with the unit `ref.-claim_labels`, 6 repeats, 96 sessions, 11.07 dollars.

| Model  | Replies with a label, with the guideline | Without it |
| ------ | ---------------------------------------- | ---------- |
| Sonnet | 21 of 48                                 | 4 of 48    |
| Haiku  | 12 of 48                                 | 2 of 48    |

On Sonnet, words per reply rise only in the `procedure` scenario, 233 against 179. Three Sonnet labels were read, and each fits its claim, such as "Inferred, not tested" on behavior that the agent did not run.

The run also answered a second question: whether a profile should select guidelines by the session's model, on the idea that a larger model gains less. Sonnet gains at least as much as Haiku, so dialogue keeps one policy for every model.

The `efficient` profile does not get the guideline. Its replies take one to three sentences, and the `routine-question` scenario showed no labels on either model.

Not measured: Opus, Codex, and the second sentence of the rule.

## 0.30.1 - 2027-01-02

The README says when the agent opens a thread: never for a question that a command it can run answers, after the work for a choice that it can undo, and before the work for a choice that deletes data, deploys, rewrites shared history, spends money or messages another person. It also says how to turn on `claim_labels`.

## 0.30.0 - 2027-01-02

### Added

Dialogue has a `claim_labels` guideline: the agent labels a claim that it did not verify as inferred or as a guess, and does not hand you a check that it can run. No profile selects it. To turn it on, add `claim_labels = true` under `[guidelines]` in `.dialogue.toml`.

### Choices

The rule comes from the `poteto-mode` skill of [cursor/plugins](https://github.com/cursor/plugins/tree/main/pstack): "Give each claim its evidence or a label (measured, inferred, or guess). Never hand the human a check you could run."

Two testbed runs on 2027-01-02 compared the reference configuration with and without the guideline: the `ablation` suite, 6 repeats, `claude:haiku`, 72 sessions each. The testbed counts `claim_labels` in each reply for this.

| Wording                                         | Labels per reply in `compare`, with and without | Words per reply in `compare`, with and without |
| ----------------------------------------------- | ----------------------------------------------- | ---------------------------------------------- |
| Each claim gets its evidence or a label         | 6.17 and 0.00                                   | 284 and 224                                    |
| Only a claim that was not verified gets a label | 0.67 and 0.00                                   | 239 and 271                                    |

With the first wording, one reply carried "(inferred)" in seven of eight table rows. The second wording ships. With it, 10 of 18 replies in the `procedure`, `compare` and `escalation` scenarios carry a label, and 0 of 18 without it.

No profile selects the guideline, because the evidence is one model at 6 repeats, and no count covers its second sentence. The suite's own p-value cannot separate one unit from the reference, so these are raw counts.

Dialogue 0.10.0 removed an `epistemic` guideline. This one has its own ID, so the shared-rules test does not tie its wording to the `epistemic` rule of the technical-writer plugin.

## 0.29.0 - 2027-01-02

### Added

The thread protocol tells the agent to apply the option it recommends on a choice it can undo, do the work, and then open the thread with the options still live. A choice that deletes data, deploys, rewrites shared history, spends money or sends a message to another person still waits for you.

The agent no longer opens a thread for a question that a command it can run answers.

### Choices

Both rules come from the `poteto-mode` skill of [cursor/plugins](https://github.com/cursor/plugins/tree/main/pstack), read on 2027-01-02: "A fork you could settle by running something: prototype it instead of asking", and its principle Never Block on the Human. The user chose the second rule over the agent's recommendation, which was the first rule alone, because the second changes who decides first.

No testbed run measured either rule. The protocol already says that an applied default is not the user's choice and that the thread's body says so, and that line is unchanged.

## 0.28.3 - 2026-12-27

### Fixed

`/dialogue:preflight` asks which tracker the project files in only after you choose to record decisions in a tracker. Claude could ask it together with the question about where to record them, and then discard the tracker you picked when you chose the repository. When you ask for both places, it says that dialogue records in one and asks again.

## 0.28.2 - 2026-12-27

### Fixed

The `decisions` skill looks for the tasks plugin's `task`, not another program of that name, when no `.dialogue.toml` names a tracker.

## 0.28.1 - 2026-12-26

### Fixed

`/dialogue:preflight` runs its command by itself, so the skill's permission rule covers it. Claude could join it to a command that read `~/.dialogue.toml`, and a session in `dontAsk` mode then denied both.

## 0.28.0 - 2026-12-26

### Added

`tracker` in a project's `.dialogue.toml` names the tracker, public or private, that threads and decisions are filed in. Before it files there it asks `Create task in owner/repo? yes/no`, unless `trusted_repos` in `~/.dialogue.toml` lists that tracker. `thread record ID --yes` files the decision after a yes, and `thread record ID` retries one that failed. The setting needs tasks 0.7.0 or later.

`/dialogue:preflight` asks whether to record decisions, and whether to keep them in the repository or in a tracker. For a tracker, it offers the project's own repository when the project's `.dialogue.toml` names none, and offers to trust the tracker you choose.

### Fixed

Filing a thread or a decision as an issue works when another program named `task`, such as go-task, comes before the tasks plugin's on `PATH`. It failed with `unknown flag: --repo`.

### Choices

A repository file can name a tracker, and anyone who lands a change can edit that file. The same file can turn decisions on, so a cloned project could collect them as public issues. So dialogue asks before it files in any tracker, the project's own repository included, and only the user's own files can turn the question off.

Without `tracker`, decisions still go only to a private tracker that `tasks.toml` approves, as in 0.27.0.

## 0.27.0 - 2026-12-25

### Added

`decisions_to = "tracker"` records each chosen thread as a closed issue in the private tracker that the tasks plugin approves for the checkout, in place of a file in `.decisions/`. `thread parent ISSUE` records the issue the session works on, and each decision is then filed as a sub-issue of it. The setting needs tasks 0.6.0 or later. The `decisions` skill reads those issues as well as `.decisions/`.

### Choices

A decision is a closed issue, so the tracker's open list holds only work. Its parent is the issue the session works on, because one parent for a whole repository fills up at GitHub's limit of 100 sub-issues. One cost: GitHub counts a closed sub-issue as progress on its parent.

No key names the tracker. It is the one that `tasks.toml` already approves for the checkout, so a repository file cannot send a decision anywhere. `task create --private` refuses a public or internal tracker, because a decision's body can hold detail that was never meant for other readers. Dialogue never passes `--yes`, so a decision goes to `default_tracker` only when the user makes that the checkout's tracker.

A filing that fails prints `Not recorded:` and leaves the choice in place. The thread's outcome stays in the session's state either way.

A second choice after a reopen files a second issue with a `Replaces:` line, because `task` has no command that edits an issue.

## 0.26.0 - 2026-12-25

### Changed

`~/.dialogue.toml` supplies each key that the nearest `.dialogue.toml` leaves out, and the nearest file wins for each key it sets. The `[guidelines]` table merges line by line. `~/.dialogue.toml` also applies alone in any directory that has no nearer file.

BREAKING CHANGE: a `.dialogue.toml` that leaves a key out no longer gets the default for it when `~/.dialogue.toml` sets that key. Set the key in the nearer file to keep a different value there, for example `enabled = false`. [The upgrade file](.releasetools/mind-the-diff/0.26.0.md) lists the files to review.

### Choices

There are two levels, the nearest file and the user file. Nested `.dialogue.toml` files do not merge with each other, because no setup so far needs a third level.

The user file stays `~/.dialogue.toml`. The marketplace's [configuration rules](https://github.com/MihaiBojin/agent-plugins/blob/main/docs/configuration.md) move a user file into the agent's own directory only when it holds a destination, an approval or a switch that skips a confirmation, and dialogue has no such key.

Each file is validated on its own, and an error names the file that holds it. A broken user file turns dialogue off even where the nearer file is valid, so a typo never falls back to a setting the user did not choose.

## 0.25.0 - 2026-12-25

### Added

The `decisions` skill answers what was decided about a topic, and why, from the records in `.decisions/`. The skill moved here from the decisions plugin, which is retired: if you installed `decisions@mihaibojin`, uninstall it.

### Choices

Dialogue writes each record in `.decisions/`, so the skill that reads a record ships with the code that writes it, and a change to the record format reaches both in one release. The decisions plugin held this one skill and no code. Docket was the other home considered. Its `decision` profile keeps a different record, a numbered document that a team approves and freezes in an archive repository, and docket does not write `.decisions/`.

## 0.24.0 - 2026-12-22

### Added

`/dialogue:help` lists the markers you can type to answer and manage threads, such as `6a`, `6/$` and `=//`, above the `.dialogue.toml` settings.

## 0.23.2 - 2026-12-20

### Fixed

An audit, started with `=/` or `=//`, reads the conversation for choices left to the user that no thread records, and looks nowhere else. It does not search the disk, the repository or the forge for new ones, and state that the agent only reported is not a decision. Before, an audit could list a session's worktrees on disk and open a thread such as "Remove the 18 worktrees this session kept for merged PRs?", after a reply that had only said the worktrees were kept.

## 0.23.1 - 2026-12-20

### Fixed

`=//` prints every open thread without its body, including a thread that no reply has shown in full. Type `6/` to see thread 6 in full.

### Choices

0.22.0 told the agent to print a thread in full, from `thread show ID`, when the conversation had not shown it in full. In a testbed run on Claude Haiku, 16 `=//` replies made no `thread show` call and printed no body, though a rough text check found 33 open threads that no earlier reply had shown. A rule that a model does not follow still costs its length in every session. `=//` is now an index on every model, and `N/` is the one way to see a body.

## 0.23.0 - 2026-12-20

### Changed

`thread option ID TEXT --recommended` works on a thread that already has live options. Before, the tool refused it with `the recommended option must come first`. The recommended option prints first, then the options added after it, then the earlier ones: `13f/ (recommended)`, `13g/`, `13a/`, `13b/`. A new `--recommended` replaces the mark on an earlier option, so a thread has one recommended option, and that option is no longer always `a`.

### Choices

The tool refused a late `--recommended` so that `a` was the recommended option whenever one was marked. In one measured `=//` turn, the agent added a thread's options with the recommended one second. The refusal cost a third model request, 428 output tokens and two spent letters. Options also arrive in a later reply or session, and the option recommended then cannot be `a`.

Letters stay in the order they were spent; only the printed order changes. The list starts at the recommended option and continues with the options added after it, so a round of options that arrived together prints together.

A new mark clears the earlier one, on a closed or rejected option too. The decision record marks an `alt:` line with `(recommended)`, and two marked lines would not say which recommendation the user overruled.

## 0.22.0 - 2026-12-20

### Changed

`=//` lists each open thread with its context and live options, and leaves out the body. Type `6/` to see thread 6 in full, or run `thread list --details` to print every body. A thread that no reply has shown in full still prints in full: one that the audit opens during `=//`, or one that the agent saved while another thread had focus. Plain `thread list` prints the same list as `=//`; before, it printed only the titles.

When an answer settles a thread, the agent checks the other open threads against that answer. The agent closes a thread that the answer made moot, updates a thread that the answer changed, and opens a thread for a decision that the answer raises.

### Choices

The list drops the body and keeps the live options, so the user can still answer from the list with a marker such as `6a`. A list of titles alone would send every answer through a `6/` turn first. That turn makes two model requests, and each request reads the whole conversation again, which costs more than the body the list left out. In one measured session, the two open threads listed at 1,965 characters with bodies, 375 with titles and options, and 151 with titles alone.

The audit stays in `=//`. It runs inside a model request that `=//` makes anyway, and what it spends is the text of the threads it records. In the measured turn the list was empty before the audit, and the audit then recorded two decisions. An audit that runs only when the user answers a thread would not have run there, because there was no thread to answer.

`=//` is still answered by the agent. A `UserPromptSubmit` hook could print the list with no model request, because both clients accept `decision: block` with a `reason` that the user sees. A hook cannot audit, so the list it prints can miss a decision.

`thread list --details` stays for a reader who wants every body at once.

## 0.21.1 - 2026-12-15

### Changed

The README's Works with table names the plugin that adds a step to dialogue, tasks, and the version it was checked against.

## 0.21.0 - 2026-12-05

### Added

A choice can carry the user's reason. The user writes it with an explicit `why:`, after the marker as in `6a why: Nothing else reads the file.` or at the start of the next line, and the agent passes the text as typed to `thread choose 6 a --why`, which reads it from stdin. The decision record writes it as `why:` under `a:`, and `thread show` and `thread export` print `Why:` under the outcome. A choice with no `why:` writes no `why:` line.

### Choices

The reason is the text the user wrote after `why:`, as written, and nothing else. Other text on a marker line, such as `6a, then run the tests` or `6a 7b`, is not taken as a reason: an explicit `why:` keeps instructions and a second marker out of the record. The reason arrives on stdin because the agent runs the tool through a shell, and a shell changes `$HOME`, quotes and backticks in an argument. A reason the agent writes is a guess at the user's reason, and a record that cannot tell the two apart is worse than a record with no reason. For the same reason, the body keeps the case for the recommendation and `why:` holds only the case for the answer.

A second choice after a reopen replaces the reason; it never keeps the reason for the earlier choice. The settled list in the SessionStart hook does not carry the reason, so that 10 long reasons cannot push the threads part past Claude Code's 10,000-character limit. An answer in words, such as `6/ use JSON because nothing else reads it`, stays with the existing rule for prose answers; only a choice marker with a `why:` gets a reason.

## 0.20.1 - 2026-12-05

### Fixed

A decision record marks an option that the agent recommended and the user did not choose: its line reads `alt: (recommended) TEXT`. Before, the record showed only `a:` and `alt:`, and a body that argued for the recommendation read as the reason for the option chosen against it.

### Choices

The mark uses the form that the thread display already prints, `(recommended) TEXT`, so one string means one thing in both places. A chosen option is never an `alt:` line, so a record whose recommendation won has no mark and stays as it was. The record does not add a reason line for the choice: `thread choose` takes no reason today, and adding one is a separate change.

## 0.20.0 - 2026-12-05

### Added

`thread task ID` files an open thread as an issue through the `task` CLI of the tasks plugin, in the tracker approved for the checkout. The issue holds the thread's body, context and live options. `thread task ID LETTER` adds the chosen option and then chooses it. The markers are `5#`, and `5#a` or `5a#` for the choice.

A filed thread shows `Issue: gh://owner/repo#N` under its title, and its decision record carries `issue-key`.

When `task` is missing, fails, or reports that no tracker is approved for the checkout, dialogue saves nothing and records no choice.

## 0.19.1 - 2026-11-30

### Added

The `e2e-preflight` case runs `/dialogue:preflight` in a home directory with no `.dialogue.toml`, and checks that the tool created one with `enabled = true`.

## 0.19.0 - 2026-11-29

### Changed

Breaking: a `.dialogue.toml` file configures dialogue, and nothing else does. Dialogue reads the nearest one from the session's working directory upward, and it is off without one. The file holds `enabled`, `comms`, `style`, `signals`, `threads`, `focus`, `compact`, `decisions` and a `[guidelines]` table; `/dialogue:help` lists every value. A broken file turns dialogue off, and the session starts with a line that names the file and the error.

The `enable`, `disable`, `setup`, `set`, `defaults`, `settings`, `state`, `profiles`, `languages`, `signals`, `guidelines` and `guideline` commands are gone, with their skills, and so are the e2e cases for `enable` and `setup`. The tool keeps `help`, `render`, `hook` and `thread`, and adds `preflight`. Thread commands work whatever the file says. To migrate, write a `.dialogue.toml` with `enabled = true` and the settings you used, in a repository or in your home directory; saved session settings and `defaults.json` are ignored.

### Added

`/dialogue:preflight` creates `~/.dialogue.toml` with `enabled = true` when it is missing, and warns when the file exists and leaves dialogue off. It never changes an existing file.

With `decisions = true`, `thread choose` writes the thread it closes to `.decisions/<date>/<session-id>/<nnn>-<slug>.md` at the root of the git repository, with its reference in the front matter, the chosen option as `a:` and each other option as `alt:`. Choosing again after a reopen rewrites the same file and keeps added front-matter lines such as `issue-key:`. The thread protocol adds three rules: no thread for a question that research already answered, a thread for a request that research ruled out, and an applied default marked as such.

### Choices

One file, because a setting that lives in a session copy, a defaults file and a command line has three answers to "what applies here". The first file found wins and nothing merges: a shared format that merges a user level, a repository and its subdirectories is the policies project's job. TOML, because Python 3.13 reads it with `tomllib`. Thread commands ignore the file, so that a `cd` in the middle of a session cannot turn the threads off. The record path is the reference, because it is unique without allocating anything; the directory is the full session ID because Codex thread IDs are UUIDv7, whose first eight characters change only once a minute. A thread closed without a choice writes no record.

## 0.18.0 - 2026-11-29

### Added

`thread export` prints every thread as one Markdown document: the settled threads first, each with its outcome, context and body, then the open ones with their live options. An agent that writes a document from the decisions takes this as its input.

## 0.17.0 - 2026-11-28

### Changed

Breaking: dialogue runs through [uv](https://docs.astral.sh/uv/), which must be installed. uv uses a Python 3.13 or newer from the machine, or downloads one. Codex's sandbox blocks that download, so a machine with no Python 3.13 needs `uv python install 3.13` run once in a terminal.

### Choices

The stated floor was 3.9, but nothing checked it, and CI tested whatever Python each runner image had. A uv script declares 3.13 and gets it, so a Mac whose system Python is 3.9 or an Ubuntu 24.04 machine with 3.12 still runs dialogue. The launcher passes `--no-cache` because Codex's `workspace-write` sandbox cannot write uv's cache under `~/.cache/uv`. Each call takes about 40 ms longer than plain `python3`.

## 0.16.0 - 2026-11-24

### Changed

Breaking: dialogue no longer has the `situations` command or the `situation preview` command. The technical-writer plugin's handoff genre carries SBAR, I-PASS and CUS, and its incident-update and status-update genres carry CAN and M/ETHANE.

### Choices

The two plugins held the same SBAR, I-PASS and CUS fields, and no test compared them. The policy never mentioned the frameworks, so the listing was the only thing dialogue did with them. One copy, kept with the other document shapes, cannot drift.

## 0.15.1 - 2026-11-24

### Fixed

The README gives both marketplace commands and a first run with its output, lists every setting with its values and default, and drops sections on a template library that does not exist, old setting names and the repository's tests.

`/dialogue:guidelines` names the four groups the tool has, structure, brevity, risk and language, and no longer the precision, evidence and procedures groups that 0.10.0 removed.

## 0.15.0 - 2026-11-23

### Changed

Dialogue no longer has the `one_topic` guideline, and drops a saved override for it. Style `ste` adds one fewer rule; the technical-writer plugin keeps it for documents.

## 0.14.0 - 2026-11-23

### Changed

Dialogue no longer has the `noun_clusters` guideline, and drops a saved override for it. Style `ste` adds one fewer rule; the technical-writer plugin keeps it for documents.

## 0.13.0 - 2026-11-23

### Changed

Dialogue no longer has the `define_terms` guideline, and drops a saved override for it. The pyramid, direct and efficient profiles no longer ask to define a term or spell out an acronym; the technical-writer plugin keeps the rule for documents.

## 0.12.0 - 2026-11-23

### Changed

Dialogue no longer has the `formats` guideline, and drops a saved override for it. The pyramid and direct profiles no longer add the completion, review, blocker, decision and progress reply formats.

## 0.11.1 - 2026-11-23

### Fixed

A procedure in a reply gets numbered steps: the thread protocol numbers a list only for steps that must run in order, and still never numbers decisions, findings or options.

## 0.11.0 - 2026-11-23

### Added

A resumed or compacted session sees what was decided: the SessionStart hook lists the outcome of the last 10 closed threads, one line each, and `thread show` prints the chosen option under a closed thread.

## 0.10.1 - 2026-11-22

### Fixed

The thread protocol is 315 characters shorter: it no longer restates how related threads are numbered and listed, which the dialogue tool already shows.

## 0.10.0 - 2026-11-22

### Changed

Dialogue no longer has the `direct`, `epistemic`, `quantify`, `current_state`, `terminology`, `evidence`, `reasons`, `one_question`, `one_action`, `imperatives`, `conditions` and `notes_not_steps` guidelines, or the precision, evidence and procedures groups, and drops a saved override for any of them. The pyramid, direct and efficient profiles and style `ste` apply fewer rules. The technical-writing and readme plugins keep these rules for documents.

## 0.9.0 - 2026-11-21

### Changed

Breaking: the situation setting and the setup workflows are gone. Ask for SBAR, I-PASS, CAN, CUS or M/ETHANE in the request it applies to; `/dialogue:situations NAME` shows a framework's fields. `setup apply` takes `--signals` in place of `--workflow`. A session or defaults file saved with a situation loads without it.

## 0.8.0 - 2026-11-21

### Changed

Breaking: the `custom` communication profile is gone, because it gave the same policy as `plain`. Use `set comms plain`, then turn guidelines on with `guideline enable ID`. A session or defaults file saved with `custom` loads as `plain`.

## 0.7.1 - 2026-11-21

### Fixed

Claude Code now receives the whole dialogue policy. The SessionStart hook prints it in two parts, each under the 10,000 characters Claude Code puts into the conversation; before, more than half of the setting combinations, including every one with `style ste` and threads on, reached the model as a short preview and a file path. The WARNING and CAUTION definitions print once.

### Choices

The policy is split, not cut. Cutting alone leaves 168 combinations over the limit, because the STE profile and the thread protocol together exceed it, and removing a setting waits for evidence that it changes nothing in Claude Code, which never received those settings in full. The limit applies to each hook's output, measured with Claude Code 2.1.326: two 8,000-character outputs both arrive inline.

The threads part only reads the session record. The two parts can run at once, and the core part's check for a resume without a snapshot needs to be the one that creates the record.

## 0.7.0 - 2026-11-17

### Changed

**Breaking:** `/dialogue:dialogue` is gone. Each subcommand is its own command: `/dialogue:enable`, `disable`, `help`, `setup`, `settings`, `state`, `set`, `defaults`, `profiles`, `languages`, `signals`, `situations`, `situation`, `guidelines` and `guideline`, with `$dialogue:NAME` in Codex. Replace `/dialogue:dialogue` with `/dialogue:enable`, and `/dialogue:dialogue set comms direct` with `/dialogue:set comms direct`.

The guideline, profile, signal, situation and thread catalogs moved from `skills/dialogue/` to `policy/`.

### Choices

Every command is a skill, not a file under `commands/`. Codex reads `skills` from a plugin manifest and has no `commands` field, so a command file would exist only in Claude Code.

`thread`, `render` and `hook` get no command. The agent runs them as the policy says; a user who types them by hand has the CLI.

## 0.6.1 - 2026-11-14

### Fixed

A reply that shows decision threads puts them last, under a `---` line and a `### DECISIONS` heading, so the decisions to make stand apart from the answer above them.

## 0.6.0 - 2026-11-14

### Changed

`thread open --parent` is gone, and the agent no longer opens child threads such as 5.1/. A decision with parts becomes one thread per part, numbered in the order to answer them, with the deciding thread last when one is still needed. Sessions saved with dotted IDs still load.

`5+ subject` opens a thread related to 5/. It takes the next unused number, shows `Related: 5/` under its heading, and lists right after 5/, so 7/ related to 5/ lists as 5/, 7/, 6/. Closing 5/ leaves 7/ open, and `=/` walks threads in the order `thread list` prints them.

`thread option ID TEXT --recommended` marks the option the agent recommends. It must be the thread's first live option, and it prints as `3a/ (recommended) TEXT`. Live options print before the thread's body, and thread headings print as `### 3/`.

Replies put informative points in `-` bullets above the first thread heading and never use a numbered list.

### Choices

Saved records with dotted IDs keep loading, and closing 1/ still closes 1.1/ in them. Refusing them would stop every resumed 0.5.0 session that opened a child thread with "invalid thread ID".

The tool refuses `--recommended` on an option added after another live one, rather than reordering the list. The letters then stay in the order they were spent, and `a` is the recommended option whenever one is marked.

## 0.5.0 - 2026-11-13

`=/` goes through the open threads one at a time. It shows the first open thread with its details and live choices, then, once you answer or defer it, the next one in ID order, until none is left or you type `=//`. `=//` shows every open thread with its details, as before. `=/` no longer prints a list of headings; `thread list` still does. The compact footer reads "Type `=/` to go through them one at a time or `=//` to see them all."

### Choices

The walk keeps no state of its own. It moves the focused thread with `thread focus`, which the session file already saves, so after a compaction the agent still shows the right thread. What a compaction can lose is the instruction to keep walking. A saved walk flag would survive it, at the cost of a new key in every session file and a migration for the files already saved.

The walk makes one pass. A thread deferred during it stays open and is not shown again in that pass; the footer counts it, and `=/` starts a new pass from the first open thread. Coming back to deferred threads until every one is closed would leave `=//` as the only way out of a walk the user had stopped answering.

`=/` keeps the audit that `=//` runs. Without it, a walk would skip every decision raised in the conversation but never recorded.

## 0.4.0 - 2026-11-12

`set response_style` and `defaults set response_style` are gone: use `set comms` and `defaults set comms`, which take `pyramid`, `plain` and the other profiles. `set comms minimal` is gone too: use `set comms efficient`, the profile it selected. Settings saved under `response_style` still load as `communication_profile`.

### Choices

The migration that loads a saved `response_style` key stays. Files saved by 0.1.x carry the key until they are next written: a session's file when that session resumes, the defaults file when a default changes.

`minimal` gets no migration. Every release that accepted it saved `efficient` instead, so no saved file holds it.

## 0.3.0 - 2026-11-11

The `pyramid` profile renders the reply rules it was missing: a verdict first for implementation questions, reasons that do not overlap and together cover the answer, one recommendation, a table for any comparison, no preamble or closing recap, the current state rather than its history, one question at a time in an interview, and no em-dashes.

`pyramid`, `direct` and `efficient` ask the agent to define a term the reader may not know and to replace an unclear pronoun with its noun. `efficient` keeps routine replies to one to three sentences.

The STE-derived guidelines state their limits: 20 words in an instruction and 25 in a description, noun stacks of three words, paragraphs of six sentences at most, notes with no steps or risks, list mechanics, and no contractions. `direct` asks the agent to name the actor or say it is unknown, and `epistemic` separates proposals from facts and names missing evidence.

Warnings, intent signals, I-PASS, CUS and M/ETHANE use two risk levels, WARNING for irreversible harm and CAUTION for recoverable harm, and print their definitions wherever they appear. The intent signal CAUTION replaces RISK.

`delta` restates context when the reader may have lost it: after a resume, a reopened thread or a handoff. The blocker format asks for the exact error and the violated constraint.

The thread protocol adds four rules: a choice written as a sentence still gets options, a skill's own output format does not suspend threads, a reply puts settled items first and decisions last with no recap, and when a task holds decisions only the user can make, the reply carries those decisions alone.

`guidelines group list` printed every group on one line, separated by a literal `\n`; it now prints one group per line. The guideline list and the setup questions contain no em-dashes, and the first setup question asks which communication profile to use instead of how concise replies should be.

### Choices

The profile keeps the name `pyramid`. The name already is Barbara Minto's Pyramid Principle; what the profile lacked was the principle's grouping rule, which `reasons` now states. Renaming it to `minto` would have added one more alias to migrate.

Profiles carry no instruction text. Every rule a profile applies is a guideline, so `guidelines` shows all of it, and the instruction fields that were never rendered are gone.

WARNING and CAUTION are defined once, in `signals.json`, and each part of the policy that uses them prints that definition, so the places that use them cannot drift apart. They adapt ASD-STE100 7.1, where a warning guards against injury and a caution against damage to equipment, to irreversible and recoverable harm.

`define_terms` and `pronouns` sit in all three non-empty profiles, because the brevity guidelines in each cause the failures they prevent. `pronouns` cites ASD-STE100 and so joins the `ste` bundle; `define_terms` comes from Google's Technical Writing One and does not.

## 0.2.1 - 2026-11-09

In Claude Code, the `/dialogue` autocomplete hint ran past the terminal's width and was cut off, hiding most subcommands. It now lists `help`, `setup`, `settings`, `set <key> <value>` and `disable`, which fits an 80-column terminal; `/dialogue help` lists the rest.

## 0.2.0 - 2026-11-08

Communication profiles (`pyramid`, `direct`, `efficient`, `plain`) select guidelines from one catalog. Added profile and guideline inspection, SBAR/I-PASS/CAN/CUS/M-ETHANE situational modes, optional STE-inspired language, and intent/response markers. Help-first navigation and atomic three-question setup configure `comms`, `style`, and a workflow preset. Short setting aliases are supported. Guideline command hierarchy uses `guidelines list`, `guidelines group list`, `guideline enable|disable|reset ID`, and `guideline group enable|disable|reset TYPE` with backward-compatible aliases. Guidelines can be toggled individually or by purpose (structure, brevity, precision, evidence, risk, language, procedures); profiles remain optional. Twelve STE-derived guidelines can be selected by `style ste` or individually, with opt-in per-session and future-session overrides. Legacy `response_style` and `minimal` settings are migrated.

## 0.1.3 - 2026-11-08

Codex state permission errors identify the directory to authorize and explain how to configure sandbox access and restart the session.

## 0.1.2

Codex labels the startup hook as `loading dialogue settings`. Its skill picker lists Dialogue subcommands; `$dialogue:dialogue help` shows their syntax and accepted settings.

## 0.1.1

Claude Code shows subcommand syntax in the dialogue autocomplete hint. Invoke dialogue with `help`, `--help`, or `-h` to see commands and accepted settings without changing session state.

## 0.1.0

Enable response style and persistent threads explicitly in Claude Code or Codex. Each session keeps its settings across resume and compaction. The settings command shows session values, saved defaults, and explanations. Focus mode defers unrelated issues, and compact replies show a count of other open threads with commands to reveal them.

### Choices

Python's standard library handles structured records without third-party packages. Client-specific hook configurations identify the client explicitly; session IDs keep records separate. Settings and thread data live outside the plugin cache so updates retain them. Full agent-rules remains available through its installer, while its limited profile avoids overlapping conversation instructions.
