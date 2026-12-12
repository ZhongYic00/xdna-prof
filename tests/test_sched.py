import json
from pathlib import Path

import pytest

from xdna_prof import sched, schema


def _cached_kernels(n=3):
    roots = sorted(Path.home().glob(".cache/artlite/tc-*/fused_*/kernel.cc"))
    return roots[:n]


KERNELS = _cached_kernels()
SCHEMA = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas" / "xdna.sched.v1.json"


@pytest.mark.skipif(not KERNELS, reason="no cached artlite RTC kernel")
def test_schedule_valid_and_deterministic():
    rep = sched.schedule(KERNELS[0])
    with SCHEMA.open() as f:
        errors = schema.validate(rep, json.load(f))
    assert errors == []
    assert rep["schema"] == "xdna.sched/v1"
    assert len(rep["loops"]) >= 1
    for loop in rep["loops"]:
        assert isinstance(loop["slots"], dict)
        assert loop["bound"] is None or loop["bound"] >= 0
        assert loop["nop_density"] is None or 0.0 <= loop["nop_density"] <= 1.0
        assert loop["cycles"] is None or loop["cycles"] >= 0

    # T0: same input -> same bytes (no timestamps in the report)
    again = sched.schedule(KERNELS[0])
    assert json.dumps(rep, sort_keys=True) == json.dumps(again, sort_keys=True)


@pytest.mark.skipif(len(KERNELS) < 2, reason="need two cached kernels")
def test_schedule_two_kernels_have_env():
    for path in KERNELS[:2]:
        rep = sched.schedule(path)
        assert rep["env"]["source"]["sha256"]
        assert rep["env"]["toolchain"]["llvm_aie"]
        assert rep["env"]["machine"]["sha256"]
