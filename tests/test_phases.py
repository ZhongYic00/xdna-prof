import json
from pathlib import Path

from xdna_prof import schema
from xdna_pti import phases

SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas"


def _raw():
    return {
        "phases": {"h2d_ns": 1000.0, "submit_ns": 200.0, "wait_ns": 5000.0,
                   "d2h_ns": 50.0, "sync_lines_ns": 0.0},
        "counts": {"dispatches": 3, "h2d_calls": 2, "d2h_calls": 1,
                   "h2d_bytes": 4096, "d2h_bytes": 512},
        "dispatches": [{"index": 0, "submit_us": 90.0, "wait_us": 400.0, "dispatch_us": 490.0},
                       {"index": 1, "submit_us": 11.0, "wait_us": 100.0, "dispatch_us": 111.0},
                       {"index": 2, "submit_us": 12.0, "wait_us": 110.0, "dispatch_us": 122.0}],
        "accounted_us": 5.25,
    }


def test_report_schema_and_warmup():
    rep = phases.report(_raw(), command=["x"], returncode=0, warmup_dispatches=1)
    with (SCHEMAS / "xdna.phases.v1.json").open() as f:
        assert schema.validate(rep, json.load(f)) == []
    s = rep["summary"]
    assert s["dispatches"] == 3 and s["warmup_excluded"] == 1
    assert s["submit_us_mean"] == 11.5   # (11 + 12) / 2, warmup dropped
    assert s["wait_us_mean"] == 105.0
    assert rep["warnings"] == []


def test_missing_phases_warns():
    rep = phases.report(None, command=["x"], returncode=0)
    assert [w["code"] for w in rep["warnings"]] == ["W_NO_PHASES"]
    with (SCHEMAS / "xdna.phases.v1.json").open() as f:
        assert schema.validate(rep, json.load(f)) == []


def test_warmup_only_warns():
    raw = _raw()
    raw["dispatches"] = raw["dispatches"][:1]
    rep = phases.report(raw, command=["x"], returncode=0, warmup_dispatches=1)
    assert "W_WARMUP_ONLY" in [w["code"] for w in rep["warnings"]]
