---
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
---

Use the write-technical-prose skill. Edit this postmortem section so it reads like a person wrote it. Keep its scope: do not add sections. Reply with only the edited text, in Markdown.

## What we learned about the cold-room alerts

It's not just a sensor problem, it's a wake-up call for how we monitor storage. On 9 June 2026 the cold room sat at 9–12 °C for 47 minutes, well above its 2–8 °C limit, and `coldroom-temp-high` never paged anyone. Here's the thing: the alert had been muted since 2 June.

The on-call engineer wrote in the channel: "Alert is muted — not broken — so nobody was paged." That distinction matters.

Additionally, door openings are associated with the temperature rises in the logs, underscoring the pivotal role of operational discipline. We have not shown that they cause them. Rooms 3 and 5 tied for the most door openings, with 61 each.

We plan to expire every mute after 24 hours, but nobody has committed to a date. We tried restarting the sensor gateway at 14:20 UTC. The readings did not change.

Two of the 340 vaccine trays were discarded. We therefore conclude that muting alerts without an expiry is unacceptable for any room that holds medicine. That's the real lesson.
