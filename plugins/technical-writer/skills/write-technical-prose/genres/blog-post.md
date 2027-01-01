# Personal blog post

Reader: someone who does not know the project, reads out of interest and can
stop at any line. They arrive asking why this is worth their time.

The author's name is on the post, so the voice, the reasons and the opinions
come from the author. The writer puts them in order, checks the facts and
corrects the language.

## Before the draft

1. Ask for the author's rough notes, in any order and any state.
2. If there are no notes, ask four questions: what annoyed you, what did you try
   first, what did you decide against, and how do you use the result?
3. Ask for the purpose in one sentence, such as "a retrospective of the year".
4. Read one post that the author wrote or likes, and match its sentence length,
   humor and punctuation.

Pull requests, issues and code are for checking facts. A post outlined from them
reads like release notes, because they record what changed and not why the author
cared.

## Shape

1. Opening: what this is, in one or two sentences, then why the author made it.
2. Sections in the order the problems came up. Each ends where the next begins.
3. For a tool: what the reader needs, and how to try it.
4. Ending: a return to the opening, or what comes next.

Inside a section, give the problem first, then what works now.

## Rules

- Keep the author's sentences. Correct the language, split the long ones and move
  them. Rewrite one only when it is unclear.
- Tell the story in the first person, and give instructions in the second.
- Describe what happens now (`current_state`). Keep history only when it explains
  a decision: what was tried, what was rejected and why.
- Replace each vague amount with a checked number, or cut it. Cut a number that
  only shows how much work was done (`quantify`).
- In a post about a tool, a heading names its topic: "Log rotation", and not "One
  log that doesn't grow forever". An essay may use a claim as a heading.
- Put each link on the words it explains. Link what a reader will use, and leave
  out pull requests, issues and commits.
- After a command, say what each option does. When the text says that a setting
  can change, show the lines to change.
- Leave out the test record and the size of the work, unless they are the topic.

## Exceptions to the shared rules

- Contractions are allowed (`complete_grammar`).
- Humor, idioms, feelings and a greeting are allowed when the author supplied them
  (`no_filler`, `plain_words`).
- A missing motive or opinion is a question for the author. Do not publish a
  `[Missing: what is needed]` marker, and do not fill the gap (`epistemic`).

## With the draft

List for the author, outside the post:

- each reason, opinion, joke or personal detail that they did not supply
- each claim that could not be checked

Expect the author to edit the text. Compare the two versions, and apply the
difference to the rest of the post.

Sources: practice. The [analysis](https://github.com/MihaiBojin/agent-plugins/blob/main/docs/superpowers/specs/2027-01-01-blog-post-style.md)
compares two posts by one author.
