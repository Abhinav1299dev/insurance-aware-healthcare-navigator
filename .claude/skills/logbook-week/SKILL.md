---
name: logbook-week
description: Draft a weekly entry for the MIT-WPU capstone logbook (Weekly Activity Chart) from this repository's git history. Use when the user asks for a logbook or weekly progress entry.
---

1. Ask for the week's dates if they were not given. Then run:
   `git log --since=<start> --until=<end> --format="%h %ad %an %s" --date=short`
2. Group the commits into 2–4 activities. Describe each in plain academic language (what was built or studied, and
   why), and map it to a course activity: requirements, design, implementation, testing, deployment, documentation
   or paper.
3. Output a table with the logbook's columns: Week No., Activity, Activity Completed (Yes/Partly). Add a one-line
   plan for next week. Leave the signature columns empty.
4. Describe only work that appears in the history or that the user tells you about. Never invent progress.
