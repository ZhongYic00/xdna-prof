import json
from pathlib import Path

from xdna_prof import schema
from xdna_pti import trace, viz

SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas"


def _report():
    ev = [{"name": "process_name", "ph": "M", "pid": 1, "args": {"name": "core_trace for tile2,0"}}]
    for d in range(2):
        for i in range(2):
            base = d * 10000 + i * 400
            ev.append({"name": "INSTR_EVENT_0", "ph": "B", "pid": 1, "tid": 0, "ts": base, "args": {}})
            ev.append({"name": "INSTR_EVENT_1", "ph": "B", "pid": 1, "tid": 1, "ts": base + 333, "args": {}})
    parsed = trace.parse_events(ev)
    return trace.report([parsed], command=["x"], returncode=0, out_dir="/tmp/x", config={})


def test_timeline_has_one_track_per_dispatch():
    rep = _report()
    v = viz.trace_timeline(rep)
    assert len(v["payload"]["tracks"]) == 2
    assert all(len(t["intervals"]) == 2 for t in v["payload"]["tracks"])
    with (SCHEMAS / "xdna.viz.v1.json").open() as f:
        assert schema.validate(v, json.load(f)) == []


def test_flame_and_histogram():
    rep = _report()
    f = viz.trace_flame(rep)
    assert f["payload"]["root"]["children"][0]["name"] == "dispatch 0"
    h = viz.trace_histogram(rep)
    assert sum(b["count"] for b in h["payload"]["bins"]) == 4
