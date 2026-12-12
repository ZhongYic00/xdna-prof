import json

from xdna_pti import shim

DESIGN = """
    aie.route_endpoint @q35m_A0__prod__dma(%shim_noc_tile_0_0) DMA {channelIndex = 0 : i32, fifoName = "A0"}
    aie.route_endpoint @q35m_X0__prod__dma(%shim_noc_tile_0_0) DMA {channelIndex = 1 : i32, fifoName = "X0"}
    aie.route_endpoint @q35m_C0__cons__dma(%shim_noc_tile_0_0) DMA {channelIndex = 0 : i32, fifoName = "C0"}
    aie.route_endpoint @q35m_D0__cons__dma(%shim_noc_tile_0_0) DMA {channelIndex = 1 : i32, fifoName = "D0"}
    aie.route_endpoint @q35m_A0__prod__dma(%shim_noc_tile_1_0) DMA {channelIndex = 0 : i32, fifoName = "A0"}
    aie.objectfifo.dma_endpoint @q35m_A0__cons__dma(%mem_tile_0_1) fills @q35m_A0__cons__pool {fifoName = "A0"}
"""

COUNTERS = [
    {"name": "process_name", "ph": "M", "pid": 1, "args": {"name": "tile(0,0)"}},
    {"name": "sh:DMA_MM2S_0_FINISHED_BD->DMA_MM2S_0_FINISHED_BD count", "ph": "C", "pid": 1,
     "ts": 10.0, "args": {"value": 30}},
    {"name": "sh:DMA_MM2S_0_FINISHED_BD->DMA_MM2S_0_FINISHED_BD count", "ph": "C", "pid": 2,
     "ts": 10.0, "args": {"value": 30}},
    {"name": "sh:DMA_S2MM_0_FINISHED_BD->DMA_S2MM_0_FINISHED_BD count", "ph": "C", "pid": 1,
     "ts": 10.0, "args": {"value": 700}},
    {"name": "sh:DMA_MM2S_0_FINISHED_BD->DMA_MM2S_0_FINISHED_BD count", "ph": "C", "pid": 1,
     "ts": 20.0, "args": {"value": 30}},
    {"name": "sh:DMA_MM2S_0_FINISHED_BD->DMA_MM2S_0_FINISHED_BD count", "ph": "C", "pid": 2,
     "ts": 20.0, "args": {"value": 30}},
    {"name": "sh:DMA_S2MM_0_FINISHED_BD->DMA_S2MM_0_FINISHED_BD count", "ph": "C", "pid": 1,
     "ts": 20.0, "args": {"value": 700}},
]


def test_parse_streams_maps_channel_to_stream(tmp_path):
    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    rows = shim.parse_streams(design)
    mapping = {(r["direction"], r["channel"]): r["stream"] for r in rows if r["column"] == 0}
    assert mapping == {("MM2S", 0): "A", ("MM2S", 1): "X", ("S2MM", 0): "C", ("S2MM", 1): "D"}
    # (the memtile endpoint in the same file is not a shim channel)
    assert all(r["row"] == 0 for r in rows)


def test_analyze_sums_tiles_per_dispatch(tmp_path):
    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    counters = tmp_path / "x_sh_counters.json"
    counters.write_text(json.dumps(COUNTERS))
    report = shim.analyze(counters, design)
    assert report["schema"] == "xdna.shim/v1"
    by_channel = {(r["direction"], r["channel"]): r for r in report["channels"]}
    # two tiles at ts 10 and one at ts 20 -> the per-dispatch figures are the per-timestamp sums
    assert by_channel[("MM2S", 0)]["events"] == [60, 60]
    assert by_channel[("MM2S", 0)]["stream"] == "A"
    assert by_channel[("S2MM", 0)]["events"] == [700, 700]
    assert by_channel[("MM2S", 0)]["events_median"] == 60


def test_bd_bytes_add_the_assumption_caveat(tmp_path):
    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    counters = tmp_path / "x_sh_counters.json"
    counters.write_text(json.dumps(COUNTERS))
    report = shim.analyze(counters, design, bd_bytes={"A": 9280})
    row = next(r for r in report["channels"] if r["stream"] == "A")
    assert row["bytes_median"] == 60 * 9280
    assert "I_BD_BYTES" in [w["code"] for w in report["warnings"]]


def test_mirrored_channels_are_flagged_not_summed(tmp_path):
    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    counters = tmp_path / "x_sh_counters.json"
    counters.write_text(json.dumps([
        {"name": "sh:DMA_S2MM_0_FINISHED_BD->x count", "ph": "C", "ts": 1.0, "args": {"value": 5}},
        {"name": "sh:DMA_S2MM_1_FINISHED_BD->x count", "ph": "C", "ts": 1.0, "args": {"value": 5}},
    ]))
    report = shim.analyze(counters, design)
    assert "W_MIRRORED" in [w["code"] for w in report["warnings"]]


def test_calibrate_turns_completions_into_bytes(tmp_path):
    """With a measured byte total the completion size is measured, not assumed."""
    design = tmp_path / "design.mlir"
    design.write_text(DESIGN)
    counters = tmp_path / "x_sh_counters.json"
    counters.write_text(json.dumps(COUNTERS))
    report = shim.analyze(counters, design, calibrate={"A": 600_000})
    row = next(r for r in report["channels"] if r["stream"] == "A")
    assert row["calibrated_bytes_per_dispatch"] == 600_000
    assert row["calibrated_bytes_per_completion"] == 10_000.0
    assert "I_CALIBRATED" in [w["code"] for w in report["warnings"]]
