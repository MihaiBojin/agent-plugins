---
name: new
description: Allocate the next number in a collection and open the draft
argument-hint: '<collection> "<title>"'
allowed-tools:
  - Bash(node ${CLAUDE_PLUGIN_ROOT}/skills/docket/docket.mjs:*)
  - Bash(node "${CLAUDE_PLUGIN_ROOT}/skills/docket/docket.mjs":*)
---

The first word of `$ARGUMENTS` is the collection directory in the archive
repo, the rest is the title. Run this once, from a checkout of the archive
repo:

```bash
node "${CLAUDE_PLUGIN_ROOT}/skills/docket/docket.mjs" reserve <collection>
```

The first line it prints is the number. The helper commits a stub
`<collection>/<nnnn>.md`, tags that commit `docket/<collection>/<nnnn>` and
pushes the tag. When another writer pushed that tag first, the helper undoes
its stub, fetches the tags and takes the next number. With no remote, the
local tag guards only this clone: say so. A failed push stops the command;
report the helper's error.

Then create the draft in whatever backend `<collection>/docket.toml` names:

- **notion**: create the page through the session's Notion MCP, titled
  `<nnnn>: <title>`, status `draft`. No Notion MCP in this session means stop
  and say so; do not draft it somewhere else.
- **gdocs**: the same through the session's Drive MCP.
- **git**: a branch on the archive repo, from the stub's commit, with the
  draft written over `<collection>/<nnnn>.md`; the pull request will be the
  discussion.

Then report the number and where the draft lives, in one or two lines. The
docket skill holds the judgment - anything beyond allocate-and-create is its
call, not this command's.
