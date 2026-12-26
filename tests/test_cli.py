import json
from pathlib import Path

from outcomes_analyst.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_json_output_returns_zero(capsys):
    rc = main([str(EXAMPLES / "creator-week.csv"), "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["primary_metric"] == "views"
    assert out["summary"]["over"] == 1
    assert out["summary"]["under"] == 1
    assert out["overperformers"][0]["post_id"] == "v-11"
    assert "reasons" in out["overperformers"][0]


def test_text_output_returns_zero(capsys):
    rc = main([str(EXAMPLES / "product-launch.csv")])
    assert rc == 0
    out = capsys.readouterr().out
    assert "outcomes-analyst" in out
    assert "OVER" in out
    assert "UNDER" in out
    assert "launch-desk" in out


def test_missing_file_returns_64(capsys):
    rc = main([str(EXAMPLES / "__not_a_real_file__.csv"), "--json"])
    assert rc == 64
    assert "error:" in capsys.readouterr().err


def test_bad_usage_returns_64(capsys):
    assert main(["--not-a-flag"]) == 64
    assert "error:" in capsys.readouterr().err


def test_invalid_csv_returns_64(tmp_path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text("post_id,likes\np1,4\n", encoding="utf-8")
    rc = main([str(bad), "--json"])
    assert rc == 64
    assert "views" in capsys.readouterr().err


def test_all_examples_run_selected_top(capsys):
    for path in sorted(EXAMPLES.glob("*.csv")):
        rc = main([str(path), "--top", "1", "--json"])
        assert rc == 0
        out = json.loads(capsys.readouterr().out)
        assert len(out["overperformers"]) <= 1
        assert len(out["underperformers"]) <= 1
