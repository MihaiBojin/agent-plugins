---
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
---

Write a short post for my personal blog from these notes. I cannot answer questions now. Reply with the post in Markdown, and after it a list of what I need to check.

i get 14 newsletters and i never read them, they drown in my inbox. first i tried mail filters, gave up after a week, they just moved the pile somewhere else.

so i wrote feedbox. it reads a mailbox over imap every 15 min and turns each newsletter into an item in my rss reader. it runs on a raspberry pi in the cupboard, my partner calls it the paperboy.

say why i didnt just pay for a hosted service.

it keeps items for 30 days, its `keep_days` in `feedbox.toml`, people can change that. to try it: `pipx install feedbox`, then `feedbox run --once`, that reads the mailbox one time and stops.

took me 41 commits. PR #12 fixed the accents in french newsletters, they work now.

next i want to do the same for podcasts.
