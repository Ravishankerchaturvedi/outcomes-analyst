from pathlib import Path

import pytest

from outcomes_analyst.core import (
    InputError,
    analyze,
    analyze_csv,
    parse_csv,
    parse_datetime,
    time_bucket,
)

SAMPLE = """post_id,account,platform,posted_at,format,views,likes,comments,saves,shares,reach,follower_delta,caption
p-1,alpha,feed,2026-11-01T09:00,image,100,12,1,2,1,140,1,A calm update about the week
p-2,alpha,feed,2026-11-02T10:00,image,100,11,1,2,1,135,0,Notes from the studio desk today
p-3,alpha,feed,2026-11-03T11:00,image,100,10,1,1,1,130,0,A short walk through the new setup
p-4,alpha,feed,2026-11-04T19:00,video,400,90,20,30,12,560,14,Save this?
p-5,alpha,feed,2026-11-05T20:00,video,200,40,9,14,6,280,5,What next? Comment below.
p-6,alpha,feed,2026-11-06T02:00,text,20,2,0,0,0,35,-3,A very long explanation of every setting in the older editing suite and all of the backup folders we used across the last several seasons of work
"""


def report_for(text=SAMPLE, **kwargs):
    rows, _ = parse_csv(text)
    return analyze(rows, **kwargs)


def test_over_and_under_classification():
    report = report_for()
    assert report["primary_metric"] == "views"
    assert report["summary"] == {"over": 1, "typical": 4, "under": 1}
    assert [p["post_id"] for p in report["overperformers"]] == ["p-4"]
    assert [p["post_id"] for p in report["underperformers"]] == ["p-6"]
    over = report["overperformers"][0]
    under = report["underperformers"][0]
    assert over["outlier_multiple"] == 4.0
    assert under["outlier_multiple"] == 0.2
    assert over["verdict"] == "over"
    assert under["verdict"] == "under"


def test_reasons_explain_features_with_evidence():
    report = report_for()
    over_reasons = " ".join(report["overperformers"][0]["reasons"])
    under_reasons = " ".join(report["underperformers"][0]["reasons"])
    assert "question" in over_reasons
    assert "call to action" in over_reasons
    assert "short caption" in over_reasons
    assert "no question" in under_reasons
    assert "no call to action" in under_reasons
    assert "long caption" in under_reasons
    assert all("median" in reason for reason in report["underperformers"][0]["reasons"])


def test_engagement_rate_and_follower_delta():
    report = report_for()
    by_id = {p["post_id"]: p for p in report["overperformers"] + report["underperformers"]}
    assert by_id["p-4"]["engagement_rate"] == round(100 * 152 / 400, 2)
    assert by_id["p-6"]["metrics"]["follower_delta"] == -3
    assert report["accounts"]["alpha"]["median_engagement_rate"] is not None


def test_accounts_use_their_own_median():
    text = """post_id,account,views,caption
a1,alpha,100,one
a2,alpha,100,two
a3,alpha,100,three
a4,alpha,300,four
b1,beta,1000,one
b2,beta,1000,two
b3,beta,1000,three
b4,beta,3000,four
"""
    report = report_for(text)
    assert report["accounts"]["alpha"]["median_views"] == 100
    assert report["accounts"]["beta"]["median_views"] == 1000
    assert {p["post_id"] for p in report["overperformers"]} == {"a4", "b4"}


def test_small_account_falls_back_to_cohort_median():
    text = """post_id,account,views
a1,alpha,100
a2,alpha,200
a3,alpha,300
b1,beta,400
b2,beta,1000
"""
    report = report_for(text, min_sample=3)
    assert report["accounts"]["alpha"]["baseline_scope"] == "account"
    assert report["accounts"]["beta"]["baseline_scope"] == "cohort"
    assert report["accounts"]["beta"]["median_views"] == 300


def test_reach_is_primary_when_views_missing():
    text = """post_id,account,posted_at,reach,likes,caption
r1,alpha,2026-11-01,100,4,one
r2,alpha,2026-11-02,100,4,two
r3,alpha,2026-11-03,600,30,three
"""
    report = report_for(text, min_sample=2)
    assert report["primary_metric"] == "reach"
    assert [p["post_id"] for p in report["overperformers"]] == ["r3"]


def test_thresholds_and_top_are_configurable():
    text = """post_id,account,views
p1,a,100
p2,a,100
p3,a,180
p4,a,300
"""
    report = report_for(text, over=2.0, under=1.1, top=1)
    assert report["thresholds"]["over"] == 2.0
    assert report["summary"]["over"] == 1
    assert len(report["overperformers"]) == 1
    assert [p["post_id"] for p in report["overperformers"]] == ["p4"]


def test_rows_without_primary_metric_are_skipped():
    text = """post_id,account,views
p1,a,100
p2,a,100
p3,a,
p4,a,300
"""
    report = report_for(text, min_sample=2)
    assert report["row_count"] == 3
    assert report["skipped_rows"] == 1


def test_zero_median_is_typical_not_crash():
    text = """post_id,account,views
p1,a,0
p2,a,0
p3,a,0
"""
    report = report_for(text)
    assert report["summary"] == {"over": 0, "typical": 3, "under": 0}
    assert all(p["outlier_multiple"] is None for p in report["overperformers"])


def test_parse_csv_handles_aliases_and_blank_lines():
    text = """Post ID,Account ID,Media Type,Views,Likes
id-1,acct,Carousel,"1,200",55
,,,,
id-2,acct,Image,900,40
"""
    rows, skipped = parse_csv(text)
    assert skipped == 1
    assert rows[0]["post_id"] == "id-1"
    assert rows[0]["account"] == "acct"
    assert rows[0]["format"] == "carousel"
    assert rows[0]["metrics"] == {"views": 1200, "likes": 55}


def test_invalid_input_raises_input_error(tmp_path):
    with pytest.raises(InputError):
        parse_csv("")
    no_metric, _ = parse_csv("post_id,likes\np1,4\n")
    with pytest.raises(InputError):
        analyze(no_metric)
    with pytest.raises(InputError):
        parse_csv("post_id,views\np1,abc\n")
    with pytest.raises(InputError):
        parse_csv("post_id,views\np1,-5\n")
    rows, _ = parse_csv("post_id,views\np1,5\n")
    with pytest.raises(InputError):
        analyze(rows, under=4.0, over=3.0)
    with pytest.raises(InputError):
        analyze_csv(tmp_path / "missing.csv")


def test_datetime_helpers():
    dt, has_time = parse_datetime("2026-11-04T19:30:00Z")
    assert has_time is True
    assert dt.hour == 19
    day, has_time_day = parse_datetime("2026-11-04")
    assert day is not None
    assert has_time_day is False
    assert parse_datetime("") == (None, False)
    assert time_bucket(8) == "morning"
    assert time_bucket(14) == "afternoon"
    assert time_bucket(20) == "evening"
    assert time_bucket(2) == "night"
    assert time_bucket(None) is None


def test_bundled_examples_have_over_and_under():
    examples = Path(__file__).resolve().parents[1] / "examples"
    files = sorted(examples.glob("*.csv"))
    assert len(files) == 3
    for path in files:
        report = analyze_csv(path)
        assert report["summary"]["over"] >= 1, path.name
        assert report["summary"]["under"] >= 1, path.name
        reasons = report["overperformers"][0]["reasons"]
        assert len(reasons) >= 2
