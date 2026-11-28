---
name: scaffold
description: Turn a directory of the current repo into a docket collection
argument-hint: "<collection> [rfc|decision] [notion|gdocs|git]"
allowed-tools:
  - Bash(cp ${CLAUDE_PLUGIN_ROOT}/skills/docket/docket.mjs .github/scripts/docket.mjs)
  - Bash(cp "${CLAUDE_PLUGIN_ROOT}/skills/docket/docket.mjs" .github/scripts/docket.mjs)
  - Bash(cp ${CLAUDE_PLUGIN_ROOT}/skills/docket/docket-ci.yml .github/workflows/docket-ci.yml)
  - Bash(cp "${CLAUDE_PLUGIN_ROOT}/skills/docket/docket-ci.yml" .github/workflows/docket-ci.yml)
  - Bash(cp ${CLAUDE_PLUGIN_ROOT}/skills/docket/collection-agents.md:*)
  - Bash(cp "${CLAUDE_PLUGIN_ROOT}/skills/docket/collection-agents.md":*)
  - Bash(mkdir -p .github/scripts .github/workflows)
---

`$ARGUMENTS` is the collection directory, then optionally the profile and the
backend. Ask for whichever of the two is missing - profile `rfc` or
`decision`, backend `notion`, `gdocs` or `git` - rather than defaulting.

Then, from the archive repo's root, four writes and nothing else:

1. Create `<collection>/docket.toml`:

   ```toml
   profile = "<profile>"
   backend = "<backend>"
   width = 4
   ```

2. Copy the check into the repo, so CI never depends on this plugin being
   installed:

   ```bash
   mkdir -p .github/scripts .github/workflows
   cp "${CLAUDE_PLUGIN_ROOT}/skills/docket/docket.mjs" .github/scripts/docket.mjs
   cp "${CLAUDE_PLUGIN_ROOT}/skills/docket/docket-ci.yml" .github/workflows/docket-ci.yml
   ```

3. Copy the collection's rules in beside the documents, so somebody working
   here without this plugin reads them before CI tells them:

   ```bash
   cp "${CLAUDE_PLUGIN_ROOT}/skills/docket/collection-agents.md" <collection>/AGENTS.md
   ```

   Copy it as it stands. Do not summarise it, and do not substitute the
   collection's name for the `<collection>` placeholder in its examples.

Say what was written, and that `AGENTS.md` states the rules the workflow will
enforce on every pull request once committed. Then say what makes the check
binding, which this command does not set: the `immutability` job as a
required status check, direct pushes to the default branch blocked, and a
`CODEOWNERS` entry for `.github/scripts/docket.mjs` and
`.github/workflows/docket-ci.yml`.

Then say that without a tag ruleset, a `git push --force` can move or delete
a `docket/<collection>/<nnnn>` tag and free a number that a draft holds.
When the archive repo is on GitHub, offer to create the ruleset that
[the reference](../skills/docket/reference.md) gives, and create it only when
the user says yes. It needs admin rights; a refusal from GitHub ends the
offer, so report it. On another host, name the setting and leave it to the
user.

Commit only if the user asks. If the directory is already a collection, or
the workflow file already exists, say so and change nothing.
