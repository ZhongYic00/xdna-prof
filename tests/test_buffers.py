import json
from pathlib import Path

from xdna_prof import buffers, schema

SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas"

MLIR = """
module {
  aie.device(npu2) {
    %shim = aie.tile(0, 0)
    %core = aie.tile(0, 3)
    aie.objectfifo @a0(%shim, {%core}, 2 : i32) : !aie.objectfifo<memref<1024xbf16>>
    aie.objectfifo @x0(%shim, {%core}, 1 : i32) : !aie.objectfifo<memref<512xi8>>
  }
}
"""


def test_depths_and_bytes(tmp_path):
    f = tmp_path / "design.mlir"
    f.write_text(MLIR)
    rep = buffers.analyze(f, bandwidth_gbps=50.0)
    with (SCHEMAS / "xdna.buffers.v1.json").open() as fh:
        assert schema.validate(rep, json.load(fh)) == []
    by = {s["name"]: s for s in rep["streams"]}
    assert by["a0"]["object_bytes"] == 2048 and by["a0"]["in_flight_bytes"] == 4096  # 1024 bf16 x depth 2
    assert by["x0"]["object_bytes"] == 512 and by["x0"]["in_flight_bytes"] == 512     # depth 1
    assert rep["total_in_flight_bytes"] == 4608
    ll = rep["little_law"]
    assert ll["columns"] == 1 and ll["bandwidth_share_gbps"] == 50.0
    # 4608 B at 50 GB/s covers 0.092 us
    assert ll["per_column"][0]["coverable_latency_us"] == 0.092
    assert [n["latency_us"] for n in ll["needed"]] == [0.5, 1.0, 2.0]


def test_no_fifos_warns(tmp_path):
    f = tmp_path / "empty.mlir"
    f.write_text("module { aie.device(npu2) { } }")
    rep = buffers.analyze(f)
    assert [w["code"] for w in rep["warnings"]] == ["W_NO_FIFOS"]
    with (SCHEMAS / "xdna.buffers.v1.json").open() as fh:
        assert schema.validate(rep, json.load(fh)) == []
