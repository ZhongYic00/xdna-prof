import json

from xdna_pti import cli


def test_dry_run_emits_valid_json(capsys):
    rc = cli.main(["counters", "--section", "window", "--tiles", "8",
                   "--sample-every", "10", "--dry-run", "--out", "-"])
    assert rc == 0
    out = capsys.readouterr().out
    rep = json.loads(out)
    assert rep["schema"] == "xdna.prof/v1"
    assert rep["mode"] == "plan"
    assert rep["plan"]["reads_per_sample"] == 16
    assert rep["metrics"] == []


def test_sections_command(capsys):
    assert cli.main(["sections"]) == 0
    assert "window" in capsys.readouterr().out


def test_memtile_cli(tmp_path, capsys):
    import json
    p = tmp_path / "mt.json"
    p.write_text(json.dumps([
        {"name": "mt:DMA_S2MM_SEL0_FINISHED_BD count", "cat": "npu_counter", "ph": "C",
         "ts": 1.0, "pid": 1, "args": {"value": 495432}},
    ]))
    rc = cli.main(["memtile", str(p), "--object-bytes", "9280",
                   "--necessary", "4597088256"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "median" in out and "1.0001" in out
