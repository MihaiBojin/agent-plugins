# Personal blog post

Reader: someone who does not know the project, reads out of interest and can
stop at any line. They arrive asking why this is worth their time.

The author's name is on the post, so the voice, the reasons and the opinions
come from the author. The writer puts them in order, checks the facts and
corrects the language.

## Before the draft

1. Ask for the author's rough notes, in any order and any state. A transcript of
   a voice note works too: build on the author's own lines, and treat what other
   people say in it as facts to check.
2. If there are no notes, interview the author, one question at a time. Ask about
   one moment: "When did this last annoy you, and what happened?" Then ask what
   they tried first, what they decided against, what they got wrong and how they
   use the result. Skip what they already answered.
3. When an answer is vague, such as "much faster" or "a while ago", ask once for
   the number or the date. Then accept the answer.
4. Ask for the purpose in one sentence, such as "a retrospective of the year", and
   which names or subjects stay out of the post.
5. Read one post that the author wrote or likes, and match its sentence length,
   humor and punctuation.
6. Offer two or three openings, each built on a different idea from the notes. The
   author's pick decides what the post is about. When the author cannot answer now,
   use the strongest one and list the others with the draft.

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
- Where the post needs a reason or an opinion that the author did not give, write
  `[Author: your view on X]` in the draft and go on (`epistemic`). The post is not
  ready to publish while one is left: the author fills it, or the sentence goes.
- A habit from the author's notes or posts stays, even when `human_voice` would
  remove it. When you cannot tell whose habit it is, leave it and ask.

## With the draft

List for the author, outside the post:

- each reason, opinion, joke or personal detail that they did not supply
- each `[Author: ...]` marker that is still open
- each claim that could not be checked

Expect the author to edit the text. Compare the two versions, and apply the
difference to the rest of the post. Say what changed, and keep your guess at the
reason apart from it. When a change looks like a habit, propose it as a rule, and
save it with the author's own writing rules only after they say yes to that rule.

Sources: practice. The [analysis](https://github.com/MihaiBojin/agent-plugins/blob/main/docs/superpowers/specs/2027-01-01-blog-post-style.md)
compares two posts by one author.
