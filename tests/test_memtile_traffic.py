import json
from pathlib import Path

import pytest

from xdna_prof import schema, traffic

SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas"


def _file(tmp_path: Path, samples: list[dict[int, int]], *, label="mt:DMA_S2MM_SEL0_FINISHED_BD count"):
    events = []
    for ts, tiles in samples:
        for tile, value in tiles.items():
            events.append({"name": label, "cat": "npu_counter", "ph": "C", "ts": ts,
                           "pid": tile, "args": {"value": value}})
    p = tmp_path / "mt_counters.json"
    p.write_text(json.dumps(events))
    return p


def test_memtile_amplification(tmp_path):
    p = _file(tmp_path, [
        (1.0, {i: (4601 if i < 4 else 4601) for i in range(8)}),
        (2.0, {i: (61937 if i % 2 == 0 else 61921) for i in range(8)}),
        (3.0, {i: (61937 if i % 2 == 0 else 61921) for i in range(8)}),
        (4.0, {i: 0 for i in range(8)}),
    ])
    rep = traffic.memtile(p, 9280, necessary_bytes=4_597_088_256)
    with (SCHEMAS / "xdna.memtile_traffic.v1.json").open() as f:
        assert schema.validate(rep, json.load(f)) == []
    assert [r["bds"] for r in rep["samples"]] == [36808, 495432, 495432]
    assert rep["summary"]["median_bds"] == 495432
    assert rep["summary"]["median_bytes"] == 495432 * 9280
    assert rep["summary"]["median_amplification"] == pytest.approx(1.000113, rel=1e-5)
    assert rep["warnings"] == []


def test_memtile_keeps_zero(tmp_path):
    p = _file(tmp_path, [(1.0, {0: 0}), (2.0, {0: 10})])
    rep = traffic.memtile(p, 100, skip_zero=False)
    assert [r["bds"] for r in rep["samples"]] == [0, 10]
    assert rep["summary"]["median_bds"] == 0


def test_memtile_rejects_bad_object(tmp_path):
    p = _file(tmp_path, [(1.0, {0: 1})])
    with pytest.raises(ValueError):
        traffic.memtile(p, 0)


def test_memtile_warns_on_multiple_labels(tmp_path):
    events = [
        {"name": "mt:DMA_S2MM_SEL0_FINISHED_BD count", "cat": "npu_counter", "ph": "C",
         "ts": 1.0, "pid": 1, "args": {"value": 10}},
        {"name": "mt:DMA_S2MM_SEL1_FINISHED_BD count", "cat": "npu_counter", "ph": "C",
         "ts": 1.0, "pid": 1, "args": {"value": 10}},
    ]
    p = tmp_path / "mt.json"
    p.write_text(json.dumps(events))
    rep = traffic.memtile(p, 100)
    assert rep["summary"]["median_bds"] == 20
    assert "W_MULTIPLE_COUNTERS" in [w["code"] for w in rep["warnings"]]
