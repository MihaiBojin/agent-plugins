# MihaiBojin agent plugins

Mihai Bojin's personal plugin marketplace, serving Claude Code and Codex from
one catalog each. What lives here is personal and process tooling; release
tooling stays in
[releasetools/agent-plugins](https://github.com/releasetools/agent-plugins),
and the two never cross-list.

Add the marketplace once. Everything after that is installing plugins from it.

## Claude Code

```shell
claude plugin marketplace add MihaiBojin/agent-plugins
claude plugin install <name>@mihaibojin
```

Both steps work as `/plugin marketplace add` and `/plugin install` inside a
session.

## Codex

```shell
codex plugin marketplace add MihaiBojin/agent-plugins
codex plugin add <name>@mihaibojin
```

## What is published

| Plugin                                                                       | What it does                                                                                                 |
| ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| [dialogue](./plugins/dialogue#readme)                                        | Reply style, a persistent thread backlog and the `.decisions/` log, configured by `.dialogue.toml`           |
| [docket](./plugins/docket#readme)                                            | Numbered document collections, argued through review, frozen into an immutable archive                       |
| [decisions](./plugins/decisions#readme)                                      | Answers what was decided and why, from the `.decisions/` log that dialogue writes                            |
| [technical-writer](./plugins/technical-writer#readme)                        | Write software prose, PR descriptions and project READMEs, and audit a README against its repository         |
| [tasks](./plugins/tasks#readme)                                              | File an issue in the tracker you approved for the checkout, mirror it into another tracker, and sync the two |
| [worktrees](https://github.com/MihaiBojin/worktrees/tree/main/plugin#readme) | Read CI, rebase onto the head branch, describe, ship and merge pull requests, and prune finished worktrees   |

A change to a plugin in `plugins/<name>/` ships through a pull request.
After a version bump merges to `main` and `validate.yml` passes on that
commit, `ship-it` publishes its signed `<plugin>/v<version>` tag through
`release:tag`. `worktrees` lives in
[MihaiBojin/worktrees](https://github.com/MihaiBojin/worktrees/tree/main/plugin)
beside the CLI it drives, and both catalogs fetch it from there at a release
tag. It needs the `worktrees` CLI, which `uv tool install git-worktrees`
installs. See [AGENTS.md](./AGENTS.md) for how that works.

## Development

```shell
npm run check    # format, shellcheck, all test suites, then both validators
```

A plugin written in shell brings its own tests: `npm run test:shell` runs
`bats` against throwaway repositories with a local bare `origin` and stubbed
`gh` and `glab` on PATH, and `npm run lint:shell` runs `shellcheck` through
every sourced file. Both run in CI on Linux and on macOS, because macOS ships
bash 3.2 and that is the one these are written for.

The layout and the validation machinery are ported from
[releasetools/agent-plugins](https://github.com/releasetools/agent-plugins),
where they earned their keep first: `validate-plugin.mjs` checks one plugin's
own layout, `validate-marketplaces.mjs` checks what holds between the two
catalogs, `sync-catalogs.mjs` rewrites both catalogs from `plugins/`, and
`check-version-bump.mjs` insists that a changed plugin says so in its version.

Two pieces did not make the trip. `install-agent-skills.mjs` - the copy-based
installs for agents that read no manifest (Hermes, Gemini, Antigravity) - only
served the arrangement where a plugin's source repo seeds those agents from a
global install; it can come back when a plugin here wants those installs. The
TypeScript test setup went with it: it existed for tests inherited from a
TypeScript repository, and everything here is plain ESM, so there is no
`typecheck` to run.
