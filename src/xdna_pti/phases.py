"""Host-side phase accounting for a profiled command (``xdna.phases/v1``).

The artlite runtime records, per host phase, how long it spent in:

``h2d``          input/data copies host -> device (``Buffer.sync_to_device``)
``submit``       the ioctl that submits a dispatch (control sync)
``wait``         blocking until the device reports the transaction done
``d2h``          output/data copies device -> host (``Buffer.sync_from_device``)
``sync_lines``   partial-range syncs

Together they separate what "host time" actually is: data sync, control sync and
device wait are different costs with different fixes.  Everything else the host
does between dispatches (tokenizing, sampling, planning) is the residual
``wall - accounted``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "xdna.phases/v1"


def run(command: list[str], *, timeout_s: float | None = None,
        env: dict | None = None) -> tuple[dict | None, int]:
    """Run ``command`` with phase accounting on; return (raw report, return code)."""
    fd, path = tempfile.mkstemp(prefix="xdna-phases-", suffix=".json")
    os.close(fd)
    run_env = dict(os.environ if env is None else env)
    run_env["ARTLITE_PHASES"] = path
    try:
        rc = subprocess.run(command, env=run_env, timeout=timeout_s).returncode
    except subprocess.TimeoutExpired:
        return None, 124
    raw = None
    try:
        if os.path.getsize(path) > 0:
            raw = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        raw = None
    finally:
        Path(path).unlink(missing_ok=True)
    return raw, rc


def report(raw: dict | None, *, command: list[str], returncode: int,
           warmup_dispatches: int = 1) -> dict:
    warnings: list[dict] = []
    if raw is None:
        warnings.append({"code": "W_NO_PHASES",
                         "detail": "no phase file: the runtime did not import artlite.phases "
                                   "(ARTLITE_PHASES) or the run wrote nothing"})
        raw = {"phases": {}, "counts": {}, "dispatches": [], "accounted_us": 0}
    ph = raw.get("phases", {})
    counts = raw.get("counts", {})
    dp = list(raw.get("dispatches", []) or [])
    n = len(dp)
    steady = [d for d in dp[warmup_dispatches:]] if n > warmup_dispatches else dp
    if n <= warmup_dispatches and n:
        warnings.append({"code": "W_WARMUP_ONLY",
                         "detail": f"only {n} dispatch(es); excluding the warmup leaves nothing"})
    submit = [d["submit_us"] for d in steady if d.get("submit_us") is not None]
    wait = [d["wait_us"] for d in steady if d.get("wait_us") is not None]
    total_us = sum(ph.get(k, 0.0) for k in ("h2d_ns", "submit_ns", "wait_ns", "d2h_ns", "sync_lines_ns"))
    if counts.get("dispatches") and not any(submit):
        warnings.append({"code": "W_NO_DISPATCH_PHASES",
                         "detail": "dispatches were counted but no submit/wait phase was recorded"})
    return {
        "schema": SCHEMA,
        "command": command,
        "returncode": returncode,
        "phases_us": {k: round(float(v), 3) for k, v in ph.items()},
        "counts": counts,
        "dispatches": dp,
        "summary": {
            "dispatches": n,
            "warmup_excluded": min(warmup_dispatches, n),
            "submit_us_mean": round(sum(submit) / len(submit), 3) if submit else None,
            "wait_us_mean": round(sum(wait) / len(wait), 3) if wait else None,
            "wait_us_total": round(sum(wait), 3) if wait else None,
            "accounted_us": round(total_us, 3),
        },
        "warnings": warnings,
    }


def print_report(rep: dict) -> None:
    s = rep["summary"]
    ph = rep["phases_us"]
    print(f"phases: h2d={ph.get('h2d_ns', 0):.1f} submit={ph.get('submit_ns', 0):.1f} "
          f"wait={ph.get('wait_ns', 0):.1f} d2h={ph.get('d2h_ns', 0):.1f} us")
    if s["dispatches"]:
        print(f"dispatch: n={s['dispatches']} (warmup -{s['warmup_excluded']}) "
              f"submit={s['submit_us_mean']} us  wait={s['wait_us_mean']} us  "
              f"wait_total={s['wait_us_total']} us")
    print(f"accounted: {s['accounted_us']} us")
    for w in rep["warnings"]:
        print(f"  [{w['code']}] {w['detail']}")
