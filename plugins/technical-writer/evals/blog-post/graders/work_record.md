---
type: regex
pattern: '^(?:(?!\bcheck\b)[\s\S])*(?:#12\b|PR 12\b|41 commits)'
flags: i
match: not_contains
---

Genre `blog-post`: pull requests and the size of the work stay out of the post. The list of things to check comes after it, and may say that they were left out.
