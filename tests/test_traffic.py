import json
from pathlib import Path

from xdna_prof import schema, traffic

SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas"

MLIR = """
module {
  aie.device(npu2) {
    aie.runtime_sequence(%arg0: memref<1024xbf16>) {
      %0 = aiex.dma_configure_task_for @in0 {
        aie.dma_bd(%arg0 : memref<1024xbf16> offset = 0 len = 1024) aie.end
      }
      %1 = aiex.dma_configure_task_for @out0 {
        aie.dma_bd(%arg0 : memref<1024xbf16> offset = 0 len = 1024) aie.end
      }
    }
  }
}
"""


def _counters(tmp: Path, s2mm: int, mm2s: int) -> Path:
    events = [
        {"name": "process_name", "ph": "M", "pid": 1, "args": {"name": "tile(0,0)"}},
        {"name": "sh:DMA_S2MM_0_FINISHED_BD->DMA_S2MM_0_FINISHED_BD count",
         "ph": "C", "pid": 1, "args": {"value": s2mm}},
        {"name": "sh:DMA_MM2S_0_FINISHED_BD->DMA_MM2S_0_FINISHED_BD count",
         "ph": "C", "pid": 1, "args": {"value": mm2s}},
    ]
    p = tmp / "x_sh_counters.json"
    p.write_text(json.dumps(events))
    return p


def test_amplification_one_for_matching_traffic(tmp_path):
    m = tmp_path / "design.mlir"
    m.write_text(MLIR)
    c = _counters(tmp_path, 1, 1)
    rep = traffic.analyze(m, c, dispatches=1)
    with (SCHEMAS / "xdna.traffic.v1.json").open() as fh:
        assert schema.validate(rep, json.load(fh)) == []
    assert rep["source"]["design_bds"] == 2
    assert rep["total_moved_bytes"] == 2 * 1024 * 2      # 1024 bf16 elements each way
    assert rep["amplification"] == 1.0


def test_amplification_above_one_when_reread(tmp_path):
    m = tmp_path / "design.mlir"
    m.write_text(MLIR)
    c = _counters(tmp_path, 3, 1)                        # the input stream moved 3x
    rep = traffic.analyze(m, c, dispatches=1)
    assert rep["amplification"] == 2.0
    assert "W_AMPLIFIED" in [w["code"] for w in rep["warnings"]]


def test_necessary_bytes_basis(tmp_path):
    m = tmp_path / "design.mlir"
    m.write_text(MLIR)
    c = _counters(tmp_path, 1, 1)
    rep = traffic.analyze(m, c, necessary_bytes=2048)
    assert rep["amplification_basis"] == "necessary bytes"
    assert rep["amplification"] == 2.0


def test_explicit_per_dispatch_count(tmp_path):
    """A measured BD count and one object size give the direct amplification figure."""
    m = tmp_path / "design.mlir"
    m.write_text(MLIR)
    c = _counters(tmp_path, 1, 1)
    rep = traffic.analyze(m, c, bds_per_dispatch=1000, object_bytes=1024,
                          necessary_bytes=1_000_000)
    assert rep["total_moved_bytes"] == 1000 * 1024
    assert rep["amplification"] == 1.024
    assert rep["amplification_basis"] == "necessary bytes"
    assert rep["channels"][0]["bds"] == 1000
