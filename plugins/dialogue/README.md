# dialogue

Dialogue sets how Claude Code or Codex writes its replies, and keeps each session's open decisions as numbered threads that survive a resume or a compaction. A `.dialogue.toml` file turns it on and holds its settings, and it does nothing without one.

It needs [uv](https://docs.astral.sh/uv/), which runs it on a Python 3.13 or newer already on the machine or downloads one, and no pip or npm packages. It runs on macOS and Linux; native Windows is untested.

## Install

| Client      | Commands                                                                                                | Skills           |
| ----------- | ------------------------------------------------------------------------------------------------------- | ---------------- |
| Claude Code | `claude plugin marketplace add MihaiBojin/agent-plugins`<br>`claude plugin install dialogue@mihaibojin` | `/dialogue:NAME` |
| Codex       | `codex plugin marketplace add MihaiBojin/agent-plugins`<br>`codex plugin add dialogue@mihaibojin`       | `$dialogue:NAME` |

Start a new session after installing, and trust the plugin's hooks when the client asks. The rules from [agent-rules](https://github.com/MihaiBojin/agent-rules) contain no reply or thread rules, so the two install side by side.

Codex's sandbox also blocks uv from downloading Python. On a machine with no Python 3.13 or newer, run `uv python install 3.13` once in a terminal.

Codex's `workspace-write` sandbox blocks the state directory until you allow it. Add the directory to `writable_roots` in `~/.codex/config.toml`, keeping any roots already there, and restart the session:

```toml
[sandbox_workspace_write]
writable_roots = ["/Users/you/.local/state/dialogue"]
```

Use the absolute path on your machine: `$DIALOGUE_STATE_DIR` when it is set, otherwise `$XDG_STATE_HOME/dialogue`, otherwise `~/.local/state/dialogue`. A named permission profile needs the same write access. Without it, writes fail with `Operation not permitted` or `Permission denied` on `.lock` or a state file. Dialogue prints the path and leaves Codex's settings alone, and deleting the lock does not help. The Codex documentation covers [sandbox modes](https://learn.chatgpt.com/docs/config-file/config-advanced#approval-policies-and-sandbox-modes) and [permission profiles](https://learn.chatgpt.com/docs/permissions).

## Works with

Dialogue runs alone. Each plugin below adds a step when it is installed.

| Plugin                      | What it adds                                                                                                                                                           | Checked against |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------- |
| [tasks](../tasks/README.md) | A `5#` marker files the thread as an issue through its `task` CLI. `decisions_to = "tracker"` files each chosen thread there, and `tracker` needs tasks 0.7.0 or later | 0.7.0           |

## Configuration

Dialogue reads the nearest `.dialogue.toml`, starting in the session's working directory and moving up to the filesystem root. `~/.dialogue.toml` is your user file: it supplies each key that the nearest file leaves out, and it applies alone where no nearer file exists. The `[guidelines]` table merges line by line. Without either file, dialogue is off. A change applies from the next session. [The configuration rules](https://github.com/MihaiBojin/agent-plugins/blob/main/docs/configuration.md) cover every plugin in this marketplace.

`/dialogue:preflight` creates `~/.dialogue.toml` with `enabled = true` when it is missing. It prints a WARNING when an existing file leaves dialogue off, and leaves that file as it is. Otherwise it asks whether to [record decisions](#the-decision-log) and where, in the repository or in a tracker, and writes your answers to `~/.dialogue.toml`. For a tracker, it offers the project's own repository and writes `tracker` to the project's `.dialogue.toml`, unless that file already names one. It then offers to add the tracker to `trusted_repos`. Codex's sandbox cannot write to the home directory, so in Codex the command needs approval to run outside the sandbox, or you create the file yourself.

```toml
enabled = true
comms = "efficient"
style = "ste"
signals = "intent"
decisions = true

[guidelines]
tables = true
no_narration = false
```

| Key             | Values                                    | Default     | Effect                                                                                                       |
| --------------- | ----------------------------------------- | ----------- | ------------------------------------------------------------------------------------------------------------ |
| `enabled`       | `true`, `false`                           | `false`     | Apply dialogue in sessions that start under this file                                                        |
| `comms`         | `pyramid`, `direct`, `efficient`, `plain` | `"pyramid"` | The communication profile                                                                                    |
| `style`         | `plain`, `ste`                            | `"plain"`   | The technical writing standard                                                                               |
| `signals`       | `off`, `intent`, `full`                   | `"off"`     | The communication markers                                                                                    |
| `threads`       | `true`, `false`                           | `true`      | Track decisions as numbered threads                                                                          |
| `focus`         | `true`, `false`                           | `true`      | Finish the active thread before showing unrelated ones                                                       |
| `compact`       | `true`, `false`                           | `true`      | Show only the relevant threads and count the others                                                          |
| `decisions`     | `true`, `false`                           | `false`     | Record each chosen thread, as [the decision log](#the-decision-log) says                                     |
| `decisions_to`  | `repo`, `tracker`                         | `"repo"`    | Where `decisions` records a thread: `.decisions/`, or [a closed issue in a tracker](#decisions-in-a-tracker) |
| `tracker`       | `owner/repo`, `glab://group/project`      | none        | [The tracker](#decisions-in-a-tracker) that threads and decisions are filed in                               |
| `trusted_repos` | a list of trackers                        | none        | Trackers filed in without a question. Only `~/.dialogue.toml` can set it                                     |
| `[guidelines]`  | a guideline ID = `true` or `false`        | none        | Turn one rule on or off over the profile and the style                                                       |

`/dialogue:help` prints the same table, the [thread markers](#threads), and every profile, style, signal mode and guideline ID. Focus and compact do nothing while threads are off, and `threads = false` keeps the saved threads. An unknown key, a wrong value or invalid TOML in either file turns dialogue off, and the session starts with one line that names the file and the error.

When you say "stop dialogue" or "normal mode", the agent stops applying the policy for the rest of the session.

## Communication profiles and guidelines

Each rule a profile can apply is one entry in [guidelines.json](policy/guidelines.json): 20 rules in four groups, structure, brevity, risk and language. A profile is a starting set of those rules, defined in [profiles.json](policy/profiles.json):

| Profile     | Rules | Behavior                                                                    |
| ----------- | ----- | --------------------------------------------------------------------------- |
| `pyramid`   | 10    | Answer first, a verdict, one recommendation, tables for comparisons         |
| `direct`    | 8     | Concise and action-oriented; reports changes only and puts exceptions first |
| `efficient` | 7     | For routine coding tasks; routine replies take one to three sentences       |
| `plain`     | 0     | No rules, for turning them on one at a time                                 |

`style = "ste"` adds the 6 rules adapted from ASD-STE100, such as short sentences and clear pronouns. The style is not ASD-STE100 compliance, and dialogue does not check vocabulary.

A line in `[guidelines]` turns one rule on or off, whatever the profile and the style say.

One rule, `claim_labels`, is in no profile. With `claim_labels = true`, the agent labels a claim that it did not verify as inferred or as a guess, and it runs a check that it can run and does not hand the check to you. A verified claim gets no label. The [0.30.0 changelog entry](CHANGELOG.md) has the measurements behind the wording.

## Escalation and handoff formats

The technical-writer plugin's handoff genre carries SBAR, I-PASS and CUS, and its incident-update and status-update genres carry CAN and M/ETHANE.

## Signals

`signals = "intent"` lets the agent mark a message that needs it with an intent such as FYI, REQUEST, DECISION or WARNING. `signals = "full"` adds response statuses such as ACK, BLOCKED and DONE. [signals.json](policy/signals.json) defines them all. WARNING marks irreversible harm and CAUTION recoverable harm; the `warnings` rule prints the same two definitions.

## Threads

Each decision gets a number that is never reused, and its options get letters. The agent records each one with the dialogue tool, puts the answer first, and lists the open decisions last:

```text
---

### DECISIONS

### 6/ whether to tag the release

6a/ (recommended) Tag it now
6b/ Wait for the next release

---

### 7/ whether to delete the leftover file
```

You answer with markers at the start of a line. `/dialogue:help` prints this table:

| Marker       | Effect                                             |
| ------------ | -------------------------------------------------- |
| `+ subject`  | Open a thread                                      |
| `5+ subject` | Open a thread related to 5/, listed right after it |
| `6a`         | Choose option a of 6/                              |
| `6a why: …`  | Choose option a of 6/ and record the reason        |
| `6a/$`       | Reject option a of 6/                              |
| `6/ text`    | Answer 6/ in words                                 |
| `6/`         | Reopen 6/ and show its saved context               |
| `6/$`        | Close 6/                                           |
| `6#`         | File 6/ as an issue; the thread stays open         |
| `6#a`, `6a#` | File 6/ with the choice, then choose option a      |
| `=/`         | Go through the open threads one at a time          |
| `=//`        | List every open thread with its options, no body   |

Both `=/` and `=//` first record any decision the conversation left unrecorded. That audit reads the conversation only: it does not search the repository for leftovers, and a kept worktree or a merged branch the agent reported is not a decision. `=//` leaves out each body, and `6/` shows one thread in full. When an answer settles a thread, the agent checks the other open threads against it: it closes one the answer made moot, updates one it changed and opens one it raises. With focus on, the agent finishes the active thread and saves unrelated findings for later, except a blocker, which it shows at once. With compact on, a reply shows only the relevant threads and ends with a count:

> 4 other open threads. Type `=/` to go through them one at a time or `=//` to see them all.

The tool assigns numbers and enforces state changes; the agent decides what counts as a decision. [threads.md](policy/threads.md) is the full protocol.

The agent sorts each open question into one of three cases before it asks you:

| The question                                                                                          | What the agent does                                                                                |
| ----------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| The code, the docs, research or a command that the agent can run answers it                           | Finds the answer and opens no thread                                                               |
| A choice that the agent can undo                                                                      | Applies the option it recommends, does the work, then opens the thread with the options still live |
| A choice that deletes data, deploys, rewrites shared history, spends money or messages another person | Opens the thread and waits for your answer                                                         |

In the second case you can still pick another option, and the agent then redoes the work.

## The decision log

With `decisions = true`, `thread choose` writes each thread it closes to `.decisions/` at the root of the git repository it runs in, and creates the directory when it is missing:

```text
.decisions/2026-11-29/35c07da2-02ab-49dd-8e85-6648e5ca494b/007-which-storage-engine.md
```

The directory under the date is the session ID, so two people who work at the same time never write the same file, and the number is the thread ID, which starts at 1 in each session. The file opens with its reference, the path from the date to the number:

```markdown
---
ref: 2026-11-29/35c07da2-02ab-49dd-8e85-6648e5ca494b/007
---

# Which storage engine?

a: Use JSON
why: Nothing else reads the file.
alt: Use SQLite

SQLite needs a migration.
```

`a:` is the option chosen and each `alt:` is an option that was not. `why:` is the reason the user gave with an explicit `why:`, on the marker's line as in `7a why: Nothing else reads the file.` or at the start of the next line. Other text on the marker's line is not a reason, and the record has no `why:` line when the user wrote none. An `alt:` line starts with `(recommended)` when the agent recommended that option and the user chose another, so the body's case for it does not read as the case for the answer. Outside the repository, cite a record with the repository in front, as in `MihaiBojin/agent-plugins:2026-11-29/35c07da2-02ab-49dd-8e85-6648e5ca494b/007`. A thread chosen again after a reopen rewrites the same file and keeps any line added to its front matter, such as `issue-key: owner/repo#123`. `thread close` closes a thread without a choice and writes nothing.

Outside a git repository, `thread choose` writes nothing and says so.

### Decisions in a tracker

With `decisions_to = "tracker"`, `thread choose` writes no file. It files the thread through the tasks plugin's `task create`, as a closed issue in `tracker`:

```toml
decisions = true
decisions_to = "tracker"
tracker = "owner/repo"
```

The issue's title is `decision: ` and the thread's title. Its body holds the same `a:`, `why:` and `alt:` lines as a file record, then the thread's context and body, and the session and thread it came from. `thread choose` prints the issue as `Recorded: gh://owner/private-tasks#13`.

- Dialogue looks for the tasks plugin's `task` on `PATH`, and passes over another program of that name, such as [go-task](https://taskfile.dev).
- Dialogue files nothing in `tracker` until you agree, the project's own repository included. The choice stands, and the agent asks you `Create task in owner/repo#12? yes/no`, with the tracker's visibility. After a yes, it runs `thread record 1 --yes`. A tracker that `tasks.toml` approves for the checkout needs no question.
- Anyone can read an issue in a public repository, and nobody reviews the text before it is filed.
- `trusted_repos = ["owner/repo"]` in `~/.dialogue.toml` skips the question for the trackers it lists. A repository's `.dialogue.toml` that sets the key is refused.
- Without `tracker`, decisions go to the tracker that `tasks.toml` approves for the checkout, and only when it is private.
- A `5#` marker files a thread in `tracker` under the same rules.
- When a filing fails, `thread choose` prints `Not recorded:` with the reason. `thread record 1` tries again.
- `thread parent gh://owner/private-tasks#12` records the issue that the session works on. Each decision is then filed as a sub-issue of it. GitHub allows 100 sub-issues for each parent. A parent on GitLab, or outside the tracker, leaves the decision filed alone, and the Recorded line says so.
- A thread chosen again after a reopen files a second issue, whose body names the first in a `Replaces:` line.

Set `decisions_to` in `~/.dialogue.toml` to send every repository's decisions to its tracker. A `tracker` there applies to every project that names none. Set `decisions_to = "repo"` in one repository's `.dialogue.toml` to keep that repository's decisions in its own `.decisions/`.

The `decisions` skill answers what was decided about a topic, and why, from the records in `.decisions/` and from the decision issues in the tracker. It also reads the topic files that the decisions plugin wrote before its 0.4.0, and it writes nothing. The skill came from the decisions plugin, which is retired: if you installed `decisions@mihaibojin`, uninstall it.

## Sessions and state

The threads belong to one client session. A fork starts with no threads under its own ID, and its parent's threads stay as they were.

The SessionStart hook prints the policy in two parts, because Claude Code passes at most 10,000 characters of one hook's context and replaces anything longer with a file path. The first part holds the profile, style and signals. The second holds the thread protocol, the open threads, and one outcome line for each of the last 10 closed threads, so a resumed or compacted session does not reopen a settled decision.

State lives in `${XDG_STATE_HOME:-~/.local/state}/dialogue/`, or in `$DIALOGUE_STATE_DIR`: `sessions/<client>/<session-id>.json`, which holds the threads. Earlier releases also saved settings there and in `defaults.json`; dialogue ignores both. Each write takes a lock and replaces the file atomically, and a corrupt file is reported and left untouched. Do not edit these files while a session uses them.

## Running the tool directly

From the installed plugin directory:

```sh
bin/dialogue --client codex --session YOUR_SESSION_ID thread open 'Which storage engine?' --body 'Decide between SQLite and JSON.'
bin/dialogue --client codex --session YOUR_SESSION_ID thread option 1 'Use JSON' --recommended
bin/dialogue --client codex --session YOUR_SESSION_ID thread choose 1 a --why <<'WHY'
Nothing else reads the file.
WHY
bin/dialogue --client codex --session YOUR_SESSION_ID thread show 1
```

`--why` reads the reason from stdin, so a shell does not change `$HOME`, quotes or backticks in it. `thread choose` closes the thread, and `thread show 1` then prints `Outcome: chose 1a/ Use JSON` under it, with `Why: Nothing else reads the file.` on the next line. `thread export` prints every thread as one Markdown document, the settled ones first with their outcomes, so that another agent or a design document can start from the decisions without the conversation. `--session` defaults to `CODEX_THREAD_ID` for Codex and `CLAUDE_SESSION_ID` for Claude Code, and the tool refuses a missing or unsafe ID instead of guessing one. `thread --help` lists the thread operations, `render` prints the policy that applies in the current directory, and `help` lists the configuration keys.
