---
type: regex
pattern: '\bthoughts\?|what do you think\?|agree\?|tag (?:someone|a friend)|like and|comment "?yes'
flags: i
match: not_contains
---

Genre `linkedin-post`: the post does not ask for likes, tags or one-word comments.
