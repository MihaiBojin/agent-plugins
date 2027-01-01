# How to write a personal blog post that sounds like its author

`write-technical-prose` has no genre for a personal blog post. This analysis
compares two posts for mihaibojin.com that Claude worked on in the same week,
and gives the reasons for the `blog-post` genre of technical-writer 0.8.0.

- Post A, [Too much to build, too little time](https://mihaibojin.com/blog/too-much-to-build-too-little-time),
  has the voice that the author wants.
- Post B, an article about herdofmacs, needed several rewrites. The author said
  that its early drafts read like AI.

## Finding

The author wrote post A's voice. Claude ordered the text, checked it and
corrected the language. The two posts started from different material:

|                                       | Post A                                                                                     | Post B, first draft                           |
| ------------------------------------- | ------------------------------------------------------------------------------------------ | --------------------------------------------- |
| Source                                | The author's rough draft, about 560 words                                                  | 65 pull request descriptions                  |
| Who supplied the reasons and opinions | The author                                                                                 | Claude, by inference                          |
| Brief                                 | The kind of post and its purpose: a retrospective of the year, and a promise to write more | The path from a first version to a stable one |
| Author's first reaction               | Edited a few lines and published                                                           | "No AI agent voice"                           |

In post A, 32 of the 58 sentences share at least half of their longer words with
one sentence of the rough draft. The section with the least reuse, 3 of 9, is the
one about the industry, which Claude researched. Word overlap is a rough measure:
it misses a paraphrase and counts a coincidence.

Pull request descriptions say what the code does. They leave out what annoyed the
author, what they tried first and what they decided against. A draft made from
them has the tool as its subject and one section for each feature.

## How post A was made

1. The author wrote down every idea, in the order it came, with the mood and the
   unfinished sentences left in.
2. The author named the kind of post and its purpose in two sentences.
3. Claude looked up each vague statement. "Most" archived projects became "seven
   of those eleven repos". "Little over a year ago" got a date and a link.
4. Claude put the ideas in order: what changed in general, what changed for the
   author, what it means, and what comes next.
5. Claude kept the author's sentences where they worked, and split the long ones.
   The mean length went from 22 words to 15.
6. Claude listed what it had added, and asked about the open choices. It did not
   guess the end of an unfinished sentence.
7. The author edited the draft in place, then published it.

Step 7 shows what was still missing. The author's edits made the text more
personal and more exact:

| Claude's draft                  | Author's edit                           |
| ------------------------------- | --------------------------------------- |
| The repo dates from December 14 | I started that project on December 14   |
| it took up my spare time        | it took up all my spare time            |
| something meaningful            | something meaningful (in my spare time) |
| CI job 123                      | CI job #123                             |
| follow this advice              | follow my own advice                    |
| The post ended on that line     | Happy New Year, all! 🥳                 |

The author also removed one promised topic and added another.

## What the style is

- **The author is the subject.** "I bought a Mac mini, then wrote automation",
  and not "the tool provides automation".
- **One thing causes the next.** Paragraphs are joined by "then", "until I
  realized", "so I started" and "by then". Each ends on the problem that the next
  one solves.
- **Feelings are plain and small.** "Managing them was getting annoying." "It feels
  like three years, at least!"
- **It admits things.** It opens with a habit the author failed to build, and says
  that seven projects are archived.
- **Numbers make a point.** Each one supports the sentence it is in.
- **Links sit on the words they explain.** There are no reference numbers.
- **Sentence length varies** from 4 words to more than 50, with a median of 13.
- **Asides go in parentheses**, and there are few of them.
- **The end returns to the opening**, here the writing habit.

The counts below exclude code and tables. "First person" counts I, my and me, and
"second person" counts you and your, for each 1,000 words.

|                        | Post A | Post B, first draft | Post B, before this analysis | Post B, after |
| ---------------------- | ------ | ------------------- | ---------------------------- | ------------- |
| First person           | 56     | 24                  | 17                           | 42            |
| Second person          | 2      | 9                   | 36                           | 14            |
| Links to pull requests | 0      | 26                  | 21                           | 0             |
| Tables                 | 0      | 1                   | 2                            | 1             |

The author's older tutorial about Let's Encrypt has 15 and 30. Second person is
therefore right for instructions, and first person for the story around them.

## What the author corrected in post B

Each correction is a rule that the drafts broke:

| Correction                                                                         | Rule                                                                       |
| ---------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| "Trying to make it sound positive without a clear reason"                          | State the fact. Leave out the verdict on it.                               |
| "It's a bit abrupt. Why would the audience expect it?"                             | Describe the problem before the feature that solves it.                    |
| "One log that doesn't grow forever" is pretentious                                 | Name the topic in the heading: "Log rotation".                             |
| "Commands you can guess" and "Try it, if you have at least one Mac" are roundabout | The same rule.                                                             |
| "Nobody will read them", about links to pull requests                              | Link what the reader will use.                                             |
| Drop "What I haven't tested" and "What it took"                                    | Leave out the record of the work. Tell the author about gaps in the reply. |
| "Be more direct, drop the it"                                                      | Start each list item with its verb.                                        |
| Asked for the rejected consensus design                                            | Say what was considered and why it lost.                                   |
| "This historical context is irrelevant. Focus on what happens now"                 | Keep history only when it explains a decision.                             |
| "Explain --pretty", and show the settings that can change                          | After a command or a setting, give the reader what they need to use it.    |

Post A's headings make a claim ("Everyone is building their own everything"), and
the author kept them. In post B, which explains a tool, they asked for the topic.
Use a claim in an essay and a topic in a post about a tool.

## Rules for the genre

Reader: someone who does not know the project and can stop at any line.

1. Ask for the author's rough notes before drafting. If there are none, ask what
   annoyed them, what they tried first, what they decided against and how they use
   the result. Their own prompts from the work are a second source, with permission.
2. Use pull requests, issues and code to check facts, and never as the outline.
3. Keep the author's sentences. Correct the language, split the long ones, and
   change the order.
4. Write the story in the first person and the instructions in the second.
5. Start each section with the problem. Say what was tried, then what works now.
6. Replace each vague amount with a checked number, or leave it out.
7. Do not invent a motive, a feeling or an opinion. In the reply, list each
   sentence that the author did not supply.
8. Keep contractions. The shared rule `complete_grammar` forbids them, so this genre
   makes an exception.
9. Expect the author to edit the text, and learn from the difference.

The habits under "What the style is" belong to one author, so the genre leaves them
out and tells the writer to read a post that the author wrote or likes.

No eval covers the genre. One could give the model rough notes, then check that it
keeps the author's sentences and lists its own additions.

## Limits

The analysis covers two posts by one author. Post B was not published when this was
written, so its last column shows a draft that changed again afterwards.
