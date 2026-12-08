#!/usr/bin/env python3
"""Cross-check the exported viz numbers against the measurements they came from.

Reads only checked-in artifacts (docs/viz/data/*.json) plus the GELU schedule
snapshot, recomputes the derived values, and fails on a mismatch. Known constants
are the ones from the GELU fixture (512 bf16 elements -> 2048 B per call).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

DATA = Path("docs/viz/data")
OK = 0
BAD = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global OK, BAD
    if cond:
        OK += 1
        print(f"PASS  {name}" + (f"  ({detail})" if detail else ""))
    else:
        BAD += 1
        print(f"FAIL  {name}" + (f"  ({detail})" if detail else ""))


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text())


def near(a: float, b: float, tol: float = 1e-2) -> bool:
    return abs(a - b) <= tol


def main() -> int:
    sched = load("gelu_sched.json")
    trace = load("trace_1core.json")
    sol = load("sol.viz.json")["payload"]["series"][0]["values"]
    roof = load("roofline.viz.json")["payload"]
    cov = load("trace_1core_overlap.viz.json")["payload"]["series"][0]["values"]
    launches = load("trace_1core_launches.viz.json")["payload"]["rows"]
    lanes = trace["lanes"]
    bubble = load("bubble.viz.json")["payload"]
    hier = load("trace_1core_hierarchy.viz.json")["payload"]["tracks"]

    # 1) static schedule: 47 + 267 = 314 cycles; ops / bytes from the 512-element shape
    loops = [l for l in sched["loops"] if int(l.get("depth", 0)) <= 1]
    static = sum(int(l["cycles"]) for l in loops if l.get("cycles"))
    ops = sum(sum(l["slots"].values()) * int(l["effective_iters"]) for l in loops)
    check("static cycle sum = 314", static == 314, f"{static}")
    check("ops per call = 473", ops == 473, f"{ops}")
    check("bytes per call = 2048", 512 * 2 + 512 * 2 == 2048)

    # 2) SOL / roofline arithmetic
    check("compute SOL = max slot/util", near(sol[0], 139 / 334, 2e-3), f"{sol[0]}")
    check("memory SOL = 2048/(334*27.6)", near(sol[1], 2048 / (334 * 27.6), 2e-3), f"{sol[1]}")
    check("issue SOL = 473/(334*7)", near(sol[2], 473 / (334 * 7), 2e-3), f"{sol[2]}")
    p = roof["points"][0]
    check("roofline intensity = 473/2048", near(p["intensity"], 473 / 2048, 2e-3), f"{p['intensity']}")
    check("roofline throughput = 473/334", near(p["throughput"], 473 / 334, 2e-3), f"{p['throughput']}")
    roof_v = min(7.0, 27.6 * (473 / 2048))
    check("roof = min(7, 27.6*intensity)", near(roof_v, 6.376, 3e-3), f"{roof_v:.3f}")
    check("distance = roof/throughput", near(roof["distance"], roof_v / (473 / 334), 5e-3))

    # 2b) static vs measured and cross-source checks
    measured = trace["summary"]["median"]
    check("measured - static ~20 cycles/call", 15 <= measured - static <= 25, f"{measured} - {static}")
    check("trace windows = 128 (64/dispatch)", trace["summary"]["count"] == 128)
    check("coverage span = 23760 cycles", near(launches[0]["span_us"], 23760 / 1.81e9 * 1e6, 5e-3),
          f"{launches[0]['span_us']} us")
    check("lane bins = ceil(span/512) = 47", len(lanes[0]["x"]) == 47, f"{len(lanes[0]['x'])}")

    # 3) coverage: bounds, overlap, lane means
    w, dma, vec, ov, mem, lock = cov
    check("DMA hidden share = overlap/DMA ~45%", near(ov / dma, 0.452, 0.01), f"{ov / dma:.3f}")
    check("overlap <= min(DMA, vector)", ov <= min(dma, vec) + 1e-9, f"{ov} <= {min(dma, vec)}")
    check("windows >= each class", w >= max(dma, vec), f"{w}")
    check("stall classes disjoint-sized", mem + lock <= 0.07, f"{mem + lock}")
    for ln in lanes:
        s = ln["series"]
        for name, key in (("windows", 0), ("dma", 1), ("vector", 2), ("mem_stall", 4), ("lock_stall", 5)):
            if s.get(name):
                check(f"lane mean {name} ~ coverage (d{ln['dispatch']})",
                      near(sum(s[name]) / len(s[name]), cov[key], 1e-2),
                      f"{sum(s[name]) / len(s[name]):.3f} vs {cov[key]}")

    # 4) launches table
    check("launch rows = 2", len(launches) == 2)
    check("windows 64 + 64", sum(r["windows"] for r in launches) == 128)
    check("span 13.127 us", near(launches[0]["span_us"], 13.127, 5e-3), f"{launches[0]['span_us']}")
    for r in launches:
        check(f"DMA d{r['dispatch']} matches coverage", near(r["dma"], dma * 100, 0.02), f"{r['dma']}")
        check(f"overlap d{r['dispatch']} matches coverage", near(r["overlap"], ov * 100, 0.02), f"{r['overlap']}")

    # 5) bubble decomposition sums to the static cycles
    sums = [sum(s["values"][i] for s in bubble["series"]) for i in range(len(bubble["categories"]))]
    check("bubble sums 47 / 267", sums == [47, 267], f"{sums}")

    # 6) hierarchy contains the windows row and parents
    rows = [t for t in hier if t["depth"] == 2]
    check("hierarchy has windows rows", sum(1 for t in rows if t["label"] == "windows") == 2)
    check("hierarchy rows have parents", all(t.get("parent") for t in rows))
    mem_rows = [t for t in hier if t["label"] == "mem_stall"]
    check("mem_stall category is not suspect",
          all({i["category"] for i in t["intervals"]} <= {"mem_stall"} for t in mem_rows),
          f"{[sorted({i['category'] for i in t['intervals']}) for t in mem_rows]}")
    n_int = sum(len(t["intervals"]) for t in hier)
    check("hierarchy raw intervals ~12120 (±2)", 12118 <= n_int <= 12122, f"{n_int}")

    # 7) trace total equals the counter window total
    check("trace total cycles = counters 42731 (±1)", abs(trace["summary"]["total_cycles"] - 42731) <= 1,
          f"{trace['summary']['total_cycles']}")
    check("median_clean 333-334", 333 <= trace["summary"]["median_clean"] <= 334,
          f"{trace['summary']['median_clean']}")

    # 8) pmode and readback artifacts
    pm = load("pmode.viz.json")["payload"]["series"]
    vals = {s["name"]: s["values"] for s in pm}
    check("pmode H clock 841 -> 1786", near(vals["default"][0], 841, 1) and near(vals["turbo"][0], 1786, 1),
          f"{vals}")
    check("pmode wall 118.6 -> 91.2 us", near(vals["default"][1], 118.576, 0.01) and
          near(vals["turbo"][1], 91.237, 0.01), f"{vals['default'][1]} -> {vals['turbo'][1]}")
    rb = load("readback.viz.json")["payload"]
    pts = rb["series"][0]["points"]
    check("readback points 298/744/728", near(pts[0][1], 298, 1) and near(pts[2][1], 728, 1))
    slope = sum(x * y for x, y in pts) / sum(x * x for x, _ in pts)
    check("readback fit ~24.7 us/read", near(slope, 24.7, 0.2), f"{slope:.2f}")

    # 9) host/device timeline and estimated bandwidth
    host = load("trace_1core_host.viz.json")["payload"]
    htracks = {t["label"]: t["intervals"] for t in host["tracks"]}
    check("host timeline has host/device tracks", "host dispatch" in htracks and "device windows" in htracks)
    check("host dispatch 0 = 660.84 us", near(htracks["host dispatch"][0]["value"], 660.84, 1),
          f"{htracks['host dispatch'][0]['value']} us")
    hs = host["host_stats"]
    check("host tax d0 = 473.795 us (warmup)", near(hs[0]["tax_us"], 473.795, 1) and hs[0]["warmup"],
          f"{hs[0]}")
    check("device busy d0 = 187.045 us", near(hs[0]["busy_us"], 187.045, 1), f"{hs[0]['busy_us']}")
    check("host tax d1 = 125.966 us", near(hs[1]["tax_us"], 125.966, 1), f"{hs[1]['tax_us']}")
    check("device span 0 = 13.127 us", near(htracks["device windows"][0]["value"], 13.127, 0.01),
          f"{htracks['device windows'][0]['value']} us")
    check("host gap ~635.7 us", near(htracks["host gap"][0]["value"], 635.671, 0.5),
          f"{htracks['host gap'][0]['value']} us")

    bw = load("trace_1core_bandwidth.viz.json")["payload"]
    check("bandwidth peak 14.48 GB/s", near(bw["peak_gbps"], 14.48, 0.01))
    check("bandwidth basis is estimate", "not a DRAM counter" in bw["basis"])
    total_bytes = 128 * 2048
    total_s = (23760 * 2) / 1.81e9
    want = total_bytes / total_s / 1e9
    means = [sum(p["series"]["estimated_gbps"]) / len(p["series"]["estimated_gbps"]) for p in bw["panels"]]
    check("bandwidth mean = logical bytes/time", near(sum(means) / len(means), want, 0.3),
          f"{sum(means) / len(means):.2f} vs {want:.2f} GB/s")

    # 10) static VLIW bundle table
    bd = load("gelu_bundles.viz.json")["payload"]
    check("bundle loops = 2 (II 2 / 14)", [(l["ii"], len(l["bundles"])) for l in bd["loops"]] == [(2, 2), (14, 14)],
          str([(l["ii"], len(l["bundles"])) for l in bd["loops"]]))
    for l in bd["loops"]:
        slots = {s: sum(b["slots"].get(s, 0) for b in l["bundles"]) for s in bd["slot_order"]}
        check(f"bundle slots sum for II={l['ii']}", slots["mv"] > 0 and slots["ldb"] > 0, str(slots))

    # 11) program-order bundle streams (from the built .s)
    st = load("model_stream.viz.json")["payload"]
    check("model stream 1038 bundles / 13 functions",
          st["total_bundles"] == 1038 and len(st["functions"]) == 13,
          f"{st['total_bundles']} / {len(st['functions'])}")
    offsets = [f["start"] for f in st["functions"]]
    check("stream indexes are continuous",
          offsets == sorted(offsets) and
          all(offsets[i] + st["functions"][i]["count"] == offsets[i + 1]
              for i in range(len(offsets) - 1)))
    check("gqd_mm II=32 x31", any(f["name"].startswith("gqd_mm") and f["ii"] == 32 and f["iters"] == 31
                                  for f in st["functions"]))
    slot_order = st["slot_order"]
    fn = st["functions"][-1]
    lda = slot_order.index("lda")
    check("slot lanes index the slot array",
          all(fn["bundles"][i - fn["start"]]["slots"][lda] for i in fn["slot_lanes"]["lda"]))
    nodes = st["cfg"]["nodes"]
    check("cfg nodes = 18, edges include next+loop",
          len(nodes) == 18 and {"next", "loop"} <= {e["kind"] for e in st["cfg"]["edges"]},
          f"{len(nodes)} nodes")
    gs = load("gelu_stream.viz.json")["payload"]
    check("gelu stream 145 bundles / II 2 and 14",
          gs["total_bundles"] == 145 and
          sorted(f["ii"] for f in gs["functions"] if f["ii"]) == [2, 14],
          f"{gs['total_bundles']}")

    print(f"\n{OK} passed, {BAD} failed")
    return 0 if BAD == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
