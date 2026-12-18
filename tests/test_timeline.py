"""The upstream artlite.timeline reader: its JSON in, our contract out."""

import json
from pathlib import Path

from xdna_prof import schema
from xdna_pti import timeline, viz

SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "timeline" / "synthetic.json"


def test_reads_kinds_classes_and_summary():
    rep = timeline.analyze(FIXTURE)
    with (SCHEMAS / "xdna.timeline.v1.json").open() as f:
        assert schema.validate(rep, json.load(f)) == []
    assert rep["schema"] == "xdna.timeline/v1"
    assert [k["label"] for k in rep["kinds"]] == ["QwenOverlay", "DiT"]
    first = rep["kinds"][0]
    assert first["dispatches"] == 6 and first["samples"] == 5
    assert [c["class"] for c in first["classes"]] == ["QwenOverlay._phase(gdn_out)#0",
                                                     "QwenOverlay._phase(mlp)#1"]
    gdn = first["classes"][0]
    assert gdn["ms"] == 2.41 and gdn["issue_us"] == 101.0 and gdn["wait_us"] == 381.0
    assert gdn["ops_each"]["bd"] == 12.0
    assert gdn["site"].endswith("host.py:212")
    assert rep["summary"]["total_ms"] == 5.52
    assert rep["summary"]["classes"] == 2
    assert rep["summary"]["port_ms"] == 5.99


def test_warnings_name_the_reason():
    rep = timeline.analyze(FIXTURE)
    codes = [w["code"] for w in rep["warnings"]]
    assert "W_TIMELINE_DISCARDED" in codes          # (the DiT kind lost both dispatches)
    assert "W_TIMELINE_NO_SAMPLES" in codes
    assert "I_TIMELINE_SKIP" in codes               # (one warmup skipped)


def test_clock_drift_is_flagged(tmp_path):
    data = json.loads(FIXTURE.read_text())
    data["kinds"][0]["implied_mhz"] = 1500.0        # (a 17 % disagreement with the 1810 MHz clock)
    path = tmp_path / "timeline.json"
    path.write_text(json.dumps(data))
    rep = timeline.analyze(path)
    assert "W_TIMELINE_CLOCK" in [w["code"] for w in rep["warnings"]]


def test_missing_kinds_is_a_clear_error(tmp_path):
    path = tmp_path / "not_timeline.json"
    path.write_text(json.dumps({"runs": []}))
    try:
        timeline.analyze(path)
    except ValueError as exc:
        assert "artlite.timeline" in str(exc)
    else:
        raise AssertionError("a file without 'kinds' must be refused")


def test_viz_envelope_has_both_series():
    envelope = viz.timeline_classes(timeline.analyze(FIXTURE))
    assert envelope["kind"] == "bars"
    assert any("gdn_out" in c for c in envelope["payload"]["categories"])
    assert [s["name"] for s in envelope["payload"]["series"]] == ["segment time (ms)",
                                                                 "port time (ms)"]
