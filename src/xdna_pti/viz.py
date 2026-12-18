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
    "mv": "#825ab4", "alu": "#969696", "mem_stall": "#c84646", "lock_stall": "#825ab4",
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


def sol_bars(analysis: dict) -> dict:
    s = analysis["sol"]
    cats = ["compute (busiest slot)", "memory (DDR)", "issue (7 slots)"]
    vals = [s.get("compute"), s.get("ddr"), s.get("issue")]
    sub = ("latency-bound: no resource >50%" if s.get("latency_bound")
           else f"bound = {s.get('bound')}")
    return _envelope("bars", "Speed of light", f"{sub} · measured cycles",
                     {"categories": cats, "series": [{"name": "SOL", "values": vals}],
                      "y_label": "fraction of peak"},
                     notes=["compute = busiest VLIW slot / cycles",
                            "memory = bytes / (cycles * 27.6 B/cyc) on this machine",
                            "issue = all slot ops / (cycles * 7); low issue with no slot >50% means latency-bound",
                            "a 100% bar is the hardware ceiling, not an achievable design target"])


def roofline(analysis: dict) -> dict:
    r = analysis["roofline"]
    if not r:
        return _envelope("roofline", "Roofline", "no shape inputs", {"points": [], "ceilings": []})
    s = analysis["sol"]
    return _envelope("roofline", "Roofline", "ops/byte vs ops/cycle",
                     {"points": [{"name": "kernel", "intensity": r["ops_per_byte"],
                                  "throughput": r["ops_per_cycle"],
                                  "bound": "latency" if s.get("latency_bound") else s.get("bound")}],
                      "ceilings": [{"name": "issue width (7)", "type": "flat", "y": 7.0},
                                   {"name": "DDR read (27.6 B/cyc)", "type": "slope", "slope": 27.6}],
                      "x_label": "ops per byte", "y_label": "ops per cycle",
                      "distance": r["distance"]},
                     units={"x": "ops/byte", "y": "ops/cycle"})


def bubble_bars(sched: dict) -> dict:
    loops = [l for l in sched["loops"] if int(l.get("depth", 0)) <= 1 and l.get("ii")]
    cats, ramp, gap, steady = [], [], [], []
    for l in loops:
        ii = int(l["ii"])
        iters = int(l.get("effective_iters") or 0)
        full = l["function"]
        short = "km_gelu_lut" if "gelu_lut" in full else ("km_gelu_tab" if "gelu_tab" in full else full[:24])
        cats.append(f"{short} II={ii}")
        bound = int(l.get("bound") or 0)
        steady.append(bound * iters)
        gap.append(max(0, ii - bound) * iters)
        ramp.append(int(l.get("prologue_cycles") or 0) + int(l.get("epilogue_bundles") or 0))
    return _envelope("bars", "Static bubble budget", "cycles per call (stacked)",
                     {"categories": cats,
                      "series": [{"name": "steady bound*iters", "values": steady},
                                 {"name": "scheduler gap", "values": gap},
                                 {"name": "ramp", "values": ramp}],
                      "stacked": True, "y_label": "cycles"},
                     notes=["static only; measured stalls are in the trace coverage chart"])


def activity_timeline(trace_report: dict, dispatch: int = 0) -> dict:
    """Windows + DMA/vector/stall busy intervals for one dispatch (relative ns)."""
    hz = trace_report["clock"]["hz"]
    act = None
    for a in trace_report.get("activity", []):
        if str(dispatch) in a:
            act = a[str(dispatch)]
            break
    if not act:
        return _envelope("timeline", "Activity timeline", "no activity spans", {"tracks": [], "x_domain": [0, 0]})
    lo, hi = act["span"]
    colors = {"windows": "window", "dma": "dma", "vector": "vector",
              "mem_stall": "mem_stall", "lock_stall": "lock_stall"}
    tracks = []
    for name, spans in act["tracks"].items():
        tracks.append({"id": name, "label": name, "intervals": [
            {"id": f"{name}-{i}", "start": round(a / hz * 1e9, 3),
             "end": round(b / hz * 1e9, 3), "label": name,
             "category": colors.get(name, "window"), "value": round(b - a, 1)}
            for i, (a, b) in enumerate(spans)]})
    # windows track from slices of this dispatch
    win = [s for s in trace_report["slices"] if s.get("dispatch") == dispatch]
    if win:
        tracks.insert(0, {"id": "windows", "label": "kernel windows", "intervals": [
            {"id": f"w-{i}", "start": round((s["start_cycle"] - lo) / hz * 1e9, 3),
             "end": round((s["end_cycle"] - lo) / hz * 1e9, 3),
             "label": f"call {i}", "category": "window", "value": round(s["cycles"], 1)}
            for i, s in enumerate(win)]})
    end = (hi - lo) / hz * 1e9
    return _envelope("timeline", "Activity timeline",
                     "windows, DMA, vector, stalls for one dispatch",
                     {"tracks": tracks, "x_domain": [0, round(end, 3)], "x_label": "time (ns)"},
                     units={"x": "ns"},
                     notes=["merged busy intervals per class; labels: dma=PORT_RUNNING_0/1, vector=INSTR_VECTOR",
                            "overlap = DMA and vector busy at the same time (latency hiding)"])


def overlap_bars(trace_report: dict) -> dict:
    cov = trace_report.get("coverage") or []
    if not cov:
        return _envelope("bars", "Latency hiding", "no coverage", {"categories": [], "series": []})
    c = cov[0]
    cats = ["windows", "DMA", "vector", "vector∩DMA", "mem stall", "lock stall"]
    vals = [c["windows"], c["dma"], c["vector"], c["overlap_vector_dma"], c["mem_stall"], c["lock_stall"]]
    return _envelope("bars", "Latency hiding / coverage", f"dispatch {c['dispatch']}, {c['span_cycles']} cycles",
                     {"categories": cats, "series": [{"name": "fraction of span", "values": vals}],
                      "y_label": "fraction of dispatch span"},
                     notes=["vector∩DMA is the part where memory and compute genuinely overlap",
                            "a low overlap with high DMA+vector means the streams serialize instead of hiding latency"])


def split_bars(split_report: dict) -> dict:
    """Per-stream traffic: bytes where measured, descriptor events on a second series."""
    rows = [r for r in split_report.get("streams", []) if r.get("stream")]
    if not rows:
        return _envelope("bars", "Array-edge traffic", "no streams", {"categories": [], "series": []})
    cats = [f"{r['stream']} ({r['direction']}:{r['channel']})" for r in rows]
    bytes_mb = [round((r.get("bytes_median") or 0) / 1e6, 3) for r in rows]
    events = [max(r.get("events") or [0]) for r in rows]
    series = [{"name": "measured bytes (MB)", "values": bytes_mb},
              {"name": "descriptor events / dispatch", "values": events}]
    return _envelope("bars", "Array-edge traffic",
                     "per shim channel, attributed by the design's route endpoints",
                     {"categories": cats, "series": series, "y_label": "MB (left) / events (right)"},
                     notes=["MM2S rows count descriptor tasks, so their byte bar is only there when "
                            "the memtile counters or a calibration supplied it",
                            "S2MM rows count objects: bytes = events x the design's object size"])


def split_series(split_report: dict) -> dict:
    """Per-dispatch traffic: descriptor events and bytes over the sampled dispatches."""
    rows = [r for r in split_report.get("streams", []) if r.get("stream") and r.get("events")]
    if not rows:
        return _envelope("line", "Array-edge traffic over dispatches", "no samples",
                         {"x": [], "series": []})
    longest = max(len(r["events"]) for r in rows)
    series = []
    for row in rows:
        label = f"{row['stream']} ({row['direction']}:{row['channel']})"
        series.append({"name": f"{label} events", "points": [[i, v] for i, v in enumerate(row["events"])]})
        if row.get("bytes"):
            series.append({"name": f"{label} bytes", "points": [[i, v / 1e6] for i, v in enumerate(row["bytes"])]})
    return _envelope("line", "Array-edge traffic over dispatches",
                     f"{len(rows)} stream(s), {longest} sampled dispatch(es)",
                     {"x": list(range(longest)), "series": series},
                     units={"x": "dispatch", "y": "events or MB"},
                     notes=["a flat line is the steady state; a spike at dispatch 0 is the warmup, "
                            "drop it with --skip-first"])


def timeline_classes(timeline_report: dict) -> dict:
    """Class time per kind of dispatch, with the port time as the second series."""
    kinds = timeline_report.get("kinds") or []
    cats, ms, port = [], [], []
    for kind in kinds:
        label = kind.get("label") or "dispatch"
        if kind.get("variant"):
            label = f"{label} v{kind['variant']}"
        for row in kind.get("classes") or []:
            cats.append(f"{row['class']} ({label})"[:64])
            ms.append(round(row.get("ms") or 0, 3))
            port.append(round(row.get("port_ms") or 0, 3))
    if not cats:
        return _envelope("bars", "Upstream timeline", "no class sampled",
                         {"categories": [], "series": []})
    return _envelope("bars", "Upstream timeline: time per class of segments",
                     f"{len(kinds)} kind(s), {len(cats)} class row(s)",
                     {"categories": cats,
                      "series": [{"name": "segment time (ms)", "values": ms},
                                 {"name": "port time (ms)", "values": port}],
                      "y_label": "ms per dispatch"},
                     notes=["classes are named by the code that started the segment; the port "
                            "series is the bytes' time at the configured DRAM rate",
                            "time the bytes do not explain is the gap between the two bars"])


def hierarchy_timeline(trace_report: dict) -> dict:
    """Dispatch -> tile -> class rows (depth/parent for collapsible rendering)."""
    hz = trace_report["clock"]["hz"]
    tracks = []
    for ai, act in enumerate(trace_report.get("activity", [])):
        run = act.get("run", 0)
        for d, info in act.items():
            if d == "run":
                continue
            did = int(d)
            lo, hi = info["span"]
            gid = f"r{run}-d{d}"
            tracks.append({"id": gid, "label": f"dispatch {d}", "depth": 0, "role": "group",
                           "parent": None, "intervals": []})
            tiles = (trace_report.get("activity_tiles") or [{}])[ai].get(d, {})
            if not tiles:
                tiles = {"2,0": info}
            for tile_key, tinfo in sorted(tiles.items()):
                tid = f"{gid}-t{tile_key}"
                tracks.append({"id": tid, "label": f"tile({tile_key})", "depth": 1, "role": "group",
                               "parent": gid, "intervals": []})
                win = [s for s in trace_report["slices"] if s.get("dispatch") == did
                       and s.get("tile") and f"{s['tile'][0]},{s['tile'][1]}" == tile_key]
                rows = [("windows", win and [{"id": f"{tid}-w{i}", "start": round((s["start_cycle"] - lo) / hz * 1e9, 3),
                                              "end": round((s["end_cycle"] - lo) / hz * 1e9, 3),
                                              "label": f"call {i}", "category": "window",
                                              "value": round(s["cycles"], 1)} for i, s in enumerate(win)])]
                for name, spans in tinfo.get("tracks", {}).items():
                    rows.append((name, [{"id": f"{tid}-{name}-{i}", "start": round(a / hz * 1e9, 3),
                                         "end": round(b / hz * 1e9, 3), "label": name,
                                         "category": {"dma": "dma", "vector": "vector",
                                                      "mem_stall": "mem_stall",
                                                      "lock_stall": "lock_stall"}.get(name, name),
                                         "value": round(b - a, 1)} for i, (a, b) in enumerate(spans)]))
                for name, ivs in rows:
                    if not ivs:
                        continue
                    tracks.append({"id": f"{tid}-{name}", "label": name, "depth": 2, "role": "row",
                                   "parent": tid, "intervals": ivs})
    end = max((i["end"] for t in tracks for i in t["intervals"]), default=0)
    return _envelope("timeline", "Hierarchical activity", "dispatch -> tile -> class",
                     {"tracks": tracks, "x_domain": [0, round(end, 3)], "x_label": "time (ns)"},
                     units={"x": "ns"},
                     notes=["depth=0 dispatch, 1 tile, 2 class; render groups collapsible",
                            "tile labels are mlir-aie trace packet ids"])


def host_device_timeline(trace_report: dict) -> dict:
    """Host dispatch spans vs device window spans on one ns axis."""
    h = trace_report.get("host") or []
    if not h:
        return _envelope("timeline", "Host vs device", "no host anchors", {"tracks": [], "x_domain": [0, 0]})
    base = min(x["submit_ns"] for x in h)
    tracks = [
        {"id": "host", "label": "host dispatch", "depth": 0, "role": "row", "intervals": [
            {"id": f"h{i}", "start": round((x["submit_ns"] - base) / 1000, 3),
             "end": round((x["return_ns"] - base) / 1000, 3), "label": f"dispatch {x['dispatch']}",
             "category": "dispatch", "value": round((x["return_ns"] - x["submit_ns"]) / 1000, 3)}
            for i, x in enumerate(h)]},
        {"id": "device", "label": "device windows", "depth": 0, "role": "row", "intervals": [
            {"id": f"d{i}", "start": round((x["device_start_ns"] - base) / 1000, 3),
             "end": round((x["device_end_ns"] - base) / 1000, 3), "label": f"dispatch {x['dispatch']}",
             "category": "window", "value": round((x["device_end_ns"] - x["device_start_ns"]) / 1000, 3)}
            for i, x in enumerate(h)]},
    ]
    gaps = []
    for i in range(1, len(h)):
        a, b = h[i - 1]["return_ns"], h[i]["submit_ns"]
        if b > a:
            gaps.append({"id": f"g{i}", "start": round((a - base) / 1000, 3),
                         "end": round((b - base) / 1000, 3), "label": "host gap",
                         "category": "suspect", "value": round((b - a) / 1000, 3)})
    if gaps:
        tracks.append({"id": "gap", "label": "host gap", "depth": 0, "role": "row", "intervals": gaps})
    end = max((i["end"] for t in tracks for i in t["intervals"]), default=0)
    return _envelope("timeline", "Host vs device", "host dispatch span vs device window span",
                     {"tracks": tracks, "x_domain": [0, round(end, 3)],
                      "x_label": "time from first submit (us)",
                      "host_stats": [{"dispatch": x["dispatch"],
                                      "wall_us": round(x.get("wall_ns", 0) / 1000, 3),
                                      "busy_us": round(x.get("device_busy_ns", 0) / 1000, 3),
                                      "tax_us": round(x.get("host_tax_ns", 0) / 1000, 3),
                                      "warmup": x.get("warmup", False)} for x in h]},
                     units={"x": "us"},
                     notes=["host span = perf_counter from submit to dispatch() return; the first dispatch also "
                            "contains context/PDI setup, and the span includes device wait, not only host tax",
                            "device span = first to last kernel window, anchored at submit",
                            "the gap row is host work between dispatches; output sync is outside this span"])


def bandwidth_lanes(trace_report: dict, *, bytes_per_call: int = 2048, channels: int = 1) -> dict:
    """Logical GB/s per 512-cycle bin, derived from windows x bytes/call (estimate)."""
    hz = trace_report["clock"]["hz"]
    panels = []
    for ln in trace_report.get("lanes", []):
        d = ln["dispatch"]
        wins = [s for s in trace_report["slices"] if s.get("dispatch") == d]
        span = ln["span_cycles"]
        bin_cycles = ln["bin_cycles"]
        nbin = len(ln["x"])
        gbps = []
        for j in range(nbin):
            x0, x1 = j * bin_cycles, min((j + 1) * bin_cycles, span)
            bytes_j = 0.0
            for s in wins:
                a, b = max(s["start_cycle"] - min(x["start_cycle"] for x in wins), x0),                        min(s["end_cycle"] - min(x["start_cycle"] for x in wins), x1)
                if b > a and s["cycles"] > 0:
                    bytes_j += bytes_per_call * (b - a) / s["cycles"]
            dt_s = (x1 - x0) / hz
            gbps.append(round(bytes_j / dt_s / 1e9, 3) if dt_s else 0.0)
        panels.append({"dispatch": d, "name": f"dispatch {d}",
                       "x": [round(x / hz * 1e9, 3) for x in ln["x"]],
                       "series": {"estimated_gbps": gbps}})
    peak = channels * 8.0 * hz / 1e9
    return _envelope("lanes", "Estimated bandwidth",
                     f"{bytes_per_call} B/call, {channels} channel(s), peak {peak:.2f} GB/s",
                     {"bin_cycles": trace_report["lanes"][0]["bin_cycles"] if trace_report.get("lanes") else 0,
                      "panels": panels, "peak_gbps": round(peak, 3),
                      "bytes_per_call": bytes_per_call, "channels": channels,
                      "basis": "window bytes distributed over window duration; logical traffic, not a DRAM counter"},
                     units={"x": "ns", "y": "GB/s (estimated)"},
                     notes=["derived from instrumented windows and bytes/call; NOT measured DRAM bandwidth",
                            "the dashed peak is 8 B/cyc per shim channel at 1.81 GHz"])


def bundle_table(sched: dict) -> dict:
    """Packaged VLIW bundles per loop: slot occupancy + instruction text."""
    loops = []
    for l in sched.get("loops", []):
        if not l.get("bundles"):
            continue
        full = l["function"]
        short = "km_gelu_lut" if "gelu_lut" in full else ("km_gelu_tab" if "gelu_tab" in full else full[:28])
        loops.append({"name": short, "function": full, "ii": l.get("ii"),
                      "bundles": l["bundles"]})
    return _envelope("bundle_table", "VLIW bundle sequence", f"{len(loops)} loop(s)",
                     {"loops": loops, "slot_order": ["lda", "ldb", "st", "vec", "mv", "alu", "lng"]},
                     notes=["one row per bundle in the scheduled loop body; stage = index % II",
                            "instructions are the compiler's final asm (post-RA), not a runtime PC trace",
                            "nopx/nopv/nopa/nopb are no-op slot fillers"])


def bundle_stream(stream: dict, sched: dict | None = None) -> dict:
    """Program-ordered VLIW stream with per-slot lanes and a loop-level CFG.

    Each function keeps the compiler's emission order; every bundle carries the
    occupancy of all seven issue slots, so a renderer can show the slots as
    parallel rows instead of collapsing them into one colored bar.  ``cfg`` holds
    one node per loop (or per whole function when the schedule report knows no
    loop) plus the order edges and a self edge annotated with the iteration
    count: selecting several nodes and concatenating their ``bundles`` answers
    "what does the issue pattern look like when these loops run back to back".
    """
    loops_meta: dict[str, dict] = {}
    for l in (sched or {}).get("loops", []):
        full = (l.get("function") or "").split("(")[0]
        loops_meta[full] = {"ii": l.get("ii"), "iters": l.get("effective_iters"),
                            "bound": l.get("bound"), "cycles": l.get("cycles")}

    def meta_for(name: str) -> dict:
        if name in loops_meta:
            return loops_meta[name]
        for k, v in loops_meta.items():
            if k.startswith(name) or name.startswith(k):
                return v
        return {}

    slot_order = ["lda", "ldb", "st", "vec", "mv", "alu", "lng"]
    functions, nodes = [], []
    offset = 0
    for f in stream.get("functions", []):
        name = f["name"]
        meta = meta_for(name)
        bundles = []
        for b in f["bundles"]:
            bundles.append({"index": offset + b["index"],
                            "slots": [int(b["slots"].get(s, 0)) for s in slot_order],
                            "nops": sum(1 for i in b["instructions"]
                                        if i.split()[0].lower().startswith("nop")),
                            "instructions": [i for i in b["instructions"]
                                             if not i.split()[0].lower().startswith("nop")]})
        lane_idx = {s: [offset + i for i, b in enumerate(f["bundles"])
                        if b["slots"].get(s, 0)] for s in slot_order}
        loops = [{"label": l["label"], "start": offset + l["start"],
                  "end": offset + l["end"], "bundles": l["bundles"]}
                 for l in stream.get("loops", []) if l["function"] == name]
        functions.append({"name": name, "start": offset, "count": len(bundles),
                          "ii": meta.get("ii"), "iters": meta.get("iters"),
                          "bound": meta.get("bound"), "cycles": meta.get("cycles"),
                          "loops": loops, "slot_lanes": lane_idx, "bundles": bundles})
        if loops and meta.get("ii"):
            for l in loops:
                nodes.append({"id": f"{name}:{l['label']}", "label": name,
                              "function": name, "block": l["label"],
                              "start": l["start"], "end": l["end"], "bundles": l["bundles"],
                              "ii": meta.get("ii"), "iters": meta.get("iters")})
        else:
            nodes.append({"id": name, "label": name, "function": name, "block": None,
                          "start": offset, "end": offset + len(bundles),
                          "bundles": len(bundles), "ii": meta.get("ii"),
                          "iters": meta.get("iters")})
        offset += len(bundles)

    edges = []
    for i, n in enumerate(nodes):
        if i + 1 < len(nodes):
            edges.append({"from": n["id"], "to": nodes[i + 1]["id"], "kind": "next"})
        if n["iters"] and n["iters"] > 1:
            edges.append({"from": n["id"], "to": n["id"], "kind": "loop", "iters": n["iters"]})
    return _envelope("bundle_stream", "VLIW bundle stream",
                     f"{len(functions)} function(s), {offset} bundles, {len(nodes)} CFG node(s)",
                     {"functions": functions, "cfg": {"nodes": nodes, "edges": edges},
                      "total_bundles": offset, "slot_order": slot_order,
                      "x_label": "bundle index (program order)"},
                     notes=["x is the compiler's own order: functions in .s order, bundles in emission order",
                            "slot_lanes[s] lists the bundle indexes where slot s issues, so slots can be rows",
                            "CFG nodes are loops (or whole functions without one); 'next' edges are program order, "
                            "'loop' edges carry the iteration count",
                            "static post-RA asm of the built object, not a runtime PC trace"])


def diagnostics(trace_report: dict) -> dict:
    items = []
    for w in trace_report.get("warnings", []):
        code = w.get("code", "")
        sev = "error" if code.startswith("E_") else ("warn" if code.startswith("W_") else "info")
        items.append({"severity": sev, "code": code, "detail": w.get("detail", "")})
    return _envelope("diagnostics", "Diagnostics", f"{len(items)} item(s)",
                     {"items": items},
                     notes=["W_* are actionable; I_* are provenance/context"])


def launches(trace_report: dict) -> dict:
    cols = [{"key": "dispatch", "label": "dispatch", "type": "int"},
            {"key": "span_us", "label": "span", "unit": "us", "type": "float"},
            {"key": "windows", "label": "windows", "type": "int"},
            {"key": "dma", "label": "DMA", "unit": "%", "type": "float"},
            {"key": "vector", "label": "vector", "unit": "%", "type": "float"},
            {"key": "overlap", "label": "overlap", "unit": "%", "type": "float"},
            {"key": "mem_stall", "label": "mem stall", "unit": "%", "type": "float"},
            {"key": "lock_stall", "label": "lock stall", "unit": "%", "type": "float"},
            {"key": "median_clean", "label": "median clean", "unit": "cycles", "type": "float"}]
    hz = trace_report["clock"]["hz"]
    rows = []
    for c in trace_report.get("coverage", []):
        d = c["dispatch"]
        wins = [s for s in trace_report["slices"] if s.get("dispatch") == d]
        clean = [s["cycles"] for s in wins if s["cycles"] <= 3 * min((x["cycles"] for x in wins), default=1)]
        rows.append({"dispatch": d, "span_us": round(c["span_cycles"] / hz * 1e6, 3),
                     "windows": len(wins),
                     "dma": round(c["dma"] * 100, 2), "vector": round(c["vector"] * 100, 2),
                     "overlap": round(c["overlap_vector_dma"] * 100, 2),
                     "mem_stall": round(c["mem_stall"] * 100, 2),
                     "lock_stall": round(c["lock_stall"] * 100, 2),
                     "median_clean": round(statistics.median(clean), 2) if clean else None})
    return _envelope("table", "Launches", f"{len(rows)} dispatch(es)",
                     {"columns": cols, "rows": rows},
                     notes=["selecting a row should zoom the timeline / lanes to that dispatch"])


def metric_lanes(trace_report: dict) -> dict:
    hz = trace_report["clock"]["hz"]
    panels = []
    for ln in trace_report.get("lanes", []):
        panels.append({"dispatch": ln["dispatch"],
                       "name": f"dispatch {ln['dispatch']}",
                       "x": [round(x / hz * 1e9, 3) for x in ln["x"]],
                       "series": {k: v for k, v in ln["series"].items()}})
    return _envelope("lanes", "Sampled metric lanes",
                     f"{len(panels)} dispatch(es), bin={trace_report['lanes'][0]['bin_cycles']} cycles"
                     if trace_report.get("lanes") else "no lanes",
                     {"bin_cycles": trace_report["lanes"][0]["bin_cycles"] if trace_report.get("lanes") else 0,
                      "panels": panels},
                     units={"x": "ns", "y": "busy fraction"},
                     notes=["fraction of each 512-cycle bin in which the class is busy",
                            "this is the XDNA analogue of Nsight's sampled GPU metrics lanes"])


def coverage_bars(rows: list[dict]) -> dict:
    return _envelope("bars", "Trace completeness", "expected = workers x 64 calls",
                     {"categories": [r["label"] for r in rows],
                      "series": [{"name": "expected", "values": [r["expected"] for r in rows]},
                                 {"name": "captured", "values": [r["captured"] for r in rows]}],
                      "y_label": "windows per dispatch"},
                     notes=["2 workers need --lateral; 8 workers are lossy"])
