# xdna-prof

Profiling tools for AMD XDNA 2 (`aie2p`, Strix Point) NPU kernels.

The design premise is that the array is **statically scheduled**: the compiler
already knows the ideal cycle count of every loop, so pipeline bubbles are a
subtraction and distance-from-roofline is an accounting problem, not a sampling
problem. On top of that static model this project adds the two things only the
hardware can answer — performance counters and a stream trace — plus one offline
dashboard that shows all of it.

```
static model (exact)  +  measured counters  +  stream trace  ->  one report per question
```

Nothing here needs a browser server, a network connection, or a GUI toolkit.

## The three layers

| layer | CLI | needs the NPU? | emits |
|---|---|---|---|
| static analysis | `xdna-sched` | no | `xdna.sched/v1`, `xdna.analysis/v1` |
| counters + trace + host phases | `xdna-prof` | yes (read-only) | `xdna.prof/v1`, `xdna.trace/v1`, `xdna.phases/v1` |
| charts + dashboard | `xdna-prof viz`, `docs/viz/web/` | no | `xdna.viz/v1` |

**1. Static analysis (`xdna-sched`).** Compiles one kernel with Peano/`llvm-aie`
through artlite's `measure_ii` and reads the final assembly: per-loop II, NS, ZOL,
bundle count, slot/port usage, spills, prologue/epilogue, code and stack size.
`analyze` turns that into VLIW slot utilisation, a bubble budget (ramp, II-vs-bound
gap, spill tax, and — with `--measured-cycles` — the unaccounted remainder), SOL
against the machine ceilings, and a roofline point.

**2. Counters, trace, host phases (`xdna-prof`).** Wraps your command, sets
artlite's documented `ARTLITE_PROFILE*` switches, and parses the Chromium JSON the
runtime writes. Counters are programmed per tile and read back *between* dispatches;
the trace streams event packets to a DDR buffer and is converted with mlir-aie's
parser. `phases` accounts host time (H2D / submit / device wait / D2H) inside the
same run; `pmode` sets turbo through `pkexec`, because `SET_STATE` is root-only.

**3. Visualisation.** Every chart is one `xdna.viz/v1` envelope (kind, units,
palette, payload) with no renderer options, so the same files feed the bundled
dashboard or your own tooling. The dashboard is a static page: ECharts and
d3-flame-graph vendored locally, datasets embedded, six lazily rendered tabs with
deep links.

## Requirements

- **Python ≥ 3.12** (developed on 3.13).
- **artlite** in the same interpreter: `xdna-sched` imports `artlite.measure_ii`
  for II/NS/ZOL and calls Peano's `clang`; `xdna-prof` drives artlite's profiling
  switches. The supported setup is artlite's own venv:

  ```bash
  git clone https://github.com/artlite-project/artlite && cd artlite
  uv venv && source .venv/bin/activate && uv sync --no-dev
  ```

  The `bin/` wrappers default to `$HOME/Github/artlite/.venv/bin/python`; override
  with `XDNA_PYTHON=/path/to/python`.
- **XRT + the `amdxdna` driver** for the device layers (`xrt-smi`, `/dev/accel*`,
  render-group access, unlimited `memlock`). `pmode` needs `pkexec`. Override the
  device address and tool path with `XDNA_BDF` and `XDNA_XRTSMI`.
- The NPU must be free: stop whatever else holds it before measuring.

This package declares no runtime dependencies. The two figure scripts need Pillow
(not declared); the dashboard needs nothing.

## Ten-minute tour

```bash
# machine constants (clock, MAC/cycle, DDR bytes/cycle, limits) and their provenance
bin/xdna-sched machine

# static: one kernel source -> per-loop schedule -> analysis
bin/xdna-sched schedule path/to/kernel.cc --json /tmp/s.json
bin/xdna-sched analyze /tmp/s.json --macs 1000000 --bytes 1000000 --json -

# counters around a benchmark (readback is priced before you run it)
bin/xdna-prof counters --section window --tiles 8 --sample-every 10 \
    --no-host-tracks --out /tmp/p.json -- ./your_bench

# close the loop: measured cycles in, "unaccounted" out
bin/xdna-sched analyze /tmp/s.json --measured-cycles 21366 --calls 64

# stream trace, plus a Perfetto/Chrome trace JSON
bin/xdna-prof trace --size 262144 --out /tmp/t.json --perfetto /tmp/t.perfetto.json \
    -- ./your_bench

# where did the host time go?
bin/xdna-prof phases --out /tmp/h.json -- ./your_bench

# charts, then the dashboard
bin/xdna-prof viz --trace /tmp/t.json --kind timeline --out /tmp/timeline.viz.json
xdg-open docs/viz/web/index.html        # or double-click it; no server
```

On the reference GELU fixture this closes to 314 static cycles per call, 333
measured, and `unaccounted ≈ 20 cycles/call` — the `event0/event1` pair plus
call/return, i.e. the instrumentation floor rather than a mystery stall.

## Commands

### `xdna-sched`

| command | what it does |
|---|---|
| `machine [--json]` | print the pinned machine constants (`machine.json`) |
| `schedule SRC [--trip-count N] [--bundles] [--json P]` | compile one kernel, emit `xdna.sched/v1` |
| `analyze SCHED [--bytes B] [--ops N] [--macs M] [--measured-cycles C] [--calls N] [--dtype int8\|bf16]` | emit `xdna.analysis/v1` |
| `asm SRC [--json P]` | slot/port/nop counts from a built `.s` (bundle boundaries approximate) |
| `buffers MLIR [--bandwidth GB/s] [--json P]` | in-flight depth per object FIFO and the latency it can cover (Little's law) |
| `traffic MLIR COUNTERS [--dispatches N] [--necessary B] [--json P]` | shim bytes moved versus the design's own descriptors (traffic amplification) |
| `txn A B [--include-elf] [--diff]` | content-hash diff of two build directories |

Exit codes: `0` ok, `2` usage, `3` artlite/Peano missing, `4` compile failed,
`5` schema violation, `6` bad input. `schedule` and `analyze` are deterministic:
same source, toolchain and `machine.json` give byte-identical JSON (no timestamps;
versions are recorded in `env.toolchain`).

### `xdna-prof`

| command | what it does |
|---|---|
| `sections` | list the built-in counter sections (`window`, `stalls`, `banks`, `memtile`, `traffic`) |
| `counters [--section S] [--tiles N] [--sample-every N] [--dry-run] [--budget-us U] [--no-host-tracks] [--pmode turbo\|default] [--out P] -- CMD` | counters around a command |
| `trace [--size BYTES] [--tiles SEL] [--rotate N] [--worker-count N] [--tile-list ...] [--lateral] [--distribute] [--out P] [--perfetto P] -- CMD` | stream trace around a command |
| `phases [--warmup N] [--out P] -- CMD` | *(legacy)* host-side phase accounting; upstream `timeline` splits segment/issue/wait on the firmware's own timeline |
| `pmode MODE [--no-pkexec]` | set the NPU power mode |
| `memtile COUNTERS --object-bytes B [--necessary B] [--json P]` | memtile BD counters -> per-sample bytes/amplification (works on overlay designs) |
| `dispatch --trace T [--phases P] [--warmup N]` | *(legacy for overlays)* per-dispatch panorama; keep for a trace-only view (windows per dispatch) |
| `timeline --json F [--viz P]` | upstream `artlite.timeline` summary -> `xdna.timeline/v1` (per class: time, issue, wait, bytes, port) plus a chart |
| `ext [--mode counters|trace] ... -- CMD` | *(legacy for counters/phases; use `timeline`)* run a command with the external adapter — still the way to trace and to profile artlite older than the timeline feature |
| `shim --counters F [--design MLIR] [--bd-bytes A=9280] [--calibrate A=BYTES] [--skip-first N]` | per-channel shim descriptor completions attributed to streams (A/X/C/D) |
| `traffic-split [--run] --shim F [--shim F2] --memtile F --design MLIR [--necessary A=B] [--memtile-stream A] [--skip-first N] [--viz P] [--viz-series P]` | one traffic table: per-stream split, bytes with provenance, amplification; `--run` profiles first |
| `viz --trace REPORT --kind timeline\|flame\|hist [--out P]` | one report to one `xdna.viz/v1` chart |

Useful environment variables (these are artlite's switches; `xdna-prof` sets the
ones it owns and passes the rest through):

| variable | meaning |
|---|---|
| `XDNA_PYTHON`, `XDNA_MACHINE` | interpreter for `bin/*`, alternate `machine.json` |
| `XDNA_BDF`, `XDNA_XRTSMI` | device address and `xrt-smi` path for `pmode` |
| `ARTLITE_PROFILE_WIN=tile` | compile the event windows whose `INSTR_EVENT_0/1` markers become kernel windows — **required for model designs** |
| `ARTLITE_SHARE_S2MM_COL=N` | let column N's two out-streams share one shim S2MM channel, freeing the other for the trace — required when the design uses every shim channel |
| `ARTLITE_PROFILE_EVENTS`, `ARTLITE_PROFILE_TILES` | trace event set and tile selection |
| `ARTLITE_PROFILE_COUNT_WINDOWS=1` | parse every trace dump on the CPU so the report can split windows **per dispatch exactly** (~1 s per dispatch, no device cost); without it the split falls back to cycle gaps and says so |

## JSON schemas

`src/xdna_prof/schemas/` holds the report contracts; `xdna_prof.schema` is a small
validator, so the tools do not need `jsonschema` at runtime.

| schema | producer |
|---|---|
| `xdna.sched/v1` | `xdna-sched schedule` |
| `xdna.analysis/v1` | `xdna-sched analyze` |
| `xdna.prof/v1` | `xdna-prof counters` |
| `xdna.trace/v1` | `xdna-prof trace` |
| `xdna.phases/v1` | `xdna-prof phases` |
| `xdna.dispatch/v1` | `xdna-prof dispatch` |
| `xdna.buffers/v1` | `xdna-sched buffers` |
| `xdna.traffic/v1` | `xdna-sched traffic` |
| `xdna.viz/v1` | `xdna-prof viz`, dashboard datasets |

`xdna.txn/v1` and `xdna.asm/v1` are emitted but have no schema file yet;
`xdna.viz/v1` deliberately validates only the envelope, and the per-kind payload
contract is enforced by `docs/viz/web/build.py`.

## Web dashboard

```bash
xdg-open docs/viz/web/index.html     # or double-click the file
```

Fully offline: no `fetch`, no CDN, no server, no bundler. Six tabs — Overview,
Trace (1-core), Model trace, VLIW, Host & power, Data — each lazily rendered, with
`#tab=vliw` style deep links and arrow-key navigation. `docs/viz/data/*.viz.json`
are the inputs; regenerate the embedded bundle after adding one:

```bash
python3 docs/viz/web/build.py           # writes docs/viz/web/data.js
python3 docs/viz/web/build.py --check   # validate only
```

## What is measured, and what is not

**Static (exact, no device).** II/NS/ZOL, bundle counts and slot/port occupancy come
from the compiler's post-RA assembly, so they are exact for the given toolchain. The
cycle model sums **top-level loops** (`prologue + iters*II + epilogue`); a loop with
several blocks has no single estimate and is skipped (`W_NO_CYCLES`). SOL/roofline
ceilings come from `machine.json`, which separates `measured` from `spec` with
provenance — 100 % on a SOL chart is the hardware ceiling, not an achievable target.

**Stream depth (static, no device).** `xdna-sched buffers` reads a placed
`design.mlir` and reports every object FIFO's depth and object size, the bytes in
flight per stream and per column, and — via Little's law at the machine's DRAM
bandwidth — the latency those bytes can hide. A stream whose in-flight bytes cover
less than the DRAM round trip cannot stay at the bandwidth roof. This is the
XDNA analogue of an occupancy check: the array has no cache and no prefetcher, so
FIFO depth *is* the latency-hiding mechanism.

**Traffic amplification (measured + static).** `xdna-sched traffic` multiplies the
shim's finished-BD counts by the descriptor sizes the design configures in its
runtime sequence, and compares that with the bytes the design asked for (or with
`--necessary`): 1.0 means every byte that crossed the shim was needed, above 1.0
means re-reads or padding. On the reference GELU fixture it reports exactly 1.000
(2 descriptors x 64 KiB). The counters cover the shim channels the section reads
(the module has two counters), so a run samples one channel pair at a time.

**Counters (measured, per dispatch).** One register pair per tile, read back
*between* dispatches, so a value is a per-dispatch total and never a time series.
Each read costs about 20 µs documented (~25 µs measured here); the per-sample cost
grows with tiles × pairs, and the planner (`--dispatches`, `--budget-us`,
`--dry-run`) prices it before you run anything. With `--sample-every N` the delta
covers the previous N dispatches. The H-clock host track costs ~3.7 ms per sample
and is off by default; when it is on and the clock is gated, counts are a lower
bound and `W_CLOCK_GATED` says so.

**Trace (measured, lossy by construction).** Trace packets share one egress shim
channel and the hardware appends them to one BD, so an overrunning burst loses
packets. Measured completeness on the reference design: one worker 64/64 windows;
two workers 128/128 with `--lateral`; four workers 249/256 with only 53 clean
pairings; eight workers in one pass 119/512; eight workers as
`--rotate 2 --worker-count 8` 494–508/512. Lossy runs are flagged
(`W_TRACE_IMBALANCE`, `W_SUSPECT_PAIRING`) and suspect windows are excluded from
`median_clean`.

Caveats the report states itself:

- `col,row` are **mlir-aie trace packet ids, not physical tile coordinates**
  (`W_TRACE_TILE_LABELS`); a rotate run reuses the same label.
- Window widths are marker pairs (`INSTR_EVENT_0 → INSTR_EVENT_1`). With
  `ARTLITE_PROFILE_WIN=tile` each window is one `_tile` kernel call (~1k cycles);
  the slice is a call duration, but the *dispatch* it belongs to is approximate.
- The cycle-to-ns conversion uses the array timer's nominal 1.81 GHz; a run header
  (64 B at the end of the trace buffer, or the `<name>.meta.json` sidecar) anchors
  one point per dispatch. The residual after the last window is reported as
  `host_overhead_us` — host sync time, not clock error.
- Per-dispatch grouping is exact when the run set
  `ARTLITE_PROFILE_COUNT_WINDOWS=1`: the runtime parses each dump and records how
  many windows it holds, so `kernels` rows are the real dispatches. Without it the
  report falls back to cycle-gap splitting, warns `W_DISPATCH_GUESS`, and its
  per-dispatch rows are approximate.
- `bandwidth` lanes are an **estimate** (window time × bytes per call at the nominal
  clock): logical traffic, not a DRAM counter.
- Host spans run from submit to `dispatch()` return, so they include device wait; the
  first dispatch also contains context/PDI setup.

**Per-dispatch panorama.** `xdna-prof dispatch` joins what the device did with what the
host spent, one row per dispatch: wall, fdinfo device busy, host tax, the number of
kernel windows and their median cycles. A trace report already carries both sides (its
`host` spans and its `kernels`), so it is the natural input; a `phases` report adds the
H2D/submit/wait/D2H split when one is supplied for the same run, and a mismatch between
the two runs is reported instead of silently joined.

**Model traffic without shim counters.** On overlay designs the shim `traffic`
section still reads 0; `memtile` does not. `xdna-prof ext --counters mt:25:25
--sample-every 1` writes one value per memtile per dispatch, and
`xdna-prof memtile COUNTERS --object-bytes 9280 --necessary 4597088256` sums the
tiles of each timestamp and reports bytes and amplification. For Qwen3.5-9B decode
this measures **495,432 BD × 9280 B = 4.5976 GB** vs a 4.5971 GB image:
**A = 1.0001**, i.e. no traffic amplification.

**Bank conflicts and DMA traffic.** These are the closest XDNA equivalents of
ncu's cache analyses, and all of them are counter events rather than caches:

| question | section | events |
|---|---|---|
| L1 (core data memory) bank conflicts | `banks` | `CONFLICT_DM_BANK_0/2` on the core tile's memory module |
| memtile ("L2") bank conflicts | `memtile` | `CONFLICT_DM_BANK_0..15` on the memtile module |
| DRAM-side transfers that completed | `traffic` | `DMA_S2MM_0_FINISHED_BD`, `DMA_MM2S_0_FINISHED_BD` on the shim |

There is no hit rate to report: the core L1 and the memtile are scratchpads with
explicit DMA, not caches. A conflict count over the window cycles is the useful
figure (on the reference GELU run: 554 and 560 bank conflicts over 21,361 cycles,
about 2.6 %). The `traffic` section counts finished buffer descriptors, so multiply
by the BD's byte count (from the design) to get bytes moved.

**Not measured at all:** PC sampling / instruction attribution, DRAM *byte*
counters (only the transfer counts above), per-cycle occupancy, power (use
`xrt-smi`), and anything inside a kernel's scalar code.

**Model-level caveats.** Decode-style overlay designs can be counted and traced
(counters need `ARTLITE_PROFILE_WIN=tile`; trace needs that plus an event window and
`ARTLITE_SHARE_S2MM_COL`). Full-ELF/fused designs (typical prefill) support counters
only — their MLIR is lowered as a whole, so there is no place to insert the trace
overlay, and fused counter values have not been shown non-zero on this toolchain.
`phases` covers overlay dispatches and full-ELF dispatches. Model timings move
between runs; only same-run A/B comparisons are meaningful.

## Building on upstream `artlite.timeline`

artlite's own `python -m artlite.timeline` (commit `865b3b19`) reports, per overlay dispatch,
time / firmware issue / waits / bytes / port time per class of segments, plus optional per-core
counters — deeper than anything this project measured dynamically. [`docs/timeline.md`](docs/timeline.md)
describes the reader (`xdna-prof timeline`), its warnings, and what stays here: the static
layer, per-call trace windows, the schema/provenance contract, the dashboard, and an
independent counter-based byte check.

## Profiling an unpatched artlite

[`xdna-prof ext`](docs/adapter.md) installs the instrumentation from outside by
monkeypatching artlite's Python surface (build, attach, overlay sequence, kernel dispatch,
buffer syncs) and running the command with that adapter loaded. Counter sampling and host
phase accounting work on stock upstream; trace additionally needs a free shim S2MM channel
(see the document).

## Where the instrumentation sits

[`docs/architecture.md`](docs/architecture.md) maps the six stages of an artlite build and run
(jinja kernel -> MLIR design -> injected counters/trace) -> aiecc -> attach -> dispatch) to the
18 instrumentation points, and lists the two paths that bypass the trace wrapper.

## Conventions

[`AGENTS.md`](AGENTS.md) is the contributor/agent contract: provenance rules (measured vs
calibrated vs static, and the `W_*`/`I_*` warning vocabulary), genericity rules (no model
names or run results in code or dashboards), the schema and determinism requirements, how the
adapter may patch artlite, the environment-safety red lines, and the checklist for adding a
new analysis.

## Repository layout

```
bin/                      xdna-sched, xdna-prof (wrappers; XDNA_PYTHON)
src/xdna_prof/            static analysis: sched, analysis, asm, txn, machine, schema
src/xdna_prof/schemas/    the report schemas
src/xdna_pti/             runtime: metrics (counters), trace, phases, pmode, viz
src/xdna_pti/sections/    counter sections as data (window, stalls, banks)
docs/viz/data/            example xdna.viz/v1 datasets and raw reports
docs/viz/web/             the dashboard (index.html, renderers/, vendor/, build.py)
docs/figures/             rendered figures
docs/internal/            development notes (not part of the public interface)
scripts/                  verification gates and figure/export scripts
tests/                    CPU-only test suite
machine.json              pinned machine constants
```

## Tests

```bash
$HOME/Github/artlite/.venv/bin/python -m pytest tests -q
```

Everything runs on the CPU. Tests that reuse artlite's compile cache skip when it is
empty; the trace tests build synthetic Chromium event lists.

## Limitations

- Per-dispatch grouping of a **multi-tile** trace is approximate, and with more than
  one tile the cycle-gap fallback can misattribute windows (`W_DISPATCH_GUESS`).
- `bubble.ramp` adds prologue cycles to epilogue bundles; both are one cycle per
  bundle on this ISA, but treat it as an indicator until the units are unified.
- Perfetto export is not yet anchored to host time.
- `asm` as a CLI reports slot/port statistics only; the program-order bundle stream
  and its loop CFG are a library call (`xdna_prof.asm.bundle_stream`) used by the
  chart export.
- `xdna.txn/v1` has no schema file, and `xdna-sched txn --json` always exits 0.
- The figure scripts assume paths from the reference workspace; the committed
  figures are the reference output.

## License

MIT — see [LICENSE](LICENSE).
