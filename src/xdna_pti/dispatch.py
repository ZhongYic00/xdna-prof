"""One row per dispatch: host time and device windows together (``xdna.dispatch/v1``).

A trace report knows how many kernel windows a dispatch ran and how long each took; a
phases report knows what the host spent (H2D, submit, device wait, D2H). Neither answers
"where did this token go" alone, and the two line up by dispatch order. This joins them
into one table - the per-dispatch panorama - and says when the two runs disagree about
how many dispatches there were.
"""

from __future__ import annotations

import statistics
from pathlib import Path

SCHEMA = "xdna.dispatch/v1"


def analyze(trace: dict, phases: dict | None = None, *, warmup: int = 0) -> dict:
    """One row per dispatch from a trace report (and its host spans) or from a phases report.

    A trace report already carries both what the device did (``kernels``: windows and their
    cycles) and what the host spent (``host``: wall, fdinfo device busy, host tax) for the
    same dispatches, so it is the natural source.  A ``xdna.phases/v1`` report adds the
    H2D/submit/wait/D2H split when one is supplied for the same run.
    """
    hz = int(trace.get("clock", {}).get("hz") or 0)
    kernels = {int(k["dispatch"]): k for k in trace.get("kernels", [])}
    spans = {int(h["dispatch"]): h for h in trace.get("host", [])}
    if phases and phases.get("dispatches"):
        host = [{"index": d["index"],
                 "submit_us": d.get("submit_us"), "wait_us": d.get("wait_us"),
                 "dispatch_us": d.get("dispatch_us")} for d in phases["dispatches"]]
    else:
        # Take the dispatch list from whichever side is populated.
        ids = sorted(set(kernels) | set(spans))
        host = [{"index": i,
                 "submit_us": None,
                 "wait_us": (spans[i]["wall_ns"] / 1000) if i in spans and spans[i].get("wall_ns") else None,
                 "dispatch_us": (spans[i]["wall_ns"] / 1000) if i in spans and spans[i].get("wall_ns") else None}
                for i in ids]
        for h in host:
            i = h["index"]
            if i in spans:
                h.update({"wall_us": (spans[i].get("wall_ns") or 0) / 1000,
                          "busy_us": (spans[i].get("device_busy_ns") or 0) / 1000,
                          "tax_us": (spans[i].get("host_tax_ns") or 0) / 1000})
    warnings: list[dict] = []
    host_ids = {int(h.get("index", i)) for i, h in enumerate(host)}
    if kernels and host_ids and not set(kernels) <= host_ids:
        missing = sorted(set(kernels) - host_ids)
        warnings.append({"code": "W_DISPATCH_MISMATCH",
                         "detail": f"the trace has windows for dispatch(es) {missing} that the host side "
                                   "does not cover: the two sources are from different runs"})
    if kernels and not host:
        warnings.append({"code": "W_NO_HOST_SPANS",
                         "detail": "no host spans in the report: wall/tax columns will be empty"})
    rows = []
    for ph in host:
        i = int(ph.get("index", 0))
        k = kernels.get(i, {})
        wall = ph.get("wall_us")
        if wall is None and ph.get("dispatch_us") is not None:
            wall = ph["dispatch_us"]
        busy = ph.get("busy_us")
        tax = ph.get("tax_us")
        rows.append({
            "dispatch": i,
            "warmup": i < warmup,
            "window_us": round(k.get("total_cycles", 0) / hz * 1e6, 3) if hz and k else None,
            "windows": k.get("windows"),
            "tiles": len(k.get("tiles") or []) if k else None,
            "median_cycles": k.get("median_cycles"),
            "lead_us": round(ph.get("submit_us") or 0, 3),
            "wait_us": round(ph.get("wait_us") or 0, 3),
            "wall_us": round(wall, 3) if wall is not None else None,
            "busy_us": round(busy, 3) if busy is not None else None,
            "tax_us": round(tax, 3) if tax is not None else None,
        })
    steady = [r for r in rows if not r["warmup"]]
    def med(key: str) -> float | int | None:
        vals = [r[key] for r in steady if r.get(key) is not None]
        if not vals:
            return None
        value = statistics.median(vals)
        return int(value) if key in ("windows", "tiles") else round(value, 3)
    return {
        "schema": SCHEMA,
        "dispatches": rows,
        "summary": {
            "dispatches": len(rows),
            "warmup": warmup,
            "median_wall_us": med("wall_us"),
            "median_tax_us": med("tax_us"),
            "median_windows": med("windows"),
            "median_window_cycles": med("median_cycles"),
            "windows_per_dispatch": med("windows"),
        },
        "warnings": warnings,
    }
