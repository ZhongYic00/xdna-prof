from pathlib import Path

from xdna_prof import txn


def _write(dir: Path, name: str, text: str):
    (dir / name).write_text(text)


def test_identical_dirs(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for d in (a, b):
        d.mkdir()
        _write(d, "design.mlir", "module {}\n")
        _write(d, "kernel.cc", "int f() { return 0; }\n")
    out = txn.diff(a, b)
    assert out["equal"] is True
    assert out["changed"] == []


def test_changed_and_only(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for d in (a, b):
        d.mkdir()
    _write(a, "design.mlir", "module { a }\n")
    _write(b, "design.mlir", "module { b }\n")
    _write(a, "only.cc", "x\n")
    out = txn.diff(a, b, text_diff=True)
    assert out["equal"] is False
    assert out["changed"] == ["design.mlir"]
    assert out["only_a"] == ["only.cc"]
    assert "design.mlir" in out["diffs"]
