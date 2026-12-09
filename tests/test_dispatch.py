import json
from pathlib import Path

from xdna_prof import schema
from xdna_pti import dispatch

SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas"


def _trace():
    return {"clock": {"hz": 1_810_000_000},
            "kernels": [{"dispatch": 0, "windows": 10, "tiles": ["0,0"],
                         "median_cycles": 1000, "total_cycles": 10000},
                        {"dispatch": 1, "windows": 20, "tiles": ["0,0", "0,1"],
                         "median_cycles": 999, "total_cycles": 19980}],
            "host": [{"dispatch": 0, "wall_ns": 2_000_000, "device_busy_ns": 1_900_000,
                      "host_tax_ns": 100_000},
                     {"dispatch": 1, "wall_ns": 200_000, "device_busy_ns": 90_000,
                      "host_tax_ns": 110_000}]}


def test_rows_join_host_and_windows():
    rep = dispatch.analyze(_trace())
    with (SCHEMAS / "xdna.dispatch.v1.json").open() as f:
        assert schema.validate(rep, json.load(f)) == []
    a, b = rep["dispatches"]
    assert (a["wall_us"], a["busy_us"], a["tax_us"]) == (2000.0, 1900.0, 100.0)
    assert (a["windows"], a["tiles"], a["median_cycles"]) == (10, 1, 1000.0)
    assert abs(a["window_us"] - 10000 / 1.81e9 * 1e6) < 1e-3
    assert b["tiles"] == 2
    assert rep["summary"]["median_windows"] == 15.0


def test_phases_report_wins_when_supplied():
    p = {"dispatches": [{"index": 0, "submit_us": 5.0, "wait_us": 120.0, "dispatch_us": 125.0},
                        {"index": 1, "submit_us": 6.0, "wait_us": 130.0, "dispatch_us": 136.0}]}
    rep = dispatch.analyze(_trace(), p)
    assert rep["dispatches"][0]["wall_us"] == 125.0
    assert rep["dispatches"][0]["lead_us"] == 5.0


def test_mismatch_warns():
    """A trace with more dispatches than the phase report is flagged, not silently joined."""
    t = _trace()
    t["kernels"].append({"dispatch": 7, "windows": 1, "tiles": ["0,0"], "median_cycles": 1,
                         "total_cycles": 1})
    p = {"dispatches": [{"index": 0, "submit_us": 1.0, "wait_us": 2.0, "dispatch_us": 3.0},
                        {"index": 1, "submit_us": 1.0, "wait_us": 2.0, "dispatch_us": 3.0}]}
    rep = dispatch.analyze(t, p)
    assert "W_DISPATCH_MISMATCH" in [w["code"] for w in rep["warnings"]]
