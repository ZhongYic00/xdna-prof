import json
from pathlib import Path

from xdna_prof import schema

SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "xdna_prof" / "schemas"


def load(name):
    with (SCHEMAS / name).open() as f:
        return json.load(f)


def test_valid_minimal_sched():
    rep = {
        "schema": "xdna.sched/v1",
        "env": {"tool": "x", "machine": {}, "toolchain": {}, "source": {"path": "p", "sha256": "0"}},
        "functions": [{"name": "f", "stack_bytes": 0, "code_bytes": 16}],
        "loops": [{
            "function": "f", "header": ".L", "sched": "post-RA", "ii": 2, "ns": 3,
            "zol": True, "cycles": 10, "body_bundles": 2, "body_bytes": 16,
            "bound": 2, "slots": {}, "ports": {}, "bundle_fill": 3.5,
            "nop_density": 0.1, "spills": 0, "reloads": 0,
        }],
        "warnings": [],
    }
    assert schema.validate(rep, load("xdna.sched.v1.json")) == []


def test_sched_missing_key():
    rep = {"schema": "xdna.sched/v1", "env": {}, "functions": [], "loops": [], "warnings": []}
    errors = schema.validate(rep, load("xdna.sched.v1.json"))
    assert any("env" in e and "tool" in e for e in errors)


def test_analysis_const():
    bad = {"schema": "xdna.analysis/v2"}
    assert schema.validate(bad, load("xdna.analysis.v1.json"))
