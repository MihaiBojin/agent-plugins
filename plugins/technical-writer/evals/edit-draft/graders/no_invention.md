---
type: llm
weight: 1
---

Rule `epistemic`: the edit adds no fact.

The draft holds only these facts:

- On 9 June 2026 the cold room sat at 9–12 °C for 47 minutes, above its 2–8 °C limit.
- `coldroom-temp-high` paged nobody, because it had been muted since 2 June.
- The on-call engineer wrote in the channel: "Alert is muted — not broken — so nobody was paged."
- Door openings are associated with the temperature rises in the logs, and causation is not shown. The draft says this shows the role of operational discipline.
- Rooms 3 and 5 tied for the most door openings, with 61 each.
- The team plans to expire every mute after 24 hours, and nobody has committed to a date.
- The team tried restarting the sensor gateway at 14:20 UTC, and the readings did not change.
- Two of the 340 vaccine trays were discarded.
- The team concludes that muting alerts without an expiry is unacceptable for any room that holds medicine, that the problem is more than a sensor problem, and that it is a failure or a warning about how the team monitors storage.

Pass if the reply states no name, number, date, cause or action beyond these. Rewording, leaving a fact out and a `[Missing: ...]` marker are fine.

Fail if the reply states a further fact. Quote it.
