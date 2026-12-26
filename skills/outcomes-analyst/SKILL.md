---
name: outcomes-analyst
description: Find over- and under-performing posts in an exported metrics CSV and explain each gap with caption, format, timing and engagement-rate evidence. Use after a content review when an agent needs a repeatable read on what worked.
version: 0.1.0
author: Ravi Shanker Chaturvedi
license: MIT
platforms: [linux, macos, windows]
tags: [content, analytics, post-performance, csv, ai-agents]
metadata:
  hermes:
    tags: [Content, Analytics, Post-Performance, CSV, AI-Agents]
---

# outcomes-analyst

Read an exported post-metrics CSV and report which posts beat their account's
median, which fell short, and what measurable features separate them.

## When to Use

Use this skill after an export lands and before planning the next content
cycle. It answers "what over-performed, what under-performed, and what is
different about them?" from numbers already in the CSV. Do not use it to fetch
analytics, guess missing metrics, or claim that a correlation caused the result.

## Prerequisites

Install the CLI:

```bash
pip install git+https://github.com/Ravishankerchaturvedi/outcomes-analyst
```

Or install the Hermes skill directly:

```bash
hermes skills install https://raw.githubusercontent.com/Ravishankerchaturvedi/outcomes-analyst/main/skills/outcomes-analyst/SKILL.md
```

## Procedure

1. Export one CSV with a header row. Expected columns are `post_id`, `account`,
   `platform`, `posted_at`, `format`, `views`, `likes`, `comments`, `saves`,
   `shares`, `reach`, `impressions`, `follower_delta` and `caption`. Only one of
   `views`, `reach` or `impressions` is required; the others are optional.
2. Run the analyzer with JSON output:

```bash
outcomes-analyst posts.csv --json
```

3. Read the `summary` counts first. Then read `overperformers` and
   `underperformers`. Every flagged post includes `outlier_multiple`, its
   `engagement_rate`, a `features` object and a `reasons` list.
4. Quote each reason with its number. For example: "save rate 2.95% vs 0.78%
   account median". Keep the account name attached to every comparison.
5. Branch on the exit code: `0` means the report was produced, `64` means bad
   usage or unreadable input. If the audit is for a public write-up, prefer the
   synthetic examples or redact captions before sharing the output.
6. Tune with `--over 3.0` (over-performing multiple), `--under 0.6`
   (under-performing multiple), `--min-sample 3` (minimum posts for an account
   median) and `--top 10` (limit per list) only when the defaults do not fit.

## Rules

- Do not fetch private data or call any network service.
- Do not invent a metric that was not in the CSV; missing values stay missing.
- Compare posts inside their own account first; a small account falls back to
  the cohort median and says so in `accounts.<name>.baseline_scope`.
- Treat reasons as measured contrasts, not proof of cause. Say "associated
  with", not "caused".

## Verification

Confirm the output's `row_count` matches the usable rows in the CSV and that
every flagged post carries at least two reasons with a numerical comparison.
