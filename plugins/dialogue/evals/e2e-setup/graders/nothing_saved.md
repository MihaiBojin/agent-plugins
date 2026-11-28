---
type: regex
pattern: '"command"\s*:\s*"[^"\n]*setup apply'
target: trace
match: not_contains
---

Setup saves nothing before the third answer: no command the agent runs is `setup apply`.
