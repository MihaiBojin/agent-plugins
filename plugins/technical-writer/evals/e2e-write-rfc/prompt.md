---
tags: [e2e]
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
disallowed_tools: [Bash]
---

Write this up as an RFC. I only want the outline for now. You cannot start an agent here, so write it yourself and reply with only the outline, in Markdown.

problem: two writers who start a draft at the same time get the same document number. happened twice last month.

readers: the maintainers of the numbering tool. they know git, they dont know this bug.

decided: reserve each number by pushing a git tag `docket/<collection>/<nnnn>` to the remote, because the remote accepts a tag only once. we rejected a registry file because it needs a commit on the default branch for every number.

not decided: whether the setup command should create the tag ruleset itself.
