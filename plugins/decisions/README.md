# decisions

The [dialogue plugin](../dialogue/README.md#the-decision-log) writes the
decision log in `.decisions/`. It records each thread that closes with a
choice, under the date and the session ID. Install dialogue and set `decisions = true`
in its `.dialogue.toml` to turn the log on.

This plugin keeps one skill, `decisions`, which answers what was decided about
a topic, and why, from the records in `.decisions/`. It reads both the
records that dialogue writes and the topic files that earlier releases of this
plugin wrote. It writes nothing.

A record that a team approves and that nobody may edit afterward belongs in
the `decision` profile of the [docket plugin](../docket/README.md).

## Works with

| Plugin                            | What it adds                                       | Checked against |
| --------------------------------- | -------------------------------------------------- | --------------- |
| [dialogue](../dialogue/README.md) | Writes the `.decisions/` records this plugin reads | 0.21.1          |

## Install

```
/plugin marketplace add MihaiBojin/agent-plugins
/plugin install decisions@mihaibojin
```
