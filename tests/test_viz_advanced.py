import json
from pathlib import Path

from xdna_prof import schema
from xdna_pti import viz

SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas"


def _report():
    return {
        "clock": {"hz": 1_810_000_000},
        "slices": [{"dispatch": 0, "tile": [2, 0], "start_cycle": 100, "end_cycle": 433, "cycles": 333},
                   {"dispatch": 0, "tile": [2, 0], "start_cycle": 500, "end_cycle": 833, "cycles": 333}],
        "warnings": [{"code": "W_TRACE_TILE_LABELS", "detail": "packet ids"},
                     {"code": "I_CLOCK_ANCHOR", "detail": "anchored"}],
        "coverage": [{"dispatch": 0, "span_cycles": 1000, "windows": 0.7, "dma": 0.4,
                      "vector": 0.5, "mem_stall": 0.05, "lock_stall": 0.01,
                      "overlap_vector_dma": 0.2}],
        "activity": [{"run": 0, "0": {"span": [100, 900], "tracks": {}}}],
        "activity_tiles": [{"run": 0, "0": {"2,0": {"span": [100, 900], "tracks": {
            "dma": [[0.0, 100.0]], "vector": [[10.0, 50.0]], "mem_stall": [], "lock_stall": []}}}}],
        "host": [{"dispatch": 0, "submit_ns": 1000, "return_ns": 2000,
                  "device_start_ns": 1000, "device_end_ns": 1800, "windows": 2,
                  "wall_ns": 1000, "device_busy_ns": 400, "host_tax_ns": 600, "warmup": True}],
        "lanes": [{"run": 0, "dispatch": 0, "bin_cycles": 512, "span_cycles": 1000,
                   "x": [0, 512], "series": {"windows": [0.7, 0.6], "dma": [0.4, 0.3],
                                             "vector": [0.5, 0.4], "mem_stall": [0.0, 0.1],
                                             "lock_stall": [0.0, 0.0]}}],
    }


def _check(obj):
    with (SCHEMAS / "xdna.viz.v1.json").open() as f:
        assert schema.validate(obj, json.load(f)) == []


def test_hierarchy_depths():
    v = viz.hierarchy_timeline(_report())
    _check(v)
    depths = {t["depth"] for t in v["payload"]["tracks"]}
    assert 0 in depths and 1 in depths and 2 in depths
    rows = [t for t in v["payload"]["tracks"] if t["role"] == "row"]
    assert rows and all(t["parent"] for t in rows)


def test_diagnostics_table_lanes():
    rep = _report()
    d = viz.diagnostics(rep)
    _check(d)
    assert {i["severity"] for i in d["payload"]["items"]} == {"warn", "info"}

    t = viz.launches(rep)
    _check(t)
    assert len(t["payload"]["rows"]) == 1
    assert t["payload"]["rows"][0]["windows"] == 2

    l = viz.metric_lanes(rep)
    _check(l)
    assert l["payload"]["bin_cycles"] == 512
    assert len(l["payload"]["panels"]) == 1
    assert len(l["payload"]["panels"][0]["series"]["dma"]) == 2


def test_host_timeline():
    v = viz.host_device_timeline(_report())
    _check(v)
    labels = [t["label"] for t in v["payload"]["tracks"]]
    assert "host dispatch" in labels and "device windows" in labels
    assert v["payload"]["tracks"][0]["intervals"][0]["value"] == 1.0  # 1 us
    st = v["payload"]["host_stats"][0]
    assert st["busy_us"] == 0.4 and st["tax_us"] == 0.6 and st["warmup"] is True


def test_bandwidth_lanes_estimate():
    v = viz.bandwidth_lanes(_report(), bytes_per_call=2048, channels=1)
    _check(v)
    assert v["payload"]["peak_gbps"] == 14.48
    assert len(v["payload"]["panels"][0]["series"]["estimated_gbps"]) == 2


def test_bundle_table():
    sched = {"loops": [{"function": "_Zkm_gelu_tab", "ii": 2, "bundles": [
        {"index": 0, "stage": 0, "slots": {"lda": 1, "ldb": 0, "st": 0, "vec": 0, "mv": 0, "alu": 0, "lng": 0},
         "ports": {}, "instructions": ["vlda x3"], "nops": 0}]}]}
    v = viz.bundle_table(sched)
    _check(v)
    assert v["payload"]["loops"][0]["bundles"][0]["slots"]["lda"] == 1
