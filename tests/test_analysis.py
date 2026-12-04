import pytest

from xdna_prof import analysis


def _loop(**kw):
    base = {
        "function": "f", "header": ".LBB", "depth": 0, "parent": None,
        "sched": "post-RA", "ii": 10, "ns": 2, "zol": True,
        "cycles": 1000, "body_bundles": 10, "body_bytes": 80,
        "prologue_cycles": 20, "epilogue_bundles": 10,
        "spills": 2, "reloads": 0, "effective_iters": 100, "trip_count": 100,
        "bound": 8, "bundle_fill": 5.0, "nop_density": 0.1,
        "slots": {"lda": 10, "vec": 8, "st": 2},
        "ports": {"rm": 1},
    }
    base.update(kw)
    return base


def test_bubble_and_sol_math():
    sched = {"schema": "xdna.sched/v1", "loops": [_loop()]}
    out = analysis.analyze(sched, macs=100000, bytes_moved=10000)
    b = out["bubble"]
    assert b["ideal_cycles"] == 1000
    assert b["ramp"] == pytest.approx(0.03)
    assert b["schedule_gap"] == pytest.approx(0.2)
    assert b["spill_tax"] == pytest.approx(0.002)
    assert b["unaccounted"] is None

    s = out["sol"]
    assert s["slot"] == pytest.approx(1.0)
    assert s["mac"] == pytest.approx(100000 / (1000 * 512), abs=1e-4)
    assert s["ddr"] == pytest.approx(10000 / (1000 * 27.6), abs=1e-4)
    assert s["bound"] == "slot"

    r = out["roofline"]
    assert r["ops_per_byte"] == pytest.approx(10.0)
    assert r["ops_per_cycle"] == pytest.approx(100.0)
    assert r["roof"] == pytest.approx(276.0)
    assert r["distance"] == pytest.approx(2.76)


def test_measured_cycles_makes_unaccounted():
    sched = {"schema": "xdna.sched/v1", "loops": [_loop()]}
    out = analysis.analyze(sched, measured_cycles=1200)
    assert out["bubble"]["unaccounted"] == 200
    assert out["bubble"]["cycles_basis"] == "measured"


def test_no_shape_inputs_are_null_not_guessed():
    sched = {"schema": "xdna.sched/v1", "loops": [_loop()]}
    out = analysis.analyze(sched)
    assert out["sol"]["mac"] is None
    assert out["sol"]["ddr"] is None
    assert out["roofline"] is None
    assert any(w["code"] == "W_NO_SHAPE" for w in out["warnings"])


def test_bf16_peak():
    sched = {"schema": "xdna.sched/v1", "loops": [_loop()]}
    out = analysis.analyze(sched, macs=100000, dtype="bf16")
    assert out["sol"]["mac"] == pytest.approx(100000 / (1000 * 256), abs=1e-4)


def test_calls_scale_ideal_and_ops():
    sched = {"schema": "xdna.sched/v1", "loops": [_loop()]}
    out = analysis.analyze(sched, measured_cycles=21366, calls=64)
    assert out["bubble"]["ideal_per_call"] == 1000
    assert out["bubble"]["ideal_cycles"] == 64000
    assert out["bubble"]["unaccounted"] == 21366 - 64000
    assert out["vliw"]["slots"]["ops"]["lda"] == 10 * 100 * 64
