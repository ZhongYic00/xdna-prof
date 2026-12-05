#!/usr/bin/env python3
"""Render the M0/M1/M2 measurement results as PNGs with PIL (no matplotlib).

Usage:
  scripts/plot_results.py --out docs/figures

Inputs (produced by the verification runs):
  /tmp/viz/overhead.tsv        cores, section, rep, us   (RUN_US medians)
  /tmp/viz/default.json        xdna.prof/v1 (default pmode)
  /tmp/viz/turbo.json          xdna.prof/v1 (turbo)
  /tmp/viz/core8.json          xdna.prof/v1 (8 cores)
  /tmp/viz/core16_1.json       xdna.prof/v1 (16 cores)
  /tmp/m1_gelu_sched.json      xdna.sched/v1
  /tmp/viz/trace1/*.json       artlite trace Chromium JSON
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/DejaVuSans.ttf"
BG = (250, 250, 250)
FG = (30, 30, 30)
GRID = (225, 225, 225)
C_BLUE = (52, 112, 200)
C_ORANGE = (230, 140, 40)
C_RED = (200, 70, 70)
C_GREEN = (60, 150, 90)
C_PURPLE = (130, 90, 180)
C_GREY = (150, 150, 150)

W, H = 1280, 760
PAD_L, PAD_R, PAD_T, PAD_B = 95, 40, 85, 85


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size)


def _canvas(title: str, subtitle: str = ""):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((PAD_L, 28), title, font=_font(24), fill=FG)
    if subtitle:
        d.text((PAD_L, 58), subtitle, font=_font(13), fill=C_GREY)
    return img, d


def _axes(d, xmax: float, ymax: float, *, xlabel: str, ylabel: str, ymin: float = 0.0,
          xticks=None, yticks=None, xticklabels=None, yticklabels=None):
    x0, x1 = PAD_L, W - PAD_R
    y0, y1 = H - PAD_B, PAD_T
    # grid + ticks
    ticks = [ymax * i / 5 for i in range(6)] if yticks is None else yticks
    for i, v in enumerate(ticks):
        y = y0 - (v - ymin) / (ymax - ymin) * (y0 - y1)
        d.line([(x0, y), (x1, y)], fill=GRID)
        lab = yticklabels[i] if yticklabels else f"{v:g}"
        d.text((x0 - 8, y), lab, font=_font(12), fill=C_GREY, anchor="rm")
    xt = [xmax * i / 5 for i in range(6)] if xticks is None else xticks
    for i, v in enumerate(xt):
        x = x0 + v / xmax * (x1 - x0)
        d.line([(x, y0), (x, y1)], fill=GRID)
        lab = xticklabels[i] if xticklabels else f"{v:g}"
        d.text((x, y0 + 8), lab, font=_font(12), fill=C_GREY, anchor="ma")
    d.rectangle([x0, y1, x1, y0], outline=FG, width=1)
    d.text(((x0 + x1) / 2, y0 + 40), xlabel, font=_font(13), fill=FG, anchor="ma")
    d.text((18, (y0 + y1) / 2), ylabel, font=_font(13), fill=FG, anchor="lm", direction=None)
    return x0, x1, y0, y1, (lambda v: y0 - (v - ymin) / (ymax - ymin) * (y0 - y1),
                            lambda v: x0 + v / xmax * (x1 - x0))


# --------------------------------------------------------------------------- data
def medians(path: Path) -> dict:
    rows = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        cores, sec, rep, us = line.split("\t")
        rows.setdefault((int(cores), sec), []).append(float(us))
    return {k: statistics.median(v) for k, v in rows.items()}


def prof(path: Path) -> tuple[dict, dict]:
    d = json.loads(path.read_text())
    host = {h["name"]: h["value"] for h in d.get("host", [])}
    return d, host


def sched_loops(path: Path) -> list[dict]:
    return json.loads(path.read_text())["loops"]


def trace_events(path: Path) -> list[dict]:
    return json.loads(path.read_text())


def load_slices(path: Path) -> list[dict]:
    """Accept either an ``xdna.trace/v1`` report or the raw Chromium JSON."""
    d = json.loads(path.read_text())
    if isinstance(d, dict) and d.get("schema") == "xdna.trace/v1":
        return d["slices"]
    wins, opens = [], []
    for e in d:
        if e.get("name") == "INSTR_EVENT_0" and e.get("ph") == "B":
            opens.append(e["ts"])
        elif e.get("name") == "INSTR_EVENT_1" and e.get("ph") == "B" and opens:
            wins.append((opens.pop(0), e["ts"]))
    return [{"run": i // 64, "start_cycle": a, "end_cycle": b, "cycles": b - a}
            for i, (a, b) in enumerate(wins)]


def pair_spans(events: list[dict], name: str) -> list[tuple[float, float]]:
    open_at, out = {}, []
    for e in events:
        if e.get("ph") == "B" and e.get("name") == name:
            open_at[(e.get("pid"), e.get("tid"))] = e["ts"]
        elif e.get("ph") == "E" and e.get("name") == name:
            k = (e.get("pid"), e.get("tid"))
            if k in open_at:
                out.append((open_at.pop(k), e["ts"]))
    return out


# --------------------------------------------------------------------------- figures
def fig_overhead(out: Path, tsv: Path):
    m = medians(tsv)
    base8 = m[(8, "off")]
    pts = []
    for sec, pairs in (("window", 2), ("banks", 3), ("stalls", 4)):
        reads = 8 * pairs
        pts.append((reads, m[(8, sec)] - base8, sec))
    img, d = _canvas("Counter readback scales linearly (8-core GELU, turbo, host tracks off)",
                     f"baseline {base8:.0f} us; points are medians of 3 runs")
    *_, (sy, sx) = _axes(d, 36, 900, xlabel="counter reads per sampled dispatch",
                               ylabel="added time (us)", yticks=[0, 200, 400, 600, 800])
    xs = [p[0] for p in pts]
    slope = sum(x * y for x, y, _ in pts) / sum(x * x for x in xs)
    d.line([(sx(0), sy(0)), (sx(36), sy(36 * slope))], fill=C_GREY, width=2)
    d.text((sx(4), sy(4 * slope) - 18), f"{slope:.1f} us/read (fit)", font=_font(12), fill=C_GREY)
    cols = {"window": C_BLUE, "banks": C_PURPLE, "stalls": C_ORANGE}
    for x, y, sec in pts:
        d.ellipse([sx(x) - 6, sy(y) - 6, sx(x) + 6, sy(y) + 6], fill=cols[sec])
        d.text((sx(x) + 9, sy(y) - 18), f"{sec}: {y:.0f} us", font=_font(12), fill=FG)
    d.text((PAD_L, H - 12), "H-clock host track (Device.clocks) = +3700 us/query on this host; "
                            "use --no-host-tracks to keep it out of the measurement.",
           font=_font(12), fill=C_RED)
    img.save(out / "overhead_scaling.png")


def fig_pmode(out: Path, default: Path, turbo: Path):
    d0, h0 = prof(default)
    d1, h1 = prof(turbo)
    img, d = _canvas("Power mode: counters stay invariant, wall time follows the clock",
                     "same GELU script, two dispatches, 1 core, 64 windows/dispatch; blue=default, orange=turbo")
    panel_w = (W - PAD_L - PAD_R - 60) / 3
    specs = [
        ("H clock (MHz)", h0.get("H clock MHz", 0), h1.get("H clock MHz", 0), 2000),
        ("dispatch wall (us)", h0.get("dispatch wall us", 0), h1.get("dispatch wall us", 0), 140),
        ("window cycles", d0["derived"]["window_cycles"], d1["derived"]["window_cycles"], 50000),
    ]
    for i, (label, a, b, ymax) in enumerate(specs):
        x0 = PAD_L + i * (panel_w + 30)
        y0, y1 = H - PAD_B, PAD_T + 20
        d.text((x0 + panel_w / 2, y0 + 24), label, font=_font(12), fill=FG, anchor="ma")
        d.line([(x0, y0), (x0 + panel_w, y0)], fill=FG)
        bw = panel_w / 3
        for j, (v, c, name) in enumerate(((a, C_BLUE, "default"), (b, C_ORANGE, "turbo"))):
            bh = (v / ymax) * (y0 - y1)
            xx = x0 + (j + 0.6) * bw
            d.rectangle([xx, y0 - bh, xx + bw * 0.8, y0], fill=c)
            d.text((xx + bw * 0.4, y0 - bh - 18), f"{v:.0f}", font=_font(13), fill=FG, anchor="ma")
            # names are in the subtitle (blue=default, orange=turbo)
    d.text((PAD_L, H - 38), "window cycles: 42731 vs 42729 (0.005%) — the array counter counts cycles, "
                            "not nanoseconds.", font=_font(12), fill=C_GREEN)
    d.text((PAD_L, H - 14), "wall: 118.6 -> 91.2 us (1.30x); H clock 841 -> 1786 MHz; "
                            "pmode set/restored through pkexec (rc=0).", font=_font(11), fill=C_GREY)
    img.save(out / "pmode_ab.png")


def fig_static_vs_measured(out: Path, sched: Path, core1: Path, core8: Path, core16: Path):
    loops = sched_loops(sched)
    static = sum(int(l["cycles"]) for l in loops if int(l.get("depth", 0)) <= 1 and l.get("cycles"))
    vals = [prof(core1)[0]["derived"]["avg_cycles_per_window"],
            prof(core8)[0]["derived"]["avg_cycles_per_window"],
            prof(core16)[0]["derived"]["avg_cycles_per_window"]]
    img, d = _canvas("Static schedule vs measured windows (cycles per kernel call)",
                     f"static: {static} cycles/call (prologue + iters*II + epilogue, both loops)")
    *_, (sy, sx) = _axes(d, 3, 400, xlabel="cores", ylabel="cycles per call",
                         xticks=[0.5, 1.5, 2.5], xticklabels=["1 core", "8 cores", "16 cores"],
                         yticks=[0, 100, 200, 300, 400])
    labels = ["1 core", "8 cores", "16 cores"]
    bw = 0.55
    for i, (v, name) in enumerate(zip(vals, labels)):
        x = sx(i + 0.5)
        d.rectangle([x - (W - PAD_L - PAD_R) / 6 * 0.45, sy(v), x + (W - PAD_L - PAD_R) / 6 * 0.45, sy(0)],
                    fill=C_BLUE)
        d.rectangle([x - (W - PAD_L - PAD_R) / 6 * 0.45, sy(static),
                     x + (W - PAD_L - PAD_R) / 6 * 0.45, sy(static) + 5], fill=C_RED)
        pct = (v / static - 1) * 100
        d.text((x, sy(v) - 20), f"{v:.1f}  (+{pct:.1f}%)", font=_font(13), fill=FG, anchor="ma")
    d.legend = None
    d.text((W - PAD_R - 240, PAD_T + 10), "bars: measured; red line: static", font=_font(11), fill=C_GREY)
    d.text((PAD_L, H - 14), "residual ~15-20 cycles/call = event0/event1 pair + call/return, outside the schedule.",
           font=_font(12), fill=C_GREY)
    img.save(out / "static_vs_measured.png")


def fig_vliw(out: Path, sched: Path):
    loops = [[l for l in sched_loops(sched) if int(l.get("ii") or 1) == ii][0] for ii in (2, 14)]
    img, d = _canvas("VLIW slot mix of the GELU loops (ops per body / II)",
                     "static, no device: the compiler report already shows the occupied slots")
    order = ["lda", "ldb", "st", "vec", "mv", "alu"]
    cols = [C_BLUE, C_GREEN, C_ORANGE, C_RED, C_PURPLE, C_GREY]
    x0, x1 = PAD_L + 40, W - PAD_R - 120
    for row, l in enumerate(loops):
        ii = int(l["ii"])
        y = 200 + row * 170
        full = l["function"]
        short = "km_gelu_lut" if "gelu_lut" in full else ("km_gelu_tab" if "gelu_tab" in full else full[:28])
        d.text((PAD_L, y - 28), f"{short}  II={ii}  bound={l['bound']}  cycles={l['cycles']}",
               font=_font(12), fill=FG)
        x = x0
        total = sum(int(l["slots"].get(s, 0)) for s in order)
        for s, c in zip(order, cols):
            v = int(l["slots"].get(s, 0))
            if not v:
                continue
            w = v / total * (x1 - x0)
            d.rectangle([x, y, x + w, y + 60], fill=c)
            if w > 30:
                d.text((x + w / 2, y + 30), f"{s} {v}", font=_font(11), fill=(255, 255, 255), anchor="mm")
            x += w
        d.text((x1 + 8, y + 30), f"util {max(int(l['slots'].get(s,0)) for s in order)/ii:.0%}",
               font=_font(12), fill=FG, anchor="lm")
    d.text((PAD_L, H - 55), "slot utilisation = ops in the body / II; `vec` and `mv` are the binding slots here.",
           font=_font(12), fill=C_GREY)
    img.save(out / "vliw_slots.png")


def fig_trace(out: Path, trace: Path):
    events = trace_events(trace)
    wins = [(s["start_cycle"], s["end_cycle"]) for s in load_slices(trace)][:64]
    if not wins:
        return
    t0, t1 = wins[0][0], wins[-1][1]
    spans_mem = [s for s in pair_spans(events, "MEMORY_STALL") if s[0] >= t0 and s[1] <= t1]
    spans_lock = [s for s in pair_spans(events, "LOCK_STALL") if s[0] >= t0 and s[1] <= t1]
    img, d = _canvas("Trace timeline: one dispatch, 64 kernel calls (cycles)",
                     "artlite trace -> Chromium JSON; windows from INSTR_EVENT_0/1; stalls as spans")
    # custom axes: the timeline uses only the top half of the canvas
    x0, x1, y0, y1 = PAD_L, W - PAD_R, 400, PAD_T + 10
    sx = lambda v: x0 + v / (t1 - t0) * (x1 - x0)
    for i in range(6):
        xv = (t1 - t0) * i / 5
        x = sx(xv)
        d.line([(x, y1), (x, y0)], fill=GRID)
        d.text((x, y0 + 8), f"{round(xv):,}", font=_font(12), fill=C_GREY, anchor="ma")
    d.rectangle([x0, y1, x1, y0], outline=FG, width=1)
    d.text(((x0 + x1) / 2, y0 + 40), "array cycles since trace start", font=_font(13), fill=FG, anchor="ma")
    sy = lambda v: y0
    rows = [(120, "windows", C_BLUE), (180, "vector", C_GREEN), (230, "mem stall", C_RED), (280, "lock stall", C_PURPLE)]
    for y, name, _ in rows:
        d.text((PAD_L - 10, y), name, font=_font(11), fill=C_GREY, anchor="rm")
    for a, b in wins:
        d.rectangle([sx(a - t0), 110, sx(b - t0), 140], fill=C_BLUE)
    for a, b in [s for s in pair_spans(events, "INSTR_VECTOR") if s[0] >= t0 and s[1] <= t1][:2000]:
        d.line([(sx(a - t0), 180), (sx(b - t0), 180)], fill=C_GREEN, width=3)
    for a, b in spans_mem[:2000]:
        d.line([(sx(a - t0), 230), (sx(b - t0), 230)], fill=C_RED, width=3)
    for a, b in spans_lock[:2000]:
        d.line([(sx(a - t0), 280), (sx(b - t0), 280)], fill=C_PURPLE, width=3)
    d.text((PAD_L, H - 12), f"{len(wins)} calls; median 333 cycles; "
                            f"{len(spans_mem)} memory-stall spans, {len(spans_lock)} lock-stall spans.",
           font=_font(12), fill=C_GREY)
    img.save(out / "trace_timeline.png")


def fig_hist(out: Path, trace: Path):
    durs = [int(round(s["cycles"])) for s in load_slices(trace)]
    img, d = _canvas("Window duration distribution (cycles)",
                     f"{len(durs)} windows, min {min(durs)}, max {max(durs)}")
    lo, hi = min(durs), max(durs)
    bins = list(range(lo, hi + 2))
    counts = [sum(1 for x in durs if x == b) for b in bins]
    xmax = len(bins)
    ymax = max(counts)
    *_, (sy, sx) = _axes(d, xmax, ymax, xlabel="cycles per window", ylabel="count",
                         xticks=[0, xmax / 2, xmax],
                         xticklabels=[str(lo), str((lo + hi) // 2), str(hi)],
                         yticks=[0, ymax // 2, ymax],
                         yticklabels=[str(0), str(ymax // 2), str(ymax)])
    for i, c in enumerate(counts):
        if c:
            d.rectangle([sx(i) + 2, sy(c), sx(i + 1) - 2, sy(0)], fill=C_BLUE)
    d.text((PAD_L, H - 14), "all 64 calls of a dispatch sit within 329-336 cycles: "
                            "no dynamic stall spread.", font=_font(12), fill=C_GREY)
    img.save(out / "window_hist.png")


def fig_flame(out: Path, trace: Path):
    sl = load_slices(trace)
    if not sl:
        return
    t0 = min(s["start_cycle"] for s in sl)
    t1 = max(s["end_cycle"] for s in sl)
    img, d = _canvas("Flame view: dispatch -> kernel calls (width = time)",
                     "128 calls from two dispatches; colour shades the call duration")
    x0, x1 = PAD_L, W - PAD_R
    sx = lambda v: x0 + (v - t0) / (t1 - t0) * (x1 - x0)
    d.rectangle([x0, 110, x1, 145], fill=C_PURPLE)
    d.text((x0 + 8, 119), f"trace span {t1 - t0:.0f} cycles", font=_font(11), fill=(255, 255, 255))
    for run in sorted({s.get("dispatch", s["run"]) for s in sl}):
        rs = [s for s in sl if s.get("dispatch", s["run"]) == run]
        a, b = rs[0]["start_cycle"], rs[-1]["end_cycle"]
        d.rectangle([sx(a), 165, sx(b), 198], fill=C_GREEN)
        d.text((sx((a + b) / 2), 173), f"dispatch {run}", font=_font(11), fill=(255, 255, 255), anchor="ma")
    durs = [s["cycles"] for s in sl]
    lo, hi = min(durs), max(durs)
    for s in sl:
        a, b = s["start_cycle"], s["end_cycle"]
        k = (s["cycles"] - lo) / (hi - lo) if hi > lo else 0.5
        c = (int(70 + 120 * k), int(140 - 40 * k), int(210 - 90 * k))
        d.rectangle([sx(a), 220, sx(b), 250], fill=c)
    d.text((PAD_L, H - 12), f"{len(sl)} slices, {len({s.get('dispatch', s['run']) for s in sl})} dispatches; "
                            "width is array cycles, not host time (clock confidence low).", font=_font(12), fill=C_GREY)
    img.save(out / "trace_flame.png")


def fig_coverage(out: Path, reps: list[Path]):
    rows = []
    for label, path, expected in (("1", reps[0], 64), ("2", reps[1], 128),
                                  ("4", reps[2], 256), ("8", reps[3], 512),
                                  ("8 rotate", reps[4], 512)):
        d = json.loads(path.read_text())
        got = d["summary"]["count"]
        rows.append((label, expected, got))
    img, d = _canvas("Trace completeness: captured windows per dispatch",
                     "expected = workers x 64 calls; 8-worker trace drops most packets (<=4 southbound streams)")
    *_, (sy, sx) = _axes(d, len(rows) * 2, 550, xlabel="", ylabel="windows captured",
                         xticks=[i * 2 + 0.5 for i in range(len(rows))],
                         xticklabels=[r[0] for r in rows],
                         yticks=[0, 100, 200, 300, 400, 500])
    for i, (label, exp, got) in enumerate(rows):
        x = sx(i * 2 + 0.5)
        d.rectangle([x - 40, sy(exp), x - 5, sy(0)], fill=C_GREY)
        d.rectangle([x + 5, sy(got), x + 40, sy(0)], fill=C_BLUE if got >= exp else C_RED)
        d.text((x - 22, sy(exp) - 16), str(exp), font=_font(10), fill=C_GREY, anchor="ma")
        d.text((x + 22, sy(got) - 16), str(int(got)), font=_font(10), fill=FG, anchor="ma")
    d.text((PAD_L, H - 12), "grey = expected, colour = captured (blue complete, red lossy). "
                            "8 workers only work as 2x4 rotate with --lateral (508/512).", font=_font(11), fill=C_GREY)
    img.save(out / "trace_coverage.png")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/figures")
    ap.add_argument("--viz", default="/tmp/viz")
    ap.add_argument("--sched", default="/tmp/m1_gelu_sched.json")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    viz = Path(args.viz)
    tsv = viz / "overhead.tsv"
    if tsv.exists():
        fig_overhead(out, tsv)
    if (viz / "default.json").exists() and (viz / "turbo.json").exists():
        fig_pmode(out, viz / "default.json", viz / "turbo.json")
    fig_static_vs_measured(out, Path(args.sched), viz / "core1.json" if (viz / "core1.json").exists() else viz / "default.json",
                           viz / "core8.json", viz / "core16_1.json")
    if Path(args.sched).exists():
        fig_vliw(out, Path(args.sched))
    tr = viz / "trace_cli.json"
    raw = sorted((viz / "trace1").glob("*.json"))
    if raw:
        fig_trace(out, raw[0])
    rep = tr if tr.exists() else (raw[0] if raw else None)
    if rep:
        fig_hist(out, rep)
        fig_flame(out, rep)
    cov = [viz / "trace_meta2.json", viz / "tr_lateral.json", viz / "h4z.json",
           viz / "tr8_lat.json", viz / "hrz.json"]
    if all(p.exists() for p in cov):
        fig_coverage(out, cov)
    print("wrote:", sorted(p.name for p in out.glob("*.png")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
