"""Read upstream ``artlite.timeline`` output into this project's contract.

`python -m artlite.timeline --json out.json -- CMD` (artlite `865b3b19`) instruments the
overlay sequencers and prints, per kind of dispatch, one row per class of segments: time,
firmware issue time, waits, bytes pushed, port time, op counts and (optionally) per-core
stalled/PC/call counters.  That is richer than anything this project measured on the dynamic
side, so the measured layer builds on it: this module turns its JSON into
``xdna.timeline/v1`` — a schema-validated report with provenance warnings — and the rest of
the toolchain (dashboard, joins with the static layer, per-call trace) consumes that.

It reads files only; nothing here touches the device.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

SCHEMA = "xdna.timeline/v1"

#: fields of one class row, in report order (``None`` where upstream could not separate it)
CLASS_FIELDS = ("class", "n", "ms", "us_each", "issue_us", "wait_us", "read_mb", "write_mb",
                "array_read_mb", "port_ms", "over_ms", "ops_each", "site", "shared_slot")

#: how far ``implied_mhz`` may drift from the configured clock before the report says so
MHZ_TOLERANCE = 0.05


def analyze(path: str | Path) -> dict:
    """``artlite.timeline`` JSON -> ``xdna.timeline/v1``."""
    raw = json.loads(Path(path).read_text())
    kinds_in = raw.get("kinds") if isinstance(raw, dict) else None
    if kinds_in is None:
        raise ValueError("not an artlite timeline summary: no 'kinds' list "
                         "(run `python -m artlite.timeline --json FILE -- CMD`)")
    warnings: list[dict] = []
    kinds: list[dict] = []
    for entry in kinds_in:
        classes = []
        for row in entry.get("classes") or []:
            classes.append({key: row.get(key) for key in CLASS_FIELDS})
        kind = {
            "label": entry.get("label"),
            "design": entry.get("design"),
            "variant": entry.get("variant"),
            "dispatches": entry.get("dispatches"),
            "segments": entry.get("segments"),
            "samples": entry.get("samples"),
            "skipped": entry.get("skipped"),
            "discarded": entry.get("discarded"),
            "dispatch_ms": entry.get("dispatch_ms"),
            "sum_ms": entry.get("sum_ms"),
            "port_ms": entry.get("port_ms"),
            "read_mb": entry.get("read_mb"),
            "array_read_mb": entry.get("array_read_mb"),
            "implied_mhz": entry.get("implied_mhz"),
            "mhz": entry.get("mhz"),
            "rate_gbs": entry.get("rate_gbs"),
            "classes": classes,
            "cores": entry.get("cores"),
            "shim": entry.get("shim"),
        }
        kinds.append(kind)
        label = f"{kind['label']} v{kind['variant']}" if kind.get("variant") else kind["label"]
        if kind.get("discarded"):
            warnings.append({"code": "W_TIMELINE_DISCARDED",
                             "detail": f"{label}: {kind['discarded']} dispatch(es) discarded — the "
                                       "counters lost their start counts (another hardware context "
                                       "ran between the dispatch and the read)"})
        if not kind.get("classes"):
            warnings.append({"code": "W_TIMELINE_NO_SAMPLES",
                             "detail": f"{label}: no class sampled (every dispatch discarded or the "
                                       "command ran none of them)"})
        elif (kind.get("samples") or 0) < 2:
            warnings.append({"code": "W_TIMELINE_FEW_SAMPLES",
                             "detail": f"{label}: {kind.get('samples')} sample(s); a class median over "
                                       "one dispatch is that dispatch, not a steady state"})
        if kind.get("skipped"):
            warnings.append({"code": "I_TIMELINE_SKIP",
                             "detail": f"{label}: {kind['skipped']} warmup dispatch(es) skipped"})
        mhz, implied = kind.get("mhz"), kind.get("implied_mhz")
        if mhz and implied and abs(implied - mhz) / mhz > MHZ_TOLERANCE:
            warnings.append({"code": "W_TIMELINE_CLOCK",
                             "detail": f"{label}: classes sum to {implied:.0f} MHz of a {mhz:.0f} MHz "
                                       "clock; the segment marks and the dispatch span disagree by "
                                       f"{100 * (implied - mhz) / mhz:+.1f}%"})

    classes = [c for k in kinds for c in k["classes"]]
    biggest = max(classes, key=lambda c: c.get("ms") or 0, default=None)
    over = sum(c.get("over_ms") or 0 for c in classes)
    total = sum(c.get("ms") or 0 for c in classes)
    return {
        "schema": SCHEMA,
        "source": {"path": str(path), "mhz": kinds[0].get("mhz") if kinds else None,
                   "rate_gbs": kinds[0].get("rate_gbs") if kinds else None},
        "kinds": kinds,
        "summary": {
            "kinds": len(kinds),
            "classes": len(classes),
            "total_ms": round(total, 3),
            "port_ms": round(sum(c.get("port_ms") or 0 for c in classes), 3),
            "over_ms": round(over, 3),
            "read_mb": round(sum(c.get("read_mb") or 0 for c in classes), 3),
            "biggest_class": ({"class": biggest["class"], "ms": biggest.get("ms"),
                               "kind": None} if biggest else None),
            "implied_mhz": round(statistics.median(
                [k["implied_mhz"] for k in kinds if k.get("implied_mhz")]), 1)
            if any(k.get("implied_mhz") for k in kinds) else None,
        },
        "warnings": warnings,
    }
