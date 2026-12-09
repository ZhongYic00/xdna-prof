"""Trace mode (M2): artlite `.ttbin` -> Chromium JSON -> ``xdna.trace/v1``.

What M2 does here:
* runs the command with ``ARTLITE_PROFILE=trace`` and parses the converted JSON
* synthesizes kernel windows from ``INSTR_EVENT_0`` (B) to ``INSTR_EVENT_1`` (B)
* validates marker parity (an odd count means the shim lost the last packet)
* converts cycles to ns at the nominal clock *for display only* and marks the
  clock confidence low: the trace has no host anchor yet (a 64-byte run header
  in the C++ runtime is the missing piece; see the M2 notes)

``--rotate`` runs the command once per tile group (requires ``--tile-list``);
the artlite switch has no offset selector, so this is the only portable way to
cover more tiles than one routing pass allows.
"""

from __future__ import annotations

import json
import os
import re
import statistics
import subprocess
import tempfile
from pathlib import Path

from xdna_prof import machine as machine_mod

_SCHEMA = "xdna.trace/v1"
_TILE = re.compile(r"tile\s*\(?(\d+),\s*(\d+)\)?")

_ACTIVITY = {
    "dma": ("PORT_RUNNING_0", "PORT_RUNNING_1"),
    "vector": ("INSTR_VECTOR",),
    "mem_stall": ("MEMORY_STALL",),
    "lock_stall": ("LOCK_STALL",),
}


def _merge(spans):
    out = []
    for a, b in sorted(spans):
        if b <= a:
            continue
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _union_len(spans):
    return sum(b - a for a, b in _merge(spans))


def _inter_len(a, b):
    a, b = _merge(a), _merge(b)
    i = j = 0
    tot = 0.0
    while i < len(a) and j < len(b):
        lo, hi = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if hi > lo:
            tot += hi - lo
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return tot


def parse_events(events: list[dict]) -> dict:
    pid_to_tile = {}
    for e in events:
        if e.get("ph") == "M" and e.get("name") == "process_name":
            name = str(e.get("args", {}).get("name", ""))
            m = _TILE.search(name)
            if m:
                pid_to_tile[int(e["pid"])] = (int(m.group(1)), int(m.group(2)))

    headers = []
    for e in events:
        if e.get("ph") == "M" and e.get("name") == "xdna_run_header":
            headers.append(dict(e.get("args", {})))
    opens: dict[int, list[float]] = {}
    slices = []
    for e in events:
        if e.get("ph") != "B":
            continue
        pid = int(e.get("pid", 0))
        if e.get("name") == "INSTR_EVENT_0":
            opens.setdefault(pid, []).append(float(e["ts"]))
        elif e.get("name") == "INSTR_EVENT_1" and opens.get(pid):
            start = opens[pid].pop(0)
            tile = pid_to_tile.get(pid)
            slices.append({"tile": list(tile) if tile else None, "pid": pid,
                           "start_cycle": start, "end_cycle": float(e["ts"]),
                           "cycles": float(e["ts"]) - start})
    slices.sort(key=lambda s: (s["pid"], s["start_cycle"]))
    # Dispatches are separated by a host gap; kernel calls inside one dispatch are
    # ~333 cycles apart (gap ~40 cycles).  A 2000-cycle gap is a safe delimiter.
    dispatch = 0
    prev_end = None
    for s in slices:
        if prev_end is not None and s["start_cycle"] - prev_end > 2000:
            dispatch += 1
        s["dispatch"] = dispatch
        prev_end = s["end_cycle"]
    # Activity spans (DMA/vector/stalls) for the coverage model.  Pair B/E by
    # (pid, tid, name); keep the pid so per-tile tracks can be built too.
    raw_spans = {k: [] for k in _ACTIVITY}
    for group, names in _ACTIVITY.items():
        for name in names:
            opens = {}
            for e in events:
                key = (e.get("pid"), e.get("tid"))
                if e.get("name") == name and e.get("ph") == "B":
                    opens[key] = float(e["ts"])
                elif e.get("name") == name and e.get("ph") == "E" and key in opens:
                    raw_spans[group].append((opens.pop(key), float(e["ts"]), int(e.get("pid", 0))))

    bounds = {}
    for s_ in slices:
        d = s_.get("dispatch", 0)
        if d not in bounds:
            bounds[d] = [s_["start_cycle"], s_["end_cycle"]]
        bounds[d][0] = min(bounds[d][0], s_["start_cycle"])
        bounds[d][1] = max(bounds[d][1], s_["end_cycle"])

    def clipped(spans, lo, hi, pid=None):
        return [(max(a, lo), min(b, hi)) for a, b, ppid in spans
                if b > lo and a < hi and (pid is None or ppid == pid)]

    activity, activity_tiles, coverage, lanes = {}, {}, [], []
    lane_bin = 512
    for d, (lo, hi) in sorted(bounds.items()):
        span = hi - lo
        tracks = {g: [[round(a - lo, 1), round(b - lo, 1)] for a, b in _merge(clipped(sp, lo, hi))]
                  for g, sp in raw_spans.items()}
        activity[str(d)] = {"span": [round(lo, 1), round(hi, 1)], "tracks": tracks}

        per_tile = {}
        for pid, tile in sorted(pid_to_tile.items()):
            per_tile[f"{tile[0]},{tile[1]}"] = {
                "span": [round(lo, 1), round(hi, 1)],
                "tracks": {g: [[round(a - lo, 1), round(b - lo, 1)]
                               for a, b in _merge(clipped(sp, lo, hi, pid))]
                           for g, sp in raw_spans.items()},
            }
        activity_tiles[str(d)] = per_tile

        dma = [(a + lo, b + lo) for a, b in _merge(clipped(raw_spans["dma"], lo, hi))]
        vec = [(a + lo, b + lo) for a, b in _merge(clipped(raw_spans["vector"], lo, hi))]
        cov = {
            "dispatch": d,
            "span_cycles": round(span, 1),
            "windows": round(_union_len([(s_["start_cycle"], s_["end_cycle"]) for s_ in slices
                                        if s_.get("dispatch", 0) == d]) / span, 4),
            "dma": round(_union_len(dma) / span, 4),
            "vector": round(_union_len(vec) / span, 4),
            "mem_stall": round(_union_len(clipped(raw_spans["mem_stall"], lo, hi)) / span, 4),
            "lock_stall": round(_union_len(clipped(raw_spans["lock_stall"], lo, hi)) / span, 4),
            "overlap_vector_dma": round(_inter_len(dma, vec) / span, 4),
        }
        coverage.append(cov)

        # Sampled metric lanes: busy fraction per class in fixed cycle bins.
        nbin = max(1, int((span + lane_bin - 1) // lane_bin))
        series = {"windows": [], "dma": [], "vector": [], "mem_stall": [], "lock_stall": []}
        win = [(s_["start_cycle"] - lo, s_["end_cycle"] - lo) for s_ in slices
               if s_.get("dispatch", 0) == d]
        sources = {"windows": win,
                   **{g: [(a - lo, b - lo) for a, b in _merge(clipped(raw_spans[g], lo, hi))]
                      for g in ("dma", "vector", "mem_stall", "lock_stall")}}
        for name, ivs in sources.items():
            for j in range(nbin):
                x0, x1 = j * lane_bin, min((j + 1) * lane_bin, span)
                series[name].append(round(_inter_len(ivs, [(x0, x1)]) / (x1 - x0), 4))
        lanes.append({"dispatch": d, "bin_cycles": lane_bin, "span_cycles": round(span, 1),
                      "x": [j * lane_bin for j in range(nbin)], "series": series})

    return {"tiles": sorted(pid_to_tile.items()), "slices": slices,
            "headers": headers, "header": headers[-1] if headers else None,
            "activity": activity, "activity_tiles": activity_tiles,
            "coverage": coverage, "lanes": lanes}


def segment_by_meta(slices: list[dict], meta: dict | None,
                    packet_bytes: int = 32) -> tuple[list[int], str] | None:
    """Per-dispatch window counts from the run header's cumulative trace packet counts.

    The trace region is cumulative: each dispatch appends its packets.  The meta records
    how many packets each per-column write window holds after every dispatch, so the
    deltas give the exact number of packets - and therefore windows - per dispatch.
    Returns (counts, source) or None when the meta cannot produce a matching split.
    """
    runs = (meta or {}).get("runs") or []
    counted = [r for r in runs if r.get("windows_total") is not None]
    if runs and len(counted) >= max(1, len(runs) // 2) and runs[-1].get("windows_total") is not None:
        # Exact: each dispatch's dump was parsed, so the growth is its window count.
        prev = 0
        counts = []
        for r in runs:
            # Runs before the counting started have no total: they hold nothing yet.
            total = int(r["windows_total"]) if r.get("windows_total") is not None else prev
            counts.append(max(0, total - prev))
            prev = max(prev, total)
        if sum(counts) == len(slices):
            return counts, "meta_windows_total"
        return None
    if not runs or any("trace_bytes" not in r for r in runs):
        return None
    prev = 0
    counts = []
    for r in runs:
        wins = r.get("trace_windows") or []
        if wins:
            # Per-column write windows, each counting trace packets: the packets of one
            # dispatch are the sum of each window's growth, so a multi-column trace still
            # divides exactly, and two packets are one kernel window.
            prev_w = (runs[runs.index(r) - 1].get("trace_windows") or []) if runs.index(r) else []
            grew = sum(max(0, w - (prev_w[i] if i < len(prev_w) else 0)) for i, w in enumerate(wins))
            counts.append(grew // 2)
            continue
        used = int(r.get("trace_bytes") or 0)
        counts.append(max(0, (used - prev)) // (2 * packet_bytes))  # (event0 + event1 per window)
        prev = max(prev, used)
    if sum(counts) != len(slices):
        return None
    return counts, "meta_trace_bytes"


def trace_truncated(meta: dict | None, trace_size: int | None) -> bool:
    """Whether the trace region filled up: every later dispatch then reports the same size."""
    runs = (meta or {}).get("runs") or []
    sizes = [int(r.get("trace_bytes") or 0) for r in runs]
    if not sizes:
        return False
    last = max(sizes)
    if trace_size and last >= int(trace_size):
        return True
    return len(sizes) > 2 and sizes[-1] == sizes[-2] != 0


def _summary(slices: list[dict], hz: int) -> dict:
    if not slices:
        return {"count": 0, "min": None, "median": None, "max": None, "total_cycles": 0,
                "total_ns": 0, "clean": 0, "suspect": 0, "median_clean": None}
    cyc = [s["cycles"] for s in slices]
    total = sum(cyc)
    lo = min(cyc)
    suspect = [c for c in cyc if c > 3 * lo]
    clean = [c for c in cyc if c <= 3 * lo]
    return {
        "count": len(cyc),
        "min": lo,
        "median": statistics.median(cyc),
        "max": max(cyc),
        "total_cycles": round(total, 1),
        "total_ns": round(total / hz * 1e9, 1),
        "clean": len(clean),
        "suspect": len(suspect),
        "median_clean": statistics.median(clean) if clean else None,
    }


def report(parsed_runs: list[dict], *, command: list[str] | None, returncode: int | None,
           out_dir: str | Path, config: dict, meta: dict | None = None,
           warnings: list[dict] | None = None) -> dict:
    machine = machine_mod.load()
    hz = int(machine["clock_hz"])
    slices = []
    for run_idx, parsed in enumerate(parsed_runs):
        for s in parsed["slices"]:
            slices.append({"run": run_idx, **s})

    seg = segment_by_meta(slices, meta) if len({s.get("run", 0) for s in slices}) == 1 else None
    dispatch_source = "cycle_gap"
    if seg is not None:
        counts, dispatch_source = seg
        ordered = sorted(slices, key=lambda s: s["start_cycle"])
        i = 0
        for d, n in enumerate(counts):
            for s in ordered[i:i + n]:
                s["dispatch"] = d
            i += n
        slices = ordered

    per_tile = {}
    for s in slices:
        key = (s.get("run", 0), *(tuple(s["tile"]) if s["tile"] else (-1, -1)))
        per_tile.setdefault(key, []).append(s["cycles"])
    tiles = []
    for key, vals in sorted(per_tile.items()):
        if key[1:] == (-1, -1):
            continue
        lo = min(vals) if vals else 0
        clean = [v for v in vals if v <= 3 * lo] if lo else vals
        tiles.append({"run": key[0], "col": key[1], "row": key[2],
                      "windows": len(vals), "clean": len(clean),
                      "cycles_median": round(statistics.median(clean), 2) if clean else None,
                      "cycles_min": round(lo, 2) if vals else None,
                      "cycles_max": round(max(vals), 2) if vals else None})

    warns = list(warnings or [])
    header = (parsed_runs[0].get("header") if parsed_runs else None)
    if dispatch_source == "cycle_gap":
        warns.append({"code": "W_DISPATCH_GUESS",
                      "detail": "dispatches were split by cycle gaps: the trace buffer filled up or the run "
                                "header has no per-dispatch byte counts, so per-dispatch rows are approximate"})
    if meta is None and header:
        meta = {"runs": [{"seq": header.get("seq"), "t0_ns": header.get("t0_ns"),
                          "t1_ns": header.get("t1_ns", header.get("t0_ns"))}],
                "clock_hz": header.get("clock_hz"), "from_header": True}
    clock = {"source": "tile_cycles", "hz": hz, "ns_per_cycle": round(1e9 / hz, 4),
             "confidence": "low", "anchor": None}
    if meta and meta.get("runs") and slices:
        runs = meta["runs"]
        meta_hz = int(meta.get("clock_hz") or hz)
        anchors = []
        for d, run in enumerate(runs):
            first = min((s_["start_cycle"] for s_ in slices if s_.get("dispatch", 0) == d), default=None)
            last = max((s_["end_cycle"] for s_ in slices if s_.get("dispatch", 0) == d), default=None)
            if first is None or last is None:
                continue
            pred_end = int(run["t0_ns"]) + (last - first) / meta_hz * 1e9
            residual = abs(pred_end - run["t1_ns"]) / 1000
            anchors.append({"dispatch": d, "t0_ns": int(run["t0_ns"]),
                            "return_ns": int(run.get("t1_ns", run["t0_ns"])),
                            "busy_ns": int(run.get("busy_ns") or 0),
                            "first_cycle": first, "predicted_end_ns": int(pred_end),
                            "host_overhead_us": round(residual, 2)})
        worst = max((a["host_overhead_us"] for a in anchors), default=0.0)
        clock = {
            "source": "tile_cycles+bo_header" if meta.get("from_header") else "tile_cycles+per_dispatch_anchor",
            "hz": meta_hz,
            "ns_per_cycle": round(1e9 / meta_hz, 4),
            "anchors": anchors, "host_overhead_us": round(worst, 2),
            "confidence": "high",
        }
        warns.append({"code": "I_CLOCK_ANCHOR",
                      "detail": f"t0 from the artlite meta sidecar; host overhead after the last window "
                                f"up to {worst:.1f} us (sync), not clock error"})

    counts = [t["windows"] for t in tiles]
    if len(counts) > 1 and max(counts) > 2 * min(counts):
        warns.append({"code": "W_TRACE_IMBALANCE",
                      "detail": f"captured windows per trace tile vary {min(counts)}..{max(counts)}; "
                                "multi-worker traces drop packets (<=4 southbound streams)"})
    summ = _summary(slices, hz)
    if summ["suspect"]:
        warns.append({"code": "W_SUSPECT_PAIRING",
                      "detail": f"{summ['suspect']}/{summ['count']} windows exceed 3x the shortest: a dropped "
                                "INSTR_EVENT_1 pairs the next event; those are excluded from median_clean"})
    warns.append({"code": "W_TRACE_TILE_LABELS",
                  "detail": "col,row are mlir-aie trace-tile ids (packet ids), not the design's physical tiles; "
                            "rotate runs reuse the same label"})
    if slices and len(slices) % 2 == 1:
        warns.append({"code": "W_TAIL_PARITY",
                      "detail": "odd window count: the shim writes 32 B packets in 64 B bursts; "
                                "the last packet of a run can stay in the DMA"})
    if not (meta and meta.get("runs") and "anchors" in clock):
        warns.append({"code": "W_NO_RUN_HEADER",
                      "detail": "no per-run (seq, t0_host_ns) sidecar: timestamps are not anchored to the host clock"})
        warns.append({"code": "W_CLOCK_UNANCHORED",
                      "detail": "cycles converted at the nominal clock for display only; confidence=low"})

    host = []
    for a in clock.get("anchors", []):
        d = a["dispatch"]
        wins = [s_ for s_ in slices if s_.get("dispatch", 0) == d]
        wall_ns = max(0, a["return_ns"] - a["t0_ns"])
        busy_ns = max(0, min(wall_ns, a.get("busy_ns", 0)))
        host.append({
            "dispatch": d,
            "submit_ns": a["t0_ns"],
            "return_ns": a["return_ns"],
            "device_start_ns": a["t0_ns"],
            "device_end_ns": a["predicted_end_ns"],
            "wall_ns": wall_ns,
            "device_busy_ns": busy_ns,
            "host_tax_ns": max(0, wall_ns - busy_ns),
            "host_before_us": None if not host else round((a["t0_ns"] - host[-1]["return_ns"]) / 1000, 2),
            "windows": len(wins),
            "warmup": d == 0,
        })

    kernels = []
    for d in sorted({s_["dispatch"] for s_ in slices}):
        w = [s_ for s_ in slices if s_["dispatch"] == d]
        cyc = [s_["cycles"] for s_ in w]
        if not cyc:
            continue
        lo = min(cyc)
        clean = [c for c in cyc if c <= 3 * lo]
        kernels.append({
            "dispatch": d,
            "windows": len(w),
            "tiles": sorted({f"{s_['tile'][0]},{s_['tile'][1]}" for s_ in w if s_.get("tile")}),
            "total_cycles": round(sum(cyc), 1),
            "median_cycles": round(statistics.median(clean or cyc), 1),
            "min_cycles": round(lo, 1),
            "max_cycles": round(max(cyc), 1),
            "mean_cycles": round(sum(cyc) / len(cyc), 1),
        })

    return {
        "schema": _SCHEMA,
        "mode": "trace",
        "kernels": kernels,
        "env": {
            "tool": "xdna-prof/0.1.0",
            "machine": {"schema": machine["schema"], "name": machine.get("name"), "clock_hz": hz},
            "config": config,
        },
        "run": {"command": command, "returncode": returncode, "out_dir": str(out_dir),
                "runs": len(parsed_runs)},
        "tiles": tiles,
        "slices": slices,
        "coverage": [{"run": i, **c} for i, p in enumerate(parsed_runs) for c in p.get("coverage", [])],
        "activity": [{"run": i, **p.get("activity", {})} for i, p in enumerate(parsed_runs)],
        "activity_tiles": [{"run": i, **p.get("activity_tiles", {})} for i, p in enumerate(parsed_runs)],
        "lanes": [{"run": i, **l} for i, p in enumerate(parsed_runs) for l in p.get("lanes", [])],
        "summary": _summary(slices, hz),
        "clock": clock,
        "dispatch_source": dispatch_source,
        "host": host,
        "warnings": warns,
    }


def trace_env(*, size: int, tiles: str, out_dir: str | Path,
              lateral: bool = False, distribute: bool = False) -> dict[str, str]:
    env = {
        "ARTLITE_PROFILE": "trace",
        "ARTLITE_PROFILE_TRACE_SIZE": str(size),
        "ARTLITE_PROFILE_TILES": tiles,
        "ARTLITE_PROFILE_DIR": str(out_dir),
    }
    if lateral:
        env["ARTLITE_PROFILE_LATERAL"] = "1"
    if distribute:
        env["ARTLITE_PROFILE_DISTRIBUTE"] = "1"
    return env


def run(command: list[str], *, size: int, tiles: str = "all", out_dir: str | Path,
        timeout_s: float | None = None, lateral: bool = False,
        distribute: bool = False) -> tuple[int, list[Path]]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update(trace_env(size=size, tiles=tiles, out_dir=out,
                         lateral=lateral, distribute=distribute))
    proc = subprocess.run(command, env=env, timeout=timeout_s)
    files = [f for f in sorted(out.glob("*.json")) if not f.name.endswith(".meta.json")]
    return proc.returncode, files


def load(path: str | Path) -> dict:
    return parse_events(json.loads(Path(path).read_text(encoding="utf-8")))


def to_perfetto(rep: dict) -> list[dict]:
    """Chromium/Perfetto JSON: one process per tile, one X slice per window."""
    hz = rep["clock"]["hz"]
    tiles = {(t["col"], t["row"]): i for i, t in enumerate(rep.get("tiles", []))}
    t0 = min(s["start_cycle"] for s in rep["slices"]) if rep["slices"] else 0
    anchor = int((rep.get("clock") or {}).get("anchor_ns") or 0)
    out = []
    for i, t in enumerate(rep.get("tiles", [])):
        out.append({"name": "process_name", "ph": "M", "pid": i,
                    "args": {"name": f"tile({t['col']},{t['row']})"}})
        out.append({"name": "thread_name", "ph": "M", "pid": i, "tid": 0,
                    "args": {"name": "windows"}})
    for s in rep["slices"]:
        pid = tiles.get(tuple(s["tile"]), 0) if s.get("tile") else 0
        ts = anchor + (s["start_cycle"] - t0) / hz * 1e9
        dur = s["cycles"] / hz * 1e9
        out.append({"name": "window", "cat": "npu_window", "ph": "X", "pid": pid, "tid": 0,
                    "ts": round(ts, 3), "dur": round(dur, 3),
                    "args": {"dispatch": s.get("dispatch"),
                             "cycles": round(s["cycles"], 2)}})
    return out


def meta_path(out_dir: str | Path) -> Path | None:
    files = sorted(Path(out_dir).glob("*.meta.json"))
    return files[-1] if files else None


def load_meta(path: str | Path | None) -> dict | None:
    if not path:
        return None
    return json.loads(Path(path).read_text(encoding="utf-8"))


def default_out_dir() -> Path:
    return Path(tempfile.mkdtemp(prefix="xdna-trace-"))
