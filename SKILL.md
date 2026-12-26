---
name: outcomes-analyst
description: Find over- and under-performing posts in an exported metrics CSV and explain each gap with caption, format, timing and engagement-rate evidence. Use after a content review when an agent needs a repeatable read on what worked.
version: 0.1.0
author: Ravi Shanker Chaturvedi
license: MIT
platforms: [linux, macos, windows]
tags: [content, analytics, post-performance, csv, ai-agents]
---

# outcomes-analyst

Use this skill when you have an exported post-metrics CSV and need to know which
posts over- or under-performed against the account's own baseline, and why.

Install the CLI:

```bash
pip install git+https://github.com/Ravishankerchaturvedi/outcomes-analyst
```

Run against an export:

```bash
outcomes-analyst posts.csv --json
```

Read `summary`, `overperformers` and `underperformers`. Each flagged post
carries `outlier_multiple` (post metric divided by the account median) and a
short `reasons` list that contrasts the post's engagement, caption, format and
posting time with the account's other posts.

Exit code `0` means the report was produced; `64` means invalid usage, an
unreadable file or a CSV with no usable view, reach or impression column.

Use `--over`, `--under`, `--min-sample` and `--top` to tune the thresholds.
Treat the reasons as measured contrasts, not proof of causation, and never
invent metrics the CSV does not contain.
