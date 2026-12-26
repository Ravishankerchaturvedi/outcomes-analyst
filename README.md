# outcomes-analyst

[![tests](https://github.com/Ravishankerchaturvedi/outcomes-analyst/actions/workflows/tests.yml/badge.svg)](https://github.com/Ravishankerchaturvedi/outcomes-analyst/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

**Find the posts that beat their account's baseline, explain why with evidence, and flag the ones that quietly flopped — from one exported CSV.**

## Problem

Raw view counts make every account look different: a post with 1,200 views can
be a win for one account and a failure for another. Spreadsheet reviews then
anchor on the biggest number instead of the account's own normal day. This tool
compares each post with its account's median, marks clear over- and
under-performers, and explains the gap with measurable caption, format, timing
and engagement-rate contrasts. It does not call a model, scrape a network or
invent missing metrics.

## Install

```bash
pip install git+https://github.com/Ravishankerchaturvedi/outcomes-analyst
```

For the local checkout with tests:

```bash
pip install -e .[test]
```

Use it as a Hermes Agent skill:

```bash
hermes skills install https://raw.githubusercontent.com/Ravishankerchaturvedi/outcomes-analyst/main/skills/outcomes-analyst/SKILL.md
```

## Quickstart

```bash
outcomes-analyst examples/creator-week.csv --top 1
```

Real output (run on 2026-12-26):

```text
outcomes-analyst  12 post(s), 1 account(s), metric=views
over=1  typical=10  under=1  (over >= 3.0x, under < 0.6x median)

OVER  v-11  11.23x  studio-notes  short-video  2026-11-13T19:45
      - views are 11.23x the account median (1,175)
      - engagement rate 13.67% is above the account median 7.11%
      - caption asks a question; question posts average 1.87x median (n=3)
      - caption has a direct call to action; CTA posts average 1.57x median (n=4)
      - short caption (39 chars vs 61 account median)
      - save rate 2.95% vs 0.78% account median

UNDER v-12  0.32x  studio-notes  short-video  2026-11-14T02:10
      - views are 0.32x the account median (1,175)
      - engagement rate 2.63% is below the account median 7.11%
      - caption has no question; question posts average 1.87x median (n=3)
      - caption has no call to action; CTA posts average 1.57x median (n=4)
      - long caption (151 chars vs 61 account median)
      - save rate 0.26% vs 0.78% account median
```

A second synthetic export shows a different account and format set:

```bash
outcomes-analyst examples/product-launch.csv --top 1
```

Its over-performer is a carousel checklist (`8.62x` the account median) with a
direct CTA, while the under-performer is a long text post published at night.
All three bundled examples are synthetic; see `examples/README.md`.

Machine-readable output with the same analysis:

```bash
outcomes-analyst examples/creator-week.csv --json
```

`--json` prints the same report as one JSON object with `summary`, `accounts`,
`overperformers`, `underperformers`, `thresholds`, `primary_metric`,
`row_count` and `skipped_rows`.

## How it works

- **CSV input.** Column names are normalized, so `Post ID`, `post-id` and
  `post_id` all work. Numeric fields may contain thousands commas. Blank lines
  and rows without the primary metric are counted in `skipped_rows`.
- **Account baseline.** For each account the median of the primary metric
  (`views`, else `reach`, else `impressions`) is the baseline. An account with
  fewer than `--min-sample` posts (default 3) falls back to the cohort median and
  reports `baseline_scope: "cohort"`.
- **Outlier multiple.** Each post is `value / baseline`. By default `>= 3.0x`
  is an over-performer and `< 0.6x` is an under-performer; everything else is
  typical. `--over` and `--under` change those thresholds.
- **Why.** Engagement rate is the sum of likes, comments, saves and shares over
  views. The reason list starts with the multiple and engagement-rate
  comparison, then cites caption features (question, call to action, number,
  length), format and posting-time bucket only when those features have at least
  two posts and a clear contrast with the account. Rate contrasts for saves,
  comments, shares and likes fill the rest.
- **Deterministic and dependency-free.** Standard-library Python only; no
  network calls and no model calls. The same CSV always gives the same report.

## Use it with AI agents

Run `outcomes-analyst <csv> --json` and hand the JSON to the agent. Exit code
`0` means the report was produced and printed. Exit code `64` means invalid
usage, an unreadable file, or a CSV with no numeric `views`, `reach` or
`impressions` column. The tool never returns a non-zero code just because a
post under-performed; the verdicts live in the JSON `summary`, `overperformers`
and `underperformers` arrays.

Hermes installation:

```bash
hermes skills install https://raw.githubusercontent.com/Ravishankerchaturvedi/outcomes-analyst/main/skills/outcomes-analyst/SKILL.md
```

Tell the agent to quote the numbers in each `reasons` entry, keep comparisons
inside the same account, and treat reasons as measured contrasts rather than
proof of cause. The `accounts` block exposes each baseline and whether it used
the account or cohort median.

## Limits

- The analysis is deterministic pattern-matching over the CSV, not causal
  inference. A caption feature that correlates with higher views may not cause
  them.
- Small samples are noisy. With fewer than three posts in an account the tool
  falls back to the cohort median, and with under two matching posts a feature
  contrast is not reported.
- The tool reads local CSV files only. It does not fetch metrics, follow links,
  call a model, or verify that the export is complete or correctly attributed.
- Captions are echoed in JSON output; review or redact them before sharing an
  output built from private data.
- The three bundled examples are synthetic and contain no client or contact
  data.

## About

Built by Ravi Shanker Chaturvedi at RAD Media, Mumbai. This comes from running post-performance reviews on exported analytics CSVs and wanting the over- and under-performers explained the same way every time; we build AI systems for growing businesses. Questions, bugs or a custom build: open an issue.
