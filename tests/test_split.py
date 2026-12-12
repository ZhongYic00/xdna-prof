"""The traffic table: shim split joined with memtile bytes."""

import json
from pathlib import Path

from xdna_pti import split

DESIGN = """
    aie.route_endpoint @pfx_A0__prod__dma(%shim_noc_tile_0_0) DMA {channelIndex = 0 : i32, fifoName = "A0"}
    aie.route_endpoint @pfx_X0__prod__dma(%shim_noc_tile_0_0) DMA {channelIndex = 1 : i32, fifoName = "X0"}
    aie.route_endpoint @pfx_C0__cons__dma(%shim_noc_tile_0_0) DMA {channelIndex = 0 : i32, fifoName = "C0"}
    aie.route_endpoint @pfx_D0__cons__dma(%shim_noc_tile_0_0) DMA {channelIndex = 1 : i32, fifoName = "D0"}
    aie.objectfifo.pool @pfx_A0__cons__pool(%mem_tile_0_1) {depth = 4 : i32} : memref<9280xui8> {
      aie.objectfifo.segment @s0 {offset = 0 : i32, size = 9280 : i32}
    }
    aie.objectfifo.pool @pfx_X0__cons__pool(%mem_tile_0_1) {depth = 2 : i32} : memref<4352xui8> {
      aie.objectfifo.segment @s0 {offset = 0 : i32, size = 4352 : i32}
    }
    aie.objectfifo.pool @pfx_C0__pool(%tile_0_4) {depth = 2 : i32} : memref<64xbf16> {
      aie.objectfifo.segment @s0 {offset = 0 : i32, size = 128 : i32}
    }
    aie.objectfifo.pool @pfx_D0__pool(%tile_0_2) {depth = 2 : i32} : memref<2048xbf16> {
      aie.objectfifo.segment @s0 {offset = 0 : i32, size = 4096 : i32}
    }
"""


def _write(tmp_path, name, events):
    path = tmp_path / name
    path.write_text(json.dumps(events))
    return path


def _shim(tmp_path):
    return _write(tmp_path, "x_sh_counters.json", [
        {"name": "sh:DMA_MM2S_0_FINISHED_BD->x count", "ph": "C", "ts": 1.0, "args": {"value": 3}},
        {"name": "sh:DMA_MM2S_1_FINISHED_BD->x count", "ph": "C", "ts": 1.0, "args": {"value": 5}},
        {"name": "sh:DMA_S2MM_0_FINISHED_BD->x count", "ph": "C", "ts": 1.0, "args": {"value": 10}},
        {"name": "sh:DMA_MM2S_0_FINISHED_BD->x count", "ph": "C", "ts": 2.0, "args": {"value": 3}},
        {"name": "sh:DMA_MM2S_1_FINISHED_BD->x count", "ph": "C", "ts": 2.0, "args": {"value": 5}},
        {"name": "sh:DMA_S2MM_0_FINISHED_BD->x count", "ph": "C", "ts": 2.0, "args": {"value": 10}},
        {"name": "sh:DMA_S2MM_1_FINISHED_BD->x count", "ph": "C", "ts": 2.0, "args": {"value": 7}},
    ])


def _memtile(tmp_path, sel0=100, sel1=100):
    return _write(tmp_path, "x_mt_counters.json", [
        {"name": "mt:DMA_S2MM_SEL0_FINISHED_BD->x count", "ph": "C", "ts": 1.0, "args": {"value": sel0}},
        {"name": "mt:DMA_S2MM_SEL1_FINISHED_BD->x count", "ph": "C", "ts": 1.0, "args": {"value": sel1}},
    ])


def test_table_joins_both_counters(tmp_path):
    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    report = split.analyze([_shim(tmp_path)], design, memtile_counters=_memtile(tmp_path),
                           memtile_stream="A", necessary={"A": 928_000})
    assert report["schema"] == "xdna.split/v1"
    rows = {(r["direction"], r["channel"]): r for r in report["streams"]}
    # A: the memtile counts are per object -> bytes; 3 shim tasks are not
    assert rows[("MM2S", 0)]["stream"] == "A"
    assert rows[("MM2S", 0)]["granularity"] == "task"
    assert rows[("MM2S", 0)]["memtile_bds"] == [100]
    assert rows[("MM2S", 0)]["bytes_median"] == 100 * 9280
    assert rows[("MM2S", 0)]["amplification"] == round(100 * 9280 / 928_000, 4)
    # C: object-granular on the shim side
    assert rows[("S2MM", 0)]["bytes_median"] == 10 * 128
    assert rows[("S2MM", 0)]["source"] == "measured"
    # X: no bytes, and the report says why
    assert rows[("MM2S", 1)]["bytes_median"] is None
    assert "I_GRANULARITY" in [w["code"] for w in report["warnings"]]


def test_two_input_streams_and_no_attribution_warns(tmp_path):
    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    report = split.analyze([_shim(tmp_path)], design, memtile_counters=_memtile(tmp_path))
    assert "W_INPUT_SPLIT" in [w["code"] for w in report["warnings"]]
    assert all(r["source"] != "measured (memtile)" for r in report["streams"])


def test_mirrored_memtile_channels_warn(tmp_path):
    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    report = split.analyze([_shim(tmp_path)], design, memtile_counters=_memtile(tmp_path),
                           memtile_stream="A")
    assert "W_MIRRORED" in [w["code"] for w in report["warnings"]]


def test_wrapped_memtile_sample_is_dropped(tmp_path):
    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    mt = _write(tmp_path, "x_mt_counters.json", [
        {"name": "mt:DMA_S2MM_SEL0_FINISHED_BD->x count", "ph": "C", "ts": 1.0,
         "args": {"value": (1 << 33)}},
    ])
    report = split.analyze([_shim(tmp_path)], design, memtile_counters=mt, memtile_stream="A")
    assert "W_COUNTER_WRAP" in [w["code"] for w in report["warnings"]]
    assert all(r.get("memtile_bds") in (None, []) for r in report["streams"])


def test_duplicate_channels_keep_the_first(tmp_path):
    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    report = split.analyze([_shim(tmp_path), _shim(tmp_path)], design)
    assert "W_DUPLICATE_CHANNEL" in [w["code"] for w in report["warnings"]]
    assert len({(r["direction"], r["channel"]) for r in report["streams"]}) == len(report["streams"])


def test_viz_bars_envelope(tmp_path):
    """The table also has a chart form for the dashboard."""
    from xdna_pti import viz

    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    report = split.analyze([_shim(tmp_path)], design, memtile_counters=_memtile(tmp_path),
                           memtile_stream="A")
    envelope = viz.split_bars(report)
    assert envelope["schema"] == "xdna.viz/v1"
    assert envelope["kind"] == "bars"
    assert any("MM2S:0" in c for c in envelope["payload"]["categories"])
    assert len(envelope["payload"]["series"]) == 2


def test_discover_sources_reads_the_manifest(tmp_path):
    """A --run leaves its counters and a manifest that names the design."""
    from xdna_pti import cli

    (tmp_path / "x_sh_counters.json").write_text("[]")
    (tmp_path / "y_mt_counters.json").write_text("[]")
    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    (tmp_path / "adapter_sources.json").write_text(json.dumps(
        {"schema": "xdna.adapter_sources/v1", "programs": [{"work_dir": str(tmp_path),
                                                            "design": str(design)}]}))
    shim_files, memtile, found = cli._discover_sources(tmp_path)
    assert [p.name for p in shim_files] == ["x_sh_counters.json"]
    assert memtile is not None and memtile.name == "y_mt_counters.json"
    assert found == design


FIXTURES = Path(__file__).resolve().parent / "fixtures" / "traffic"


def test_reproduces_a_recorded_run():
    """The 0.6B fixture is a recorded run: the table must reproduce its bytes exactly.

    Shim counters (S2MM 0/1) plus memtile counters from one build; the input side comes from
    the memtile (per object), the output side from the shim's object counter.  This is the
    regression that the warmup/median bug and the object-size parsing broke before.
    """
    report = split.analyze([FIXTURES / "0.6b_sh_counters.json"],
                           FIXTURES / "0.6b_design.mlir",
                           memtile_counters=FIXTURES / "0.6b_mt_counters.json",
                           memtile_stream="A", necessary={"A": 330_000_000},
                           skip_first=1)
    rows = {r["stream"]: r for r in report["streams"]}
    assert rows["A"]["bytes_median"] == 341_032_960
    assert rows["A"]["amplification"] == 1.0334
    assert rows["A"]["source"] == "measured (memtile)"
    assert rows["C"]["bytes_median"] == 345_088
    assert rows["C"]["granularity"] == "object"
    assert rows["D"]["bytes_median"] == 114_688   # (KV cache: 896 objects x 128 B)
    assert "W_PROGRAM_MISMATCH" not in [w["code"] for w in report["warnings"]]
