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
