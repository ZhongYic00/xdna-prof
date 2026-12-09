import json
from pathlib import Path

from xdna_prof import schema
from xdna_pti import trace

SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas"


def _events(n_windows: int) -> list[dict]:
    ev = [
        {"name": "process_name", "ph": "M", "pid": 1,
         "args": {"name": "core_trace for tile(0,2)"}},
        {"name": "thread_name", "ph": "M", "pid": 1, "tid": 0, "args": {"name": "INSTR_EVENT_0"}},
        {"name": "thread_name", "ph": "M", "pid": 1, "tid": 1, "args": {"name": "INSTR_EVENT_1"}},
    ]
    for i in range(n_windows):
        ev.append({"name": "INSTR_EVENT_0", "ph": "B", "pid": 1, "tid": 0, "ts": 10 + i * 400, "args": {}})
        ev.append({"name": "INSTR_EVENT_1", "ph": "B", "pid": 1, "tid": 1, "ts": 343 + i * 400, "args": {}})
    return ev


def test_parse_two_windows():
    parsed = trace.parse_events(_events(2))
    assert parsed["tiles"] == [(1, (0, 2))]
    assert len(parsed["slices"]) == 2
    assert all(abs(s["cycles"] - 333) < 1e-6 for s in parsed["slices"])


def test_report_valid_and_summary():
    parsed = trace.parse_events(_events(2))
    rep = trace.report([parsed], command=["x"], returncode=0, out_dir="/tmp/x", config={})
    with (SCHEMAS / "xdna.trace.v1.json").open() as f:
        assert schema.validate(rep, json.load(f)) == []
    assert rep["summary"]["count"] == 2
    assert rep["summary"]["median"] == 333
    assert rep["tiles"][0]["windows"] == 2
    assert any(w["code"] == "W_CLOCK_UNANCHORED" for w in rep["warnings"])


def test_odd_window_warns_tail_loss():
    parsed = trace.parse_events(_events(1))
    rep = trace.report([parsed], command=["x"], returncode=0, out_dir="/tmp/x", config={})
    assert any(w["code"] == "W_TAIL_PARITY" for w in rep["warnings"])


def test_dispatch_split_on_gap():
    ev = _events(1)
    ev.append({"name": "INSTR_EVENT_0", "ph": "B", "pid": 1, "tid": 0, "ts": 6000, "args": {}})
    ev.append({"name": "INSTR_EVENT_1", "ph": "B", "pid": 1, "tid": 1, "ts": 6333, "args": {}})
    parsed = trace.parse_events(ev)
    assert [s["dispatch"] for s in parsed["slices"]] == [0, 1]


def test_perfetto_export():
    parsed = trace.parse_events(_events(2))
    rep = trace.report([parsed], command=["x"], returncode=0, out_dir="/tmp/x", config={})
    ev = trace.to_perfetto(rep)
    xs = [e for e in ev if e["ph"] == "X"]
    assert len(xs) == 2 and all(e["dur"] > 0 for e in xs)


def test_meta_anchor():
    ev = _events(1)
    ev.append({"name": "INSTR_EVENT_0", "ph": "B", "pid": 1, "tid": 0, "ts": 6000, "args": {}})
    ev.append({"name": "INSTR_EVENT_1", "ph": "B", "pid": 1, "tid": 1, "ts": 6333, "args": {}})
    parsed = trace.parse_events(ev)
    meta = {"clock_hz": 1_810_000_000.0,
            "runs": [{"seq": 0, "t0_ns": 1000, "t1_ns": 1000 + 333},
                     {"seq": 1, "t0_ns": 5000, "t1_ns": 5000 + 333}]}
    rep = trace.report([parsed], command=["x"], returncode=0, out_dir="/tmp/x",
                       config={}, meta=meta)
    assert rep["clock"]["confidence"] == "high"
    assert len(rep["clock"]["anchors"]) == 2
    assert rep["clock"]["anchors"][0]["t0_ns"] == 1000


def test_bo_header_fallback():
    ev = _events(2)
    ev.append({"name": "xdna_run_header", "ph": "M", "pid": -1,
               "args": {"seq": 0, "t0_ns": 1000, "t1_ns": 1700, "clock_hz": 1_810_000_000,
                        "trace_size": 4096}})
    parsed = trace.parse_events(ev)
    assert parsed["header"]["seq"] == 0
    rep = trace.report([parsed], command=["x"], returncode=0, out_dir="/tmp/x", config={})
    assert rep["clock"]["source"] == "tile_cycles+bo_header"
    assert rep["clock"]["confidence"] == "high"


def test_segment_by_windows_total():
    """Exact per-dispatch split when the run header carries parsed window totals."""
    ev = []
    for d in range(3):
        for i in range(2):
            base = d * 10000 + i * 400
            ev.append({"name": "INSTR_EVENT_0", "ph": "B", "pid": 1, "tid": 0, "ts": base, "args": {}})
            ev.append({"name": "INSTR_EVENT_1", "ph": "B", "pid": 1, "tid": 1, "ts": base + 333, "args": {}})
    parsed = trace.parse_events(ev)
    meta = {"clock_hz": 1_810_000_000.0,
            "runs": [{"seq": 0, "t0_ns": 0, "t1_ns": 1, "windows_total": None},
                     {"seq": 1, "t0_ns": 2, "t1_ns": 3, "windows_total": 2},
                     {"seq": 2, "t0_ns": 4, "t1_ns": 5, "windows_total": 4},
                     {"seq": 3, "t0_ns": 6, "t1_ns": 7, "windows_total": 6}]}
    rep = trace.report([parsed], command=["x"], returncode=0, out_dir="/tmp/x", config={}, meta=meta)
    assert rep["dispatch_source"] == "meta_windows_total"
    assert [k["windows"] for k in rep["kernels"]] == [2, 2, 2]
    assert "W_DISPATCH_GUESS" not in [w["code"] for w in rep["warnings"]]
