"""Export ``xdna.*`` reports as the chart-agnostic ``xdna.viz/v1`` envelope.

The point is a **stable interface for a JS teammate**: one JSON shape per chart
kind, units and domains included, no renderer-specific options.  ECharts,
Chart.js and d3-flame-graph can all consume it after a trivial mapping.

Kinds:
  timeline  -- tracks of intervals (Gantt / trace timeline)
  flame     -- hierarchical {name, value, children} (d3-flame-graph)
  bars      -- categories x series (grouped or stacked)
  line      -- x + named series of [x, y] points, optional reference lines
  histogram -- bins {x0, x1, count}
"""

from __future__ import annotations

import statistics

SCHEMA = "xdna.viz/v1"

PALETTE = {
    "window": "#3470c8",
    "suspect": "#c84646",
    "dispatch": "#3c965a",
    "expected": "#9a9a9a",
    "lda": "#3470c8", "ldb": "#3c965a", "st": "#e68c28", "vec": "#c84646",
    "mv": "#825ab4", "alu": "#969696",
}


def _envelope(kind: str, title: str, subtitle: str, payload: dict,
              *, units: dict | None = None, notes: list[str] | None = None) -> dict:
    return {
        "schema": SCHEMA,
        "kind": kind,
        "title": title,
        "subtitle": subtitle,
        "units": units or {},
        "palette": PALETTE,
        "notes": notes or [],
        "payload": payload,
    }


def _rel_ns(cycles: float, hz: int, t0: float) -> float:
    return round((cycles - t0) / hz * 1e9, 3)


def trace_timeline(report: dict, *, include_suspect: bool = True) -> dict:
    """One track per (run, trace tile); intervals are kernel windows."""
    hz = report["clock"]["hz"]
    sl = report["slices"]
    if not sl:
        return _envelope("timeline", "Trace timeline", "no windows", {"tracks": [], "x_domain": [0, 0]},
                         units={"x": "ns"})
    t0 = min(s["start_cycle"] for s in sl)
    groups = {}
    for s in sl:
        key = (s.get("run", 0), s.get("dispatch", 0),
               *(tuple(s["tile"]) if s.get("tile") else (-1, -1)))
        groups.setdefault(key, []).append(s)
    tracks = []
    all_end = 0.0
    for key, items in sorted(groups.items()):
        if key[2:] == (-1, -1):
            continue
        lo = min(x["cycles"] for x in items)
        intervals = []
        for i, s in enumerate(sorted(items, key=lambda x: x["start_cycle"])):
            suspect = s["cycles"] > 3 * lo
            if suspect and not include_suspect:
                continue
            a = _rel_ns(s["start_cycle"], hz, t0)
            b = _rel_ns(s["end_cycle"], hz, t0)
            all_end = max(all_end, b)
            intervals.append({
                "id": f"r{key[0]}-d{key[1]}-c{key[2]}-r{key[3]}-i{i}",
                "start": a, "end": b,
                "label": f"call {i}",
                "category": "suspect" if suspect else "window",
                "value": round(s["cycles"], 2),
                "meta": {"dispatch": key[1], "run": key[0]},
            })
        tracks.append({"id": f"r{key[0]}-d{key[1]}-tile-{key[2]}-{key[3]}",
                       "label": f"run {key[0]} dispatch {key[1]} tile({key[2]},{key[3]})",
                       "intervals": intervals})
    return _envelope(
        "timeline", "Trace timeline", f"{len(sl)} windows, {len(tracks)} track(s)",
        {"tracks": tracks, "x_domain": [0, round(all_end, 3)], "x_label": "time since first window (ns)"},
        units={"x": "ns", "value": "cycles"},
        notes=["intervals are kernel windows (INSTR_EVENT_0 -> INSTR_EVENT_1)",
               "category=suspect means a dropped marker; do not read its width as kernel time"],
    )


def trace_flame(report: dict, *, max_children: int = 5000) -> dict:
    """dispatch -> tile -> calls, values in ns (d3-flame-graph shape)."""
    hz = report["clock"]["hz"]
    sl = report["slices"]
    if not sl:
        return _envelope("flame", "Trace flame", "no windows", {"root": {"name": "trace", "value": 0, "children": []}})
    t0 = min(s["start_cycle"] for s in sl)
    by_dispatch: dict[int, list] = {}
    for s in sl:
        by_dispatch.setdefault(s.get("dispatch", 0), []).append(s)

    root_children = []
    for d, items in sorted(by_dispatch.items()):
        tile_children = {}
        for s in sorted(items, key=lambda x: x["start_cycle"]):
            tile = tuple(s["tile"]) if s.get("tile") else (-1, -1)
            tile_children.setdefault(tile, []).append(s)
        d_children = []
        for tile, ts in sorted(tile_children.items()):
            calls = [{"name": f"call {i}", "value": round(s["cycles"] / hz * 1e9, 3),
                      "meta": {"cycles": round(s["cycles"], 2), "suspect": s["cycles"] > 3 * min(x["cycles"] for x in items)}}
                     for i, s in enumerate(ts)]
            d_children.append({"name": f"tile({tile[0]},{tile[1]})",
                               "value": round(sum(c["value"] for c in calls), 3),
                               "children": calls[:max_children]})
        root_children.append({"name": f"dispatch {d}",
                              "value": round(sum(c["value"] for c in d_children), 3),
                              "children": d_children})
    return _envelope(
        "flame", "Trace flame", f"{len(sl)} windows, width = ns",
        {"root": {"name": "trace", "value": round(sum(c["value"] for c in root_children), 3),
                  "children": root_children}},
        units={"value": "ns"},
        notes=["width is time, not CPU-style stack depth",
               "tile labels are mlir-aie trace packet ids, not physical tile coordinates"],
    )


def trace_histogram(report: dict, *, bin_width: int = 1) -> dict:
    durs = [int(round(s["cycles"])) for s in report["slices"]]
    if not durs:
        return _envelope("histogram", "Window duration", "no windows", {"bins": []})
    lo, hi = min(durs), max(durs)
    bins = []
    for x in range(lo, hi + 1, bin_width):
        bins.append({"x0": x, "x1": x + bin_width,
                     "count": sum(1 for d in durs if x <= d < x + bin_width)})
    return _envelope("histogram", "Window duration", f"{len(durs)} windows, {lo}-{hi} cycles",
                     {"bins": bins, "x_label": "cycles per window", "y_label": "count"},
                     units={"x": "cycles"})


def profile_bars(arms: list[tuple[str, dict]]) -> dict:
    """Compare xdna.prof/v1 arms on host-visible metrics."""
    cats = ["H clock MHz", "dispatch wall us", "device busy us"]
    keys = ["H clock MHz", "dispatch wall us", "device busy us"]
    series = []
    for label, rep in arms:
        host = {h["name"]: h["value"] for h in rep.get("host", [])}
        series.append({"name": label, "values": [host.get(k) for k in keys]})
    return _envelope("bars", "Power mode / host metrics", ", ".join(a[0] for a in arms),
                     {"categories": cats, "series": series, "y_label": "value (mixed units)"},
                     notes=["H clock and wall share no unit; render as separate panels if needed"])


def vliw_bars(sched: dict) -> dict:
    order = ["lda", "ldb", "st", "vec", "mv", "alu"]
    loops = [l for l in sched["loops"] if int(l.get("depth", 0)) <= 1 and l.get("ii")]
    cats = []
    series = {s: [] for s in order}
    for l in loops:
        ii = int(l["ii"])
        full = l["function"]
        short = "km_gelu_lut" if "gelu_lut" in full else ("km_gelu_tab" if "gelu_tab" in full else full[:24])
        cats.append(f"{short} II={ii}")
        for s in order:
            series[s].append(round(int(l["slots"].get(s, 0)) / ii, 4))
    return _envelope("bars", "VLIW slot utilisation", "ops per body / II (stacked)",
                     {"categories": cats, "series": [{"name": s, "values": series[s]} for s in order],
                      "stacked": True, "y_label": "utilisation"},
                     notes=["static report; no device"])


def readback_line(points: list[dict], *, fitted_us: float | None = None) -> dict:
    return _envelope("line", "Counter readback overhead", "8-core GELU, turbo, host tracks off",
                     {"x": [p["reads"] for p in points],
                      "series": [{"name": "measured", "points": [[p["reads"], p["overhead_us"]] for p in points]}],
                      "annotations": ([{"y": p["reads"] * fitted_us, "label": f"{fitted_us} us/read"}
                                       for p in points[:1]] if fitted_us else []),
                      "x_label": "reads per sampled dispatch", "y_label": "added time (us)"},
                     units={"x": "reads", "y": "us"})


def coverage_bars(rows: list[dict]) -> dict:
    return _envelope("bars", "Trace completeness", "expected = workers x 64 calls",
                     {"categories": [r["label"] for r in rows],
                      "series": [{"name": "expected", "values": [r["expected"] for r in rows]},
                                 {"name": "captured", "values": [r["captured"] for r in rows]}],
                      "y_label": "windows per dispatch"},
                     notes=["2 workers need --lateral; 8 workers are lossy"])
