#!/usr/bin/env python3
"""Export the measured artifacts as ``xdna.viz/v1`` JSON for the web dashboard.

Reads the raw reports/TSV produced by the verification runs, writes one file per
chart under docs/viz/data/ (plus a copy of the schema).  No renderer here.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from xdna_prof import analysis, asm
from xdna_pti import trace, viz

VIZ = Path("/tmp/viz")
OUT = Path("docs/viz")


def _median_tsv(path: Path) -> dict:
    rows = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        cores, sec, rep, us = line.split("\t")
        rows.setdefault((int(cores), sec), []).append(float(us))
    return {k: statistics.median(v) for k, v in rows.items()}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "data").mkdir(exist_ok=True)

    # 1-core trace report (regenerate from raw + meta so clean/suspect fields exist)
    raw = [f for f in sorted((VIZ / "trace_meta2").glob("*.json")) if not f.name.endswith(".meta.json")][0]
    meta = trace.load_meta(trace.meta_path(VIZ / "trace_meta2"))
    trep = trace.report([trace.load(raw)], command=["gelu", "1-core"], returncode=0,
                        out_dir=VIZ / "trace_meta2", config={"tiles": "all"}, meta=meta)
    (OUT / "data" / "trace_1core.json").write_text(json.dumps(trep, indent=2, sort_keys=True))

    for kind, fn in (("timeline", viz.trace_timeline), ("flame", viz.trace_flame),
                     ("histogram", viz.trace_histogram),
                     ("activity_timeline", viz.activity_timeline),
                     ("overlap", viz.overlap_bars),
                     ("hierarchy", viz.hierarchy_timeline),
                     ("diagnostics", viz.diagnostics),
                     ("launches", viz.launches),
                     ("lanes", viz.metric_lanes),
                     ("host", viz.host_device_timeline),
                     ("bandwidth", viz.bandwidth_lanes)):
        data = fn(trep)
        (OUT / "data" / f"trace_1core_{kind}.viz.json").write_text(json.dumps(data, indent=2, sort_keys=True))

    # pmode bars
    arms = [("default", json.loads((VIZ / "default.json").read_text())),
            ("turbo", json.loads((VIZ / "turbo.json").read_text()))]
    (OUT / "data" / "pmode.viz.json").write_text(json.dumps(viz.profile_bars(arms), indent=2, sort_keys=True))

    # VLIW stacked bars + SOL/roofline/bubble
    sched = json.loads(Path("/tmp/m1_gelu_sched.json").read_text())
    (OUT / "data" / "vliw.viz.json").write_text(json.dumps(viz.vliw_bars(sched), indent=2, sort_keys=True))
    an = analysis.analyze(sched, bytes_moved=2048, measured_cycles=334)
    model_sched = OUT / "data" / "model_gemm_sched.json"
    if model_sched.exists():
        mb = json.loads(model_sched.read_text())
        (OUT / "data" / "model_bundles.viz.json").write_text(
            json.dumps(viz.bundle_table(mb), indent=2, sort_keys=True))
    bundles_path = OUT / "data" / "gelu_bundles_sched.json"
    if bundles_path.exists():
        b = json.loads(bundles_path.read_text())
        (OUT / "data" / "gelu_bundles.viz.json").write_text(
            json.dumps(viz.bundle_table(b), indent=2, sort_keys=True))
    (OUT / "data" / "sol.viz.json").write_text(json.dumps(viz.sol_bars(an), indent=2, sort_keys=True))
    (OUT / "data" / "roofline.viz.json").write_text(json.dumps(viz.roofline(an), indent=2, sort_keys=True))
    (OUT / "data" / "bubble.viz.json").write_text(json.dumps(viz.bubble_bars(sched), indent=2, sort_keys=True))

    # readback line
    m = _median_tsv(VIZ / "overhead.tsv")
    base = m[(8, "off")]
    pts = [{"reads": 16, "overhead_us": round(m[(8, "window")] - base, 1)},
           {"reads": 24, "overhead_us": round(m[(8, "banks")] - base, 1)},
           {"reads": 32, "overhead_us": round(m[(8, "stalls")] - base, 1)}]
    slope = sum(p["reads"] * p["overhead_us"] for p in pts) / sum(p["reads"] ** 2 for p in pts)
    (OUT / "data" / "readback.viz.json").write_text(
        json.dumps(viz.readback_line(pts, fitted_us=round(slope, 1)), indent=2, sort_keys=True))

    # coverage bars
    rows = []
    for label, path, expected, per_run in (("1", VIZ / "trace_meta2.json", 64, True),
                                           ("2", VIZ / "tr_lateral.json", 128, False),
                                           ("4", VIZ / "h4z.json", 256, False),
                                           ("8", VIZ / "tr8_lat.json", 512, False),
                                           ("8 rotate", VIZ / "hrz.json", 512, False)):
        rep = json.loads(path.read_text())
        disp = len({s.get("dispatch", 0) for s in rep["slices"]}) or 1
        got = rep["summary"]["count"] // disp if per_run else rep["summary"]["count"]
        rows.append({"label": label, "expected": expected, "captured": got})
    (OUT / "data" / "coverage.viz.json").write_text(
        json.dumps(viz.coverage_bars(rows), indent=2, sort_keys=True))

    for asm_name, sched_name, out_name in (("gelu.s", "gelu_sched.json", "gelu_stream"),
                                           ("model_gemm.s", "model_gemm_sched.json", "model_stream")):
        asm_path = OUT / "data" / asm_name
        sched_path = OUT / "data" / sched_name
        if not asm_path.exists():
            continue
        stream = asm.bundle_stream(asm_path.read_text())
        sch = json.loads(sched_path.read_text()) if sched_path.exists() else None
        (OUT / "data" / f"{out_name}.viz.json").write_text(
            json.dumps(viz.bundle_stream(stream, sch), indent=2, sort_keys=True))

    # model (Qwen3-0.6B decode) trace.  With ``ARTLITE_PROFILE_WIN=tile`` the event
    # window fires every ~1000 cycles, so the report has ~57k windows and the
    # cycle-gap dispatch splitter fragments them into pseudo-dispatches: only the
    # host/tile/diagnostics views are exported, the per-window timelines are not
    # meaningful at that density (see docs/MODEL-PROBING.md).
    model_rep = Path("/tmp/viz/model_trace_rep.json")
    if model_rep.exists():
        m = json.loads(model_rep.read_text())
        (OUT / "data" / "model_trace_host.viz.json").write_text(
            json.dumps(viz.host_device_timeline(m), indent=2, sort_keys=True))
        (OUT / "data" / "model_trace_diagnostics.viz.json").write_text(
            json.dumps(viz.diagnostics(m), indent=2, sort_keys=True))
        tiles = m.get("tiles", [])
        (OUT / "data" / "model_trace_tiles.viz.json").write_text(json.dumps({
            "schema": "xdna.viz/v1", "kind": "table",
            "title": "Model trace tiles", "subtitle": f"{len(tiles)} tile(s), 1000-cycle event windows",
            "units": {"cycles": "cycles"}, "palette": viz.PALETTE,
            "notes": ["window = one event-window slice (ARTLITE_PROFILE_WIN), not a kernel call",
                      "tile labels are mlir-aie packet ids, not physical coordinates"],
            "payload": {
                "columns": [{"key": "col", "label": "col", "type": "int"},
                            {"key": "row", "label": "row", "type": "int"},
                            {"key": "windows", "label": "windows", "type": "int"},
                            {"key": "cycles_median", "label": "median", "unit": "cycles", "type": "float"},
                            {"key": "clean", "label": "clean", "type": "int"}],
                "rows": [{"col": t["col"], "row": t["row"], "windows": t["windows"],
                          "cycles_median": t["cycles_median"], "clean": t["clean"]} for t in tiles]},
        }, indent=2, sort_keys=True))

    (OUT / "schema.v1.json").write_text(
        (Path("src/xdna_prof/schemas/xdna.viz.v1.json")).read_text())
    print("wrote", sorted(p.name for p in (OUT / "data").glob("*.json")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
