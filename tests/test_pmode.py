import os
import textwrap
from pathlib import Path

from xdna_pti import pmode


def _fake(tmp_path: Path, *, fail_on: str | None = None) -> Path:
    log = tmp_path / "calls.log"
    script = tmp_path / "xrt-smi"
    script.write_text(textwrap.dedent(f"""\
        #!/usr/bin/env bash
        printf '%s\\n' "$*" >> {log}
        mode="${{@: -1}}"
        if [ "{fail_on or '-'}" = "$mode" ]; then echo "denied" >&2; exit 13; fi
        echo "Power mode is set to $mode"
    """))
    script.chmod(0o755)
    return script


def test_configure_and_restore(tmp_path, monkeypatch):
    script = _fake(tmp_path)
    monkeypatch.setattr(pmode, "XRTSMI", str(script))
    res = pmode.configure("turbo", use_pkexec=False)
    assert res.ok and res.rc == 0 and not res.used_pkexec
    calls = (tmp_path / "calls.log").read_text().splitlines()
    assert calls[-1].endswith("--pmode turbo")


def test_restore_even_when_body_raises(tmp_path, monkeypatch):
    script = _fake(tmp_path)
    monkeypatch.setattr(pmode, "XRTSMI", str(script))
    try:
        with pmode.turbo(use_pkexec=False) as (set_res, holder):
            assert set_res.ok
            raise RuntimeError("body failed")
    except RuntimeError:
        pass
    assert holder["restore"].ok
    calls = (tmp_path / "calls.log").read_text().splitlines()
    assert calls[-1].endswith("--pmode default")


def test_failed_set_is_reported_not_raised(tmp_path, monkeypatch):
    script = _fake(tmp_path, fail_on="turbo")
    monkeypatch.setattr(pmode, "XRTSMI", str(script))
    res = pmode.configure("turbo", use_pkexec=False)
    assert not res.ok and res.rc == 13
