import json
from pathlib import Path

import pytest

from xdna_prof import schema
from xdna_pti import metrics

SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas"


def test_sections_load():
    for name in ("window", "stalls", "banks"):
        sec = metrics.load_section(name)
        assert sec["schema"] == "xdna.pti.section/v1"
        assert sec["pairs"]


def test_split_pair_modules():
    assert metrics.split_pair("33:34") == ("core", "33:34")
    assert metrics.split_pair("m:77:77") == ("mem", "77:77")
    with pytest.raises(ValueError):
        metrics.split_pair("zz:1:2")


def test_plan_overhead_and_budget():
    sec = metrics.load_section("stalls")
    p = metrics.plan(sec, tiles=32, sample_every=10, budget_us=200, host_tracks=False)
    assert p.reads_per_sample == 32 * 4
    assert p.per_sample_us == pytest.approx(2560.0)
    assert p.per_dispatch_us == pytest.approx(256.0)
    assert any(w["code"] == "W_OVER_BUDGET" for w in p.warnings)
    p2 = metrics.plan(sec, tiles=32, sample_every=13, host_tracks=False)
    assert p2.per_dispatch_us == pytest.approx(2560 / 13, rel=1e-6)


def test_plan_rejects_too_many_counters():
    sec = {"name": "bad", "pairs": ["1:2", "3:4", "5:6", "7:8", "9:10"], "cost_us_per_tile_pair": 20}
    with pytest.raises(ValueError):
        metrics.plan(sec, tiles=1, sample_every=1)


def test_host_track_pricing():
    sec = metrics.load_section("window")
    p = metrics.plan(sec, tiles=1, sample_every=1)
    assert p.per_sample_us == pytest.approx(40 + metrics.HOST_TRACK_US)
    p2 = metrics.plan(sec, tiles=1, sample_every=1, host_tracks=False)
    assert p2.per_sample_us == pytest.approx(40.0)


def test_env_roundtrip():
    sec = metrics.load_section("banks")
    env = metrics.env_for(sec, sample_every=5, out_dir="/tmp/x")
    assert env["ARTLITE_PROFILE_COUNTERS"] == "33:34,m:77:77,m:79:79"
    assert env["ARTLITE_PROFILE_SAMPLE_EVERY"] == "5"
    assert env["ARTLITE_PROFILE_HOST_TRACKS"] == "1"
    env2 = metrics.env_for(sec, sample_every=5, out_dir="/tmp/x", host_tracks=False)
    assert env2["ARTLITE_PROFILE_HOST_TRACKS"] == "0"


def test_parse_chrome(tmp_path):
    events = [
        {"name": "process_name", "ph": "M", "pid": 0, "args": {"name": "host"}},
        {"name": "process_name", "ph": "M", "pid": 1, "args": {"name": "tile(0,2)"}},
        {"name": "thread_name", "ph": "M", "pid": 1, "tid": 1,
         "args": {"name": "INSTR_EVENT_0->INSTR_EVENT_1 cycles"}},
        {"name": "thread_name", "ph": "M", "pid": 1, "tid": 2,
         "args": {"name": "LOCK_STALL cycles"}},
        {"name": "INSTR_EVENT_0->INSTR_EVENT_1 cycles", "cat": "npu_counter", "ph": "C",
         "ts": 10.0, "pid": 1, "tid": 1, "args": {"value": 1234}},
        {"name": "LOCK_STALL cycles", "cat": "npu_counter", "ph": "C",
         "ts": 10.0, "pid": 1, "tid": 2, "args": {"value": 18}},
        {"name": "dispatch wall us", "cat": "host", "ph": "C",
         "ts": 20.0, "pid": 0, "tid": 1, "args": {"value": 274.0}},
    ]
    p = tmp_path / "core_counters.json"
    p.write_text(json.dumps(events))
    parsed = metrics.parse_chrome(p)
    assert parsed["module"] == "core"
    assert parsed["samples"] == 1
    assert parsed["tiles"] == ["tile(0,2)"]
    assert len(parsed["counters"]) == 2
    assert parsed["counters"][0]["tile"] == [0, 2]
    assert parsed["host"][0]["value"] == 274.0


def test_report_validates(tmp_path):
    sec = metrics.load_section("window")
    p = metrics.plan(sec, tiles=4, sample_every=1)
    parsed = [{"path": "x", "module": "core", "tiles": ["tile(0,2)"],
               "counters": [{"tile": [0, 2], "module": "core", "counter": "w",
                             "ts_us": 1.0, "value": 10}], "host": [], "samples": 1}]
    rep = metrics.report(section=sec, plan_obj=p, command=["x"], returncode=0,
                         out_dir=tmp_path, parsed=parsed)
    with (SCHEMAS / "xdna.prof.v1.json").open() as f:
        sch = json.load(f)
    assert schema.validate(rep, sch) == []


def test_allowlist_refuses_unknown_event():
    sec = {"name": "bad", "pairs": ["m:999:999"], "cost_us_per_tile_pair": 20}
    with pytest.raises(ValueError, match="allowlist"):
        metrics.plan(sec, tiles=1, sample_every=1)


def test_clock_gated_warning(tmp_path):
    sec = metrics.load_section("window")
    p = metrics.plan(sec, tiles=1, sample_every=1)
    host = [{"name": "H clock MHz", "ts_us": 1.0, "value": 800.0}]
    parsed = [{"path": "x", "module": "core", "tiles": [], "counters": [],
               "host": host, "samples": 0}]
    rep = metrics.report(section=sec, plan_obj=p, command=["x"], returncode=0,
                         out_dir=tmp_path, parsed=parsed, extra_warnings=[])
    assert any(w["code"] == "W_CLOCK_GATED" for w in rep["warnings"])
