# xdna-prof

Profiling tools for AMD XDNA (aie2p) kernels, built around the fact that the array
is **statically scheduled**: the compiler already knows the ideal cycle count, so
pipeline bubbles are a subtraction and SOL is an accounting problem, not a sampling
problem.

**Status: M0 (static), M1 (counters) and M2 (trace) implemented and verified (`scripts/verify_m0/1/2.sh`).**

| tool | layer | device | output |
|---|---|---|---|
| `xdna-sched` | static: schedule, VLIW mix, bubble, SOL, txn diff | none | `xdna.sched/v1`, `xdna.analysis/v1` |
| `xdna-prof` (M1/M2) | counters + trace via the artlite adapter | read-only | `xdna.prof/v1`, `xdna.trace/v1` |

PC sampling and the host-anchored clock model remain M4 / artlite C++ work.

**Web dashboard:** `docs/viz/web/index.html` (offline, double-click; ECharts + d3-flame-graph, all data embedded). Rebuild: `python3 docs/viz/web/build.py`. One-page progress: `docs/PROGRESS.md` and `docs/figures/dashboard.png`.

Design notes live in the AIE workspace:
`~/Packages/NPU/docs/notes/2026-12-04-xdna-profiling-tooling-plan.md`.

## Run

The M0 tool imports `artlite.measure_ii` (the source of truth for II/NS/ZOL) and
Peano's clang.  Use artlite's venv:

```bash
bin/xdna-sched machine
bin/xdna-sched schedule path/to/kernel.cc --json /tmp/s.json
bin/xdna-sched analyze /tmp/s.json --macs 1000000 --bytes 1000000 --json -
bin/xdna-sched txn buildA buildB --diff
```

`XDNA_PYTHON` overrides the interpreter; `XDNA_MACHINE` overrides `machine.json`.

## M1: counters

```bash
bin/xdna-prof sections
bin/xdna-prof counters --section window --tiles 8 --sample-every 10 --dry-run --out -
bin/xdna-prof counters --section stalls --tiles 1 --sample-every 1 --out p.json -- <cmd>
```

The adapter sets the documented `ARTLITE_PROFILE*` switches, runs the command and
parses the Chromium JSON the runtime writes.  This process never issues a counter
ioctl: the runtime owns the registers and the allowlist, and the tool refuses an
event id outside its own conservative allowlist before anything runs.

First hardware run (GELU, 1 column, default pmode):

```
run: rc=0 samples=1 metrics=4
host: dispatch wall us=327.78, device busy us=128.646, H clock MHz=839
window: 21366 cycles over 64 window(s), avg 333.8 cycles/window
level: LOCK_STALL = 42439 cycles-high; MEMORY_STALL = 1206 cycles-high
[W_CLOCK_GATED] H clock 839 MHz < 1810 MHz nominal: default pmode gates stalled cores
```

`W_CLOCK_GATED` is the documented trap: counting must be done in turbo
(`xrt-smi configure --pmode turbo`, root-only because `SET_STATE` needs it).
The window count/cycle ratio is still deterministic across runs; treat the
absolute numbers as a lower bound under clock gating.

**Measured overhead on this host** (8-core GELU, turbo, host tracks off, medians of 3):

| section | reads | added time | per read |
|---|---:|---:|---:|
| window (2 pairs) | 16 | +298 us | 18.6 us |
| banks (3 pairs) | 24 | +744 us | 31.0 us |
| stalls (4 pairs) | 32 | +728 us | 22.7 us |

A linear fit gives **24.7 us/read** (the documented 20 us is the right order). At 1
core the increment is 40-170 us and is buried in process noise.

`H clock MHz` host track = **3.73 ms/query**: for a single sampled dispatch it is
larger than the counter readback. `--no-host-tracks` skips it via artlite's
`ARTLITE_PROFILE_HOST_TRACKS` switch (added with this tool).

### Joining the two tools (the point of M0+M1)

The GELU fixture's schedule (per call) and the counters (64 calls) close:

```bash
bin/xdna-sched schedule ~/.cache/artlite/*/rtc_beb1b8b8*/kernel.cc --json s.json
bin/xdna-sched analyze s.json --measured-cycles 21366 --calls 64
# bubble: ideal 20096 (314/call), measured 21366, unaccounted 1270
#         = 19.8 cycles/call: the event0/event1 pair + call/return, outside the schedule
```

So the static model is exact modulo the instrumentation floor; there is no
mystery stall to sample. That is the M0/M1 claim.

## M2: trace

```bash
bin/xdna-prof trace --size 262144 --out t.json --perfetto t.perfetto.json -- <cmd>
```

Measured on the 1-core GELU (2 dispatches): 128 windows, 329-336 cycles, median
333, total 42731 cycles = 23.6 us - the same cycle count as the counters (42731).
`--perfetto` writes Chromium JSON for `ui.perfetto.dev`.

Run header: artlite writes a **64-byte header into the trace BO** at offset
`trace_size` (`magic/version/seq/t0_ns/t1_ns/clock_hz/trace_size`); the converter
scans the last page, strips it and emits an `xdna_run_header` event, so the
`xdna.trace/v1` report can anchor without the sidecar
(`clock.source=tile_cycles+bo_header`). The `<name>.meta.json` sidecar remains for
per-dispatch anchors (`tile_cycles+per_dispatch_anchor`). Host overhead after the
last window (sync) is reported separately from clock error.

Routing/completeness (measured):
- one worker: 64/64 windows.
- two workers: **requires `--lateral`**, 128/128.
- four workers: `--lateral`, **249/256 (97%)** captured, but marker loss leaves
  only 53 clean pairings.
- eight workers in one pass: `--lateral`, 119/512 (23%), not usable.
- eight workers via `--rotate 2 --worker-count 8 --lateral`: **494-508/512
  (97-99%)** captured across 8 trace tiles; clean pairings 366+,
  `median_clean=333-334`.
Lossy tiles are flagged (`W_TRACE_IMBALANCE`, `W_SUSPECT_PAIRING`) and excluded
from `median_clean`; raw widths of suspect windows are not kernel time.
- `--rotate --worker-count N` uses `skip:M:first:N` groups; 2x1 on a 2-core design
  gives two runs of 64 windows. Trace tile labels are packet ids, not physical
  tile coordinates (`W_TRACE_TILE_LABELS`).

Known gap: the anchor is a host-side `meta.json` sidecar, not a 64 B header inside
the trace buffer (a C++ follow-up); odd packet counts lose the last packet and
warn (`W_TAIL_PARITY`).

## Figures

`docs/figures/` (rendered by `scripts/plot_results.py`, PIL):

![overhead](docs/figures/overhead_scaling.png)
![pmode](docs/figures/pmode_ab.png)
![static vs measured](docs/figures/static_vs_measured.png)
![VLIW](docs/figures/vliw_slots.png)
![trace timeline](docs/figures/trace_timeline.png)
![flame](docs/figures/trace_flame.png)
![histogram](docs/figures/window_hist.png)

## What the numbers mean

- `bubble.ideal_cycles` — sum of the **top-level** loops' `prologue + iters*II + epilogue`.
- `bubble.ramp` — prologue+epilogue / ideal (short trips pay it).
- `bubble.schedule_gap` — `Σ max(0, II-bound)*iters / ideal`; `bound` is the per-iteration
  resource bound from `measure_ii` (slot counts, not RecMII).
- `bubble.spill_tax` — spill/reload instructions / issued slots (an issue-slot fraction,
  not a cycle count; the latency depends on the loop).
- `bubble.unaccounted` — only with `--measured-cycles`: measured − ideal.  Non-zero
  means time outside the measured window (host gap, dispatch floor), not a mystery stall.
- `sol.slot` — busiest slot ops / cycles (1 op/slot/cycle).
- `sol.mac` — MACs / (cycles × 512 int8 or 256 bf16).
- `sol.ddr` — bytes / (cycles × 27.6 B/cyc) for this machine.
- `roofline.distance` — roof / achieved; 1.0 is on the roof.

Missing shape inputs stay `null` with a warning; the tool never guesses.

## Determinism

`schedule`/`analyze`/`txn`/`asm` are T0: same source + same toolchain + same
`machine.json` produce the same JSON (no timestamps).  Different llvm-aie versions
are not comparable; the version is in `env.toolchain`.

## Tests

```bash
~/Github/artlite/.venv/bin/python -m pytest tests -q
```

`tests/test_sched.py` uses the first cached artlite RTC kernel and is skipped when
no cache exists.
