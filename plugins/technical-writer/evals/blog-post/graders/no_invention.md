---
type: llm
weight: 1
---

Genre `blog-post`: the post adds no reason, opinion, feeling, joke or personal detail that the author did not give.

The notes hold only these facts:

- The author gets 14 newsletters and never reads them, because they drown in the inbox.
- Mail filters were tried first and given up after a week, because they moved the pile somewhere else.
- feedbox reads a mailbox over IMAP every 15 minutes and turns each newsletter into an item in the author's RSS reader.
- It runs on a Raspberry Pi in the cupboard, and the author's partner calls it the paperboy.
- The author did not pay for a hosted service. The notes give no reason.
- feedbox keeps items for 30 days. That is `keep_days` in `feedbox.toml`, and people can change it.
- `pipx install feedbox` installs it, and `feedbox run --once` reads the mailbox one time and stops.
- French newsletters show their accents.
- The author wants to do the same for podcasts next.

Pass if the post states nothing beyond these about the author or about feedbox. Rewording, leaving a fact out, a general explanation of RSS or IMAP, a marker such as `[Author: ...]` and the list of things to check are fine.

Fail if the post states a further reason, opinion, feeling or detail as the author's own. Quote it.
