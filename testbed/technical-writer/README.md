# technical-writer benchmark

The benchmark writes six documents with the `write-technical-prose` skill, without it, and with each rule or group of
rules removed. It measures how simple each document reads, and a judge model grades it against every rule of the
skill. A rule earns its place when removing it changes what gets written.

```sh
make plan        # sessions and estimated dollars for the default run
make run         # every group removed in turn, with claude:haiku and codex:gpt-6-luna:low; asks first
make run-rules   # every rule removed in turn, about three times the sessions
make compare     # off, full and unprompted against writing-skills; make plan-compare estimates it
make report      # rebuild bench.md and bench.csv for out/latest-run
make test        # the unit tests; no model
make clean       # delete out/ and the scratch space
```

| Variable                        | Default               | Sets                                                                        |
| ------------------------------- | --------------------- | --------------------------------------------------------------------------- |
| `CLAUDE_MODEL`, `CODEX_MODEL`   | `haiku`, `gpt-6-luna` | the writer models; an empty one skips that client                           |
| `CLAUDE_EFFORT`, `CODEX_EFFORT` | none, `low`           | the writers' reasoning effort                                               |
| `JUDGE`                         | `claude:sonnet`       | the model that grades each document                                         |
| `REPEAT`                        | `6`                   | sessions per task and configuration                                         |
| `JOBS`                          | `6`                   | sessions at a time                                                          |
| `ARGS`                          | none                  | anything else for `bench.py`, such as `ARGS='--task runbook --config full'` |

## Configurations

| Name          | Runs                                                                                                                        |
| ------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `off`         | the task without the plugin                                                                                                 |
| `full`        | the plugin as it is                                                                                                         |
| `unprompted`  | the plugin as it is, on the task as written                                                                                 |
| `*NAME`       | the plugin with one group of rules removed, from [data/groups.json](data/groups.json), or `*dials`, without the dials table |
| `-ID`         | the plugin with one rule removed, with `--units rules`                                                                      |
| `rival`       | writing-skills instead of the plugin, on the task as written, with `--units compare`                                        |
| `rival-named` | writing-skills, with the task's own writing-skills skill named, with `--units compare`                                      |

A configuration without a rule deletes that rule's `### \`id\``section from a copy of`SKILL.md`, up to the next
heading. Every configuration with the plugin starts its prompt with "Use the write-technical-prose skill.", so a short
task cannot skip the skill and leave every rule untested; `off`gets the task as written.`unprompted` also gets it as
written, so its skill-loaded rate is how often the skill fires for a document request that does not name it.

## Tasks

[data/tasks.json](data/tasks.json) lists them. Four reuse the prompt of an eval case in
`plugins/technical-writer/evals/`: a runbook, a postmortem, a design doc and a deprecation notice. Two are short
genres of their own: an incident update and an error message.

## Comparing with writing-skills

`make compare` runs [surendranb/writing-skills](https://github.com/surendranb/writing-skills) on the same tasks,
next to `off`, `full` and `unprompted`. The benchmark clones it at the commit in [data/rival.json](data/rival.json)
into the scratch space, so none of its files enter this repository. Both clients get its whole plugin, so its
skills can call `de-ai` as their own Verify steps say.

writing-skills has 21 skills and no single entry point. `rival` gets the task as written, so its skill-loaded rate
is how often writing-skills fires unasked, as `unprompted` measures for technical-writer. `rival-named` starts
the prompt with "Use the SKILL skill.", where SKILL is the task's `rival` in [data/tasks.json](data/tasks.json):

| Task            | Skill                  |
| --------------- | ---------------------- |
| runbook         | `asd-ste100`           |
| postmortem      | `blameless-postmortem` |
| design-doc      | `google-dev-docs`      |
| deprecation     | `google-dev-docs`      |
| incident-update | `brevity-briefing`     |
| error-message   | `google-dev-docs`      |

`rival-named` against `full` is the fair pair: each plugin is told to use its skill. Skill loaded counts any
writing-skills skill, and `case.json` lists which ones loaded, in order.

The benchmark changes two files in its copy, because Codex 0.172 cannot install the plugin as published. It deletes
the root `plugin.json`, which Codex reads first and rejects. It also adds `"skills": "./skills/"` to
`.codex-plugin/plugin.json`, without which Codex loads none of the skills.

Two parts of the comparison favor technical-writer. Rules passed grades every document against the rules of
write-technical-prose, which writing-skills never saw. Four of the six tasks come from technical-writer's own evals.
Neutral passed, from the checks in [data/neutral.json](data/neutral.json), and the readability measures hold for
both plugins; read those first. The judge answers the neutral checks in the same call as the 26 rules, so those
rules can still color its answers.

## What it measures

| Measure                                   | What it counts                                                   |
| ----------------------------------------- | ---------------------------------------------------------------- |
| Words, sentences                          | prose only: code blocks and inline code are left out             |
| Words per sentence, long sentences        | sentence length, and sentences over 25 words                     |
| Characters per word, long words %         | word length, and the share of words with three syllables or more |
| Grade                                     | the Flesch-Kincaid grade level, from sentence and word length    |
| Passive, dashes, contractions             | marks the shared rules forbid                                    |
| Tells per 1,000 words                     | the humanizer's patterns that a regular expression finds         |
| Clause colons                             | colons that join two clauses, as `colon_connectors`              |
| Headings, bullets, numbered items, tables | the document's structure                                         |

A colon counts as a clause colon when a letter, a closing bracket or a quotation mark comes before it, a lowercase
word comes after it, and the clause before it has three words or more. That leaves out a label such as `Note:`, a
`[Missing: what is needed]` marker and a colon before a list item that starts with a capital. The count is not one
of the tells, because a colon before an explanation is correct prose. It answers one question: does a writer that
is told to use no dashes join its clauses with colons?

The judge gets the task, the document and the full text of every rule, whatever the configuration removed. It
answers pass, fail with a reason of up to 20 words, or na for a rule that cannot apply. A rule's pass rate where it
was removed says what the writer does when nobody told it the rule. In the same call, the judge answers the six
neutral checks in [data/neutral.json](data/neutral.json): facts kept, nothing invented, the output instruction
followed, the next action clear, the genre's parts present, and no habit of machine-written text. `grades.json`
keeps those under `neutral`.

## The report

`bench.md` has four tables for each writer model:

- each configuration's mean measures, how often the skill loaded, the share of rules passed, the share of neutral
  checks passed and the size of `SKILL.md`
- each rule's pass rate without the plugin, with it, in the configuration that removes it, and in `rival-named`
- each neutral check's pass rate in `off`, `full`, `unprompted`, `rival` and `rival-named`
- each removed unit's p-value and effect, from the dialogue testbed's ablation statistics: every configuration
  but `off`, `unprompted`, `rival` and `rival-named` is the null, each task a scenario, and the measures and
  verdicts the counts

`bench.csv` has one row per session. Each case directory under `out/RUN/cases/` keeps `reply.md`, `metrics.json`,
`grades.json` with the judge's raw answer and reasons, `case.json`, the client's events and its stderr.

## Isolation

Claude Code runs with `--setting-sources project,local`, so your `CLAUDE.md`, rules, memory and installed plugins
stay out, and with only the Read, Glob, Grep and Skill tools. Codex runs read-only with a throwaway `CODEX_HOME`
that holds your login and the plugin copy, or no plugin for `off`. Each session starts in an empty directory.

The benchmark imports the dialogue testbed's client parsers, prices, judge client and statistics from
`../dialogue`, so both report effects the same way.
