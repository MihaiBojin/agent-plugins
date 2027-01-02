# Agent brief

Reader: an agent that knows only what the brief says. Google's unit on LLMs
treats prompting as technical writing, and its checklist gives the shape.

## Shape

A brief has nine parts:

1. A role.
2. The goal: what the reader of the output should know or do.
3. The audience and document type of the output.
4. The context, with each attachment marked as fact or draft. A model assumes
   that attachments are true, so it can describe bugs in attached code as
   features. Give a file that the agent can read as its path, not as pasted
   text.
5. Constraints, such as "use only these sources".
6. What is already ruled out.
7. The done criterion: the check that shows the work is finished. The agent
   adds no check above it.
8. The actions that need a stop first, such as a deploy, deleted data, a
   force-push to a shared branch, or a message to a person outside the task.
   The agent makes every other choice and reports it with its reason.
9. The format and length of the output.

## Rules

- A brief for a retry or a follow-up carries the original brief, each later
  instruction, and the report of the previous agent.

Sources: TW2 Using LLMs. Parts 7 and 8, the file paths and the retry rule are
practice, from the `poteto-mode` skill of
[cursor/plugins](https://github.com/cursor/plugins/tree/main/pstack).
