"""Analyze an exported post-metrics CSV for over- and under-performers.

The method follows one rule: raw counts are not evidence on their own. Each
post's primary count is compared with the median of the account that published
it (falling back to the whole cohort when the account has too few posts), and
the gap is explained with measurable caption, format, timing and engagement-rate
features that are contrasted with the same group.
"""

from __future__ import annotations

import csv
import io
import re
import statistics
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

METRIC_FIELDS = (
    "views",
    "likes",
    "comments",
    "saves",
    "shares",
    "reach",
    "impressions",
    "follower_delta",
)
ENGAGEMENT_FIELDS = ("likes", "comments", "saves", "shares")
RATE_FIELDS = ("saves", "comments", "shares", "likes")
PRIMARY_CANDIDATES = ("views", "reach", "impressions")

DEFAULT_OVER = 3.0
DEFAULT_UNDER = 0.6
DEFAULT_MIN_SAMPLE = 3
DEFAULT_TOP = 10
MIN_EVIDENCE = 2

HEADER_ALIASES = {
    "post_id": ("post_id", "id", "post"),
    "account": ("account", "account_id", "handle", "author"),
    "platform": ("platform", "network"),
    "posted_at": ("posted_at", "published_at", "date", "timestamp"),
    "format": ("format", "media_type", "type"),
    "caption": ("caption", "text", "title"),
    "url": ("url", "link"),
}

CTA_RE = re.compile(
    r"\b(comment|save|share|reply|follow|dm|subscribe|sign up|register|download|"
    r"link in bio|read more|book now|shop now|get started|try it)\b",
    re.IGNORECASE,
)
QUESTION_RE = re.compile(r"\?")
NUMBER_RE = re.compile(r"\d")
NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


class InputError(ValueError):
    """Raised when the CSV or the command line cannot be analyzed."""


def normalize_header(value: str) -> str:
    return NON_ALNUM_RE.sub("_", value.strip().lower()).strip("_")


def canonical_header(value: str) -> str:
    norm = normalize_header(value)
    for canonical, aliases in HEADER_ALIASES.items():
        if norm in aliases:
            return canonical
    return norm


def _parse_number(value: Any, field: str, row_no: int) -> int | float | None:
    if value is None:
        return None
    text = str(value).strip().replace(",", "")
    if text == "" or text.lower() in ("-", "na", "n/a", "none", "null"):
        return None
    try:
        number = float(text)
    except ValueError as exc:
        raise InputError(f"row {row_no}: {field} is not numeric: {value!r}") from exc
    if field in METRIC_FIELDS:
        if number < 0 and field != "follower_delta":
            raise InputError(f"row {row_no}: {field} must be >= 0 (got {number})")
        if number.is_integer():
            return int(number)
        return number
    return number


def parse_csv(text: str) -> tuple[list[dict[str, Any]], int]:
    """Parse CSV text into normalized post rows and a skipped-row count."""
    if not text.strip():
        raise InputError("CSV is empty")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise InputError("CSV has no header row")
    canonical_fields = [canonical_header(name) for name in reader.fieldnames]
    known = set(canonical_fields)
    rows: list[dict[str, Any]] = []
    skipped = 0
    for index, raw in enumerate(reader, start=2):
        if raw is None:
            continue
        values = {
            canonical_fields[i]: raw.get(original)
            for i, original in enumerate(reader.fieldnames)
        }
        if all((v is None or str(v).strip() == "") for v in values.values()):
            skipped += 1
            continue
        metrics: dict[str, int | float] = {}
        for field in METRIC_FIELDS:
            if field not in known:
                continue
            number = _parse_number(values.get(field), field, index)
            if number is not None:
                metrics[field] = number
        post_id = str(values.get("post_id") or "").strip() or f"row-{index}"
        account = str(values.get("account") or "").strip() or "default"
        platform = str(values.get("platform") or "").strip() or "unknown"
        posted_at = str(values.get("posted_at") or "").strip()
        post_format = str(values.get("format") or "").strip().lower()
        caption_raw = values.get("caption")
        caption = None if caption_raw is None else str(caption_raw)
        row = {
            "post_id": post_id,
            "account": account,
            "platform": platform,
            "posted_at": posted_at,
            "format": post_format,
            "caption": caption,
            "url": str(values.get("url") or "").strip(),
            "metrics": metrics,
        }
        rows.append(row)
    if not rows:
        raise InputError("CSV has no data rows")
    return rows, skipped


def parse_datetime(value: str) -> tuple[datetime | None, bool]:
    """Return (datetime, has_time). Date-only values have has_time False."""
    text = (value or "").strip()
    if not text:
        return None, False
    has_time = "T" in text or " " in text
    normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
    formats = (
        None,
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%d/%m/%Y",
    )
    for fmt in formats:
        try:
            dt = datetime.fromisoformat(normalized) if fmt is None else datetime.strptime(text, fmt)
            return dt, has_time
        except ValueError:
            continue
    return None, False


def time_bucket(hour: int | None) -> str | None:
    if hour is None:
        return None
    if 6 <= hour <= 11:
        return "morning"
    if 12 <= hour <= 16:
        return "afternoon"
    if 17 <= hour <= 21:
        return "evening"
    return "night"


def extract_features(post: Mapping[str, Any]) -> dict[str, Any]:
    caption = post.get("caption")
    text = caption or ""
    stripped = text.strip()
    dt, has_time = parse_datetime(post.get("posted_at") or "")
    hour = dt.hour if (dt is not None and has_time) else None
    weekday = dt.strftime("%A") if dt is not None else None
    return {
        "caption_chars": len(text) if caption is not None else None,
        "has_caption": bool(stripped),
        "has_question": "?" in text,
        "has_cta": bool(CTA_RE.search(text)),
        "has_number": bool(NUMBER_RE.search(text)),
        "format": post.get("format") or None,
        "hour": hour,
        "time_bucket": time_bucket(hour),
        "weekday": weekday,
        "is_weekend": weekday in ("Saturday", "Sunday") if weekday else None,
    }


def engagement_rate(post: Mapping[str, Any]) -> float | None:
    metrics = post["metrics"]
    views = metrics.get("views")
    if not views or views <= 0:
        return None
    if not any(metrics.get(field) is not None for field in ENGAGEMENT_FIELDS):
        return None
    total = sum(metrics.get(field) or 0 for field in ENGAGEMENT_FIELDS)
    return round(100.0 * total / views, 2)


def _median(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def _group_evidence(
    posts: list[dict[str, Any]],
    getter,
) -> dict[str, tuple[float, int]]:
    buckets: dict[str, list[float]] = {}
    for post in posts:
        key = getter(post)
        if key is None or key == "" or key is False:
            continue
        multiple = post.get("_multiple")
        if multiple is None:
            continue
        buckets.setdefault(str(key), []).append(float(multiple))
    out: dict[str, tuple[float, int]] = {}
    for key, values in buckets.items():
        out[key] = (round(float(statistics.median(values)), 2), len(values))
    return out


def _fmt_number(value: float | int | None) -> str:
    if value is None:
        return "-"
    if float(value).is_integer():
        return f"{int(value):,}"
    return f"{value:,.1f}"


def build_reasons(post: dict[str, Any], context: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    features = post["features"]
    verdict = post["verdict"]
    primary = context["primary"]
    multiple = post["_multiple"]
    baseline = post["_baseline"]
    scope = post["_scope"]
    if multiple is not None and baseline:
        reasons.append(
            f"{primary} are {multiple:.2f}x the {scope} median ({_fmt_number(baseline)})"
        )

    er = post["engagement_rate"]
    median_er = context["median_er"]
    if er is not None and median_er:
        ratio = er / median_er
        if (verdict == "over" and ratio >= 1.2) or (verdict == "under" and ratio <= 0.8):
            side = "above" if ratio >= 1 else "below"
            reasons.append(
                f"engagement rate {er:.2f}% is {side} the account median {median_er:.2f}%"
            )

    metrics = post["metrics"]
    views = metrics.get("views")
    rate_reasons: list[str] = []
    for field in RATE_FIELDS:
        value = metrics.get(field)
        median_rate = context["median_rates"].get(field)
        if value is None or not views or views <= 0 or not median_rate:
            continue
        rate = 100.0 * value / views
        ratio = rate / median_rate
        label = field[:-1] if field.endswith("s") else field
        if verdict == "over" and ratio >= 1.5:
            rate_reasons.append(
                f"{label} rate {rate:.2f}% vs {median_rate:.2f}% account median"
            )
        elif verdict == "under" and ratio <= 0.5:
            rate_reasons.append(
                f"{label} rate {rate:.2f}% vs {median_rate:.2f}% account median"
            )

    feature_reasons: list[str] = []

    def evidence_for(group: str, key: str) -> tuple[float, int] | None:
        evidence = context["evidence"].get(group, {})
        return evidence.get(str(key))

    if verdict == "over" and features["has_question"]:
        item = evidence_for("question", True)
        if item and item[1] >= MIN_EVIDENCE and item[0] >= 1.25:
            feature_reasons.append(
                f"caption asks a question; question posts average "
                f"{item[0]:.2f}x median (n={item[1]})"
            )
    if verdict == "under" and not features["has_question"]:
        item = evidence_for("question", True)
        if item and item[1] >= MIN_EVIDENCE and item[0] >= 1.25:
            feature_reasons.append(
                f"caption has no question; question posts average "
                f"{item[0]:.2f}x median (n={item[1]})"
            )

    if verdict == "over" and features["has_cta"]:
        item = evidence_for("cta", True)
        if item and item[1] >= MIN_EVIDENCE and item[0] >= 1.25:
            feature_reasons.append(
                f"caption has a direct call to action; CTA posts average "
                f"{item[0]:.2f}x median (n={item[1]})"
            )
    if verdict == "under" and not features["has_cta"]:
        item = evidence_for("cta", True)
        if item and item[1] >= MIN_EVIDENCE and item[0] >= 1.25:
            feature_reasons.append(
                f"caption has no call to action; CTA posts average "
                f"{item[0]:.2f}x median (n={item[1]})"
            )

    if verdict == "over" and features["has_number"]:
        item = evidence_for("number", True)
        if item and item[1] >= MIN_EVIDENCE and item[0] >= 1.25:
            feature_reasons.append(
                f"caption includes a number; numbered posts average "
                f"{item[0]:.2f}x median (n={item[1]})"
            )

    median_chars = context["median_caption_chars"]
    chars = features["caption_chars"]
    if median_chars:
        if verdict == "over" and chars is not None and 0 < chars < 0.8 * median_chars:
            feature_reasons.append(
                f"short caption ({chars} chars vs {median_chars:.0f} account median)"
            )
        elif verdict == "under" and chars is not None and chars > 1.5 * median_chars:
            feature_reasons.append(
                f"long caption ({chars} chars vs {median_chars:.0f} account median)"
            )
        elif verdict == "under" and chars == 0:
            feature_reasons.append(
                f"caption is empty; account median is {median_chars:.0f} chars"
            )

    fmt = features["format"]
    if fmt:
        item = evidence_for("format", fmt)
        if item and item[1] >= MIN_EVIDENCE:
            if verdict == "over" and item[0] >= 1.25:
                feature_reasons.append(
                    f"{fmt} posts average {item[0]:.2f}x median (n={item[1]})"
                )
            elif verdict == "under" and item[0] < 0.75:
                feature_reasons.append(
                    f"{fmt} posts average only {item[0]:.2f}x median (n={item[1]})"
                )

    bucket = features["time_bucket"]
    if bucket:
        item = evidence_for("time_bucket", bucket)
        if item and item[1] >= MIN_EVIDENCE:
            if verdict == "over" and item[0] >= 1.25:
                feature_reasons.append(
                    f"{bucket} posts average {item[0]:.2f}x median (n={item[1]})"
                )
            elif verdict == "under" and item[0] < 0.75:
                feature_reasons.append(
                    f"{bucket} posts average only {item[0]:.2f}x median (n={item[1]})"
                )

    if feature_reasons:
        take = feature_reasons[: max(1, 6 - len(reasons) - 1)]
        reasons.extend(take)
    reasons.extend(rate_reasons[: max(0, 6 - len(reasons))])

    if len(reasons) < 2:
        if verdict == "over":
            reasons.append(
                "no single caption or timing feature separates it; the lift is broad"
            )
        else:
            reasons.append(
                "no single caption or timing feature explains it; it sits below the "
                "account median on reach"
            )
    return reasons[:6]


def analyze(
    rows: list[dict[str, Any]],
    *,
    over: float = DEFAULT_OVER,
    under: float = DEFAULT_UNDER,
    min_sample: int = DEFAULT_MIN_SAMPLE,
    top: int = DEFAULT_TOP,
) -> dict[str, Any]:
    if over <= 0:
        raise InputError("--over must be > 0")
    if under <= 0 or under >= over:
        raise InputError("--under must be > 0 and below --over")
    if min_sample < 1:
        raise InputError("--min-sample must be >= 1")
    if top < 1:
        raise InputError("--top must be >= 1")

    primary = next(
        (
            candidate
            for candidate in PRIMARY_CANDIDATES
            if any(row["metrics"].get(candidate) is not None for row in rows)
        ),
        None,
    )
    if primary is None:
        raise InputError(
            "CSV needs at least one of views, reach or impressions with numeric values"
        )

    usable = [row for row in rows if row["metrics"].get(primary) is not None]
    if not usable:
        raise InputError(f"no rows with a usable {primary} value")
    skipped = len(rows) - len(usable)

    for row in usable:
        row["_value"] = row["metrics"][primary]
        row["features"] = extract_features(row)
        row["engagement_rate"] = engagement_rate(row)

    accounts: dict[str, list[dict[str, Any]]] = {}
    for row in usable:
        accounts.setdefault(row["account"], []).append(row)
    all_values = [float(row["_value"]) for row in usable]
    cohort_median = float(statistics.median(all_values))

    account_info: dict[str, dict[str, Any]] = {}
    contexts: dict[str, dict[str, Any]] = {}
    for account, group in sorted(accounts.items()):
        values = [float(row["_value"]) for row in group]
        if len(group) >= min_sample:
            baseline = float(statistics.median(values))
            scope = "account"
        else:
            baseline = cohort_median
            scope = "cohort"
        for row in group:
            row["_baseline"] = baseline
            row["_scope"] = scope
            if baseline > 0:
                ratio = float(row["_value"]) / baseline
                row["_multiple"] = ratio
                if ratio >= over:
                    row["verdict"] = "over"
                elif ratio < under:
                    row["verdict"] = "under"
                else:
                    row["verdict"] = "typical"
            else:
                row["_multiple"] = None
                row["verdict"] = "typical"
        median_er = _median(
            [row["engagement_rate"] for row in group if row["engagement_rate"] is not None]
        )
        median_rates: dict[str, float | None] = {}
        for field in RATE_FIELDS:
            rates = []
            for row in group:
                views = row["metrics"].get("views")
                value = row["metrics"].get(field)
                if views and views > 0 and value is not None:
                    rates.append(100.0 * value / views)
            median_rates[field] = _median(rates)
        caption_lengths = [
            row["features"]["caption_chars"]
            for row in group
            if row["features"]["caption_chars"] is not None
            and row["features"]["has_caption"]
        ]
        evidence = {
            "question": _group_evidence(group, lambda r: r["features"]["has_question"]),
            "cta": _group_evidence(group, lambda r: r["features"]["has_cta"]),
            "number": _group_evidence(group, lambda r: r["features"]["has_number"]),
            "format": _group_evidence(group, lambda r: r["features"]["format"]),
            "time_bucket": _group_evidence(
                group, lambda r: r["features"]["time_bucket"]
            ),
        }
        account_info[account] = {
            "posts": len(group),
            f"median_{primary}": baseline,
            "baseline_scope": scope,
            "median_engagement_rate": round(median_er, 2) if median_er is not None else None,
        }
        contexts[account] = {
            "primary": primary,
            "median_er": median_er,
            "median_rates": median_rates,
            "median_caption_chars": _median([float(v) for v in caption_lengths]),
            "evidence": evidence,
            "over": over,
            "under": under,
        }

    public_posts: list[dict[str, Any]] = []
    for row in usable:
        ctx = contexts[row["account"]]
        reasons = build_reasons(row, ctx)
        multiple = row["_multiple"]
        public_posts.append(
            {
                "post_id": row["post_id"],
                "account": row["account"],
                "platform": row["platform"],
                "posted_at": row["posted_at"],
                "format": row["format"] or None,
                "caption": row["caption"],
                "metrics": row["metrics"],
                "engagement_rate": row["engagement_rate"],
                "outlier_multiple": round(multiple, 2) if multiple is not None else None,
                "verdict": row["verdict"],
                "reasons": reasons,
                "features": row["features"],
            }
        )

    over_posts = sorted(
        (p for p in public_posts if p["verdict"] == "over"),
        key=lambda p: (-(p["outlier_multiple"] or 0.0), p["post_id"]),
    )
    under_posts = sorted(
        (p for p in public_posts if p["verdict"] == "under"),
        key=lambda p: ((p["outlier_multiple"] or 0.0), p["post_id"]),
    )
    typical_count = sum(1 for p in public_posts if p["verdict"] == "typical")
    return {
        "primary_metric": primary,
        "row_count": len(public_posts),
        "skipped_rows": skipped,
        "thresholds": {
            "over": over,
            "under": under,
            "min_sample": min_sample,
        },
        "accounts": account_info,
        "summary": {
            "over": len(over_posts),
            "typical": typical_count,
            "under": len(under_posts),
        },
        "overperformers": over_posts[:top],
        "underperformers": under_posts[:top],
    }


def analyze_csv(
    path: str | Path,
    *,
    over: float = DEFAULT_OVER,
    under: float = DEFAULT_UNDER,
    min_sample: int = DEFAULT_MIN_SAMPLE,
    top: int = DEFAULT_TOP,
) -> dict[str, Any]:
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    rows, _ = parse_csv(text)
    return analyze(rows, over=over, under=under, min_sample=min_sample, top=top)


def format_text(report: Mapping[str, Any]) -> str:
    s = report["summary"]
    thresholds = report["thresholds"]
    lines = [
        f"outcomes-analyst  {report['row_count']} post(s), "
        f"{len(report['accounts'])} account(s), metric={report['primary_metric']}",
        f"over={s['over']}  typical={s['typical']}  under={s['under']}  "
        f"(over >= {thresholds['over']}x, under < {thresholds['under']}x median)",
    ]
    for label, key in (("OVER", "overperformers"), ("UNDER", "underperformers")):
        for post in report[key]:
            multiple = post["outlier_multiple"]
            multiple_text = f"{multiple:.2f}x" if multiple is not None else "n/a"
            lines.append("")
            lines.append(
                f"{label:5} {post['post_id']}  {multiple_text}  "
                f"{post['account']}  {post['platform']}  {post['posted_at'] or '-'}"
            )
            for reason in post["reasons"]:
                lines.append(f"      - {reason}")
    return "\n".join(lines)
