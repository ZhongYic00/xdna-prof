# XDNA viz dashboard (offline, static)

A single-page, Nsight-style dashboard for the `xdna-prof` `xdna.viz/v1` exports.
It is **fully offline**: all datasets and all JS libraries are local files,
there is no `fetch`, no CDN, no HTTP server and no build step at run time.
Double-click `index.html` (a `file://` URL) and the page works.

```
docs/viz/web/
├── index.html                  # header, diagnostics, seven-tab nav, chart cards
├── data.js                     # GENERATED: window.XDNA_VIZ = <31 datasets> (~5.0 MB)
├── core.js                     # shared state/utilities/registry/dispatch bus
├── app.js                      # bootstrap: render loop, data table, chrome/status
├── renderers/                  # one module per kind / specialized view
│   ├── timeline.js             # flat trace + 1-core/model host-vs-device
│   ├── hierarchy.js            # collapsible dispatch → tile → class tree
│   ├── flame.js                # d3-flame-graph
│   ├── bundles.js              # GELU + Qwen3-0.6B model bundle tables
│   ├── bundleStream.js         # CFG + multi-select slot-row swimlane
│   ├── bars.js                 # generic bars + vliw/coverage/pmode/bubble/buffers
│   ├── sol.js                  # speed of light
│   ├── roofline.js             # roofline point + ceilings
│   ├── line.js                 # readback
│   ├── histogram.js            # window duration histogram
│   ├── activity.js             # 5-row latency-hiding timeline
│   ├── overlap.js              # latency coverage bars
│   ├── diagnostics.js          # diagnostics badge/panel
│   ├── launches.js             # launch/tile/traffic tables (cross-chart selector)
│   ├── lanes.js                # 512-cycle sampled metric lanes
│   └── bandwidth.js            # estimated bandwidth lanes
├── build.py                    # reads ../data/*.viz.json + raw reports, writes data.js
├── README.md                   # this file
└── vendor/                     # local ECharts/d3/d3-flame-graph + licenses
```

`docs/viz/data/` has 25 `*.viz.json` exports plus six additional JSON datasets:
raw reports (`model_buffers.json`, `gelu_traffic.json`, `model_trace_kernels.json`,
`model_dispatch.json`, `traffic_split.json`) and the ready-made
`traffic_split_bars.json` bars envelope. `build.py` wraps the raw reports into
existing kinds and emits **31 datasets** as `window.XDNA_VIZ`. Other raw files
(`trace_1core.json`, `gelu_sched.json`, `gelu_bundles_sched.json`) are inputs/artifacts,
not rendered datasets.

## Open the page

```bash
# from the repository root
xdg-open docs/viz/web/index.html      # or double-click it in a file manager
```

No server. A browser with `file://` + classic `<script>` support is enough
(Chrome/Chromium/Firefox/Safari current versions).

The dashboard uses eight lazy-rendered tabbed views — **Overview**, **Trace (1-core)**,
**Model trace**, **VLIW**, **Streams**, **Traffic**, **Host & power**, **Data**. The sticky tab bar supports
`role="tablist"`/`tab`/`tabpanel`, arrow keys, deep links (`#tab=vliw` or
`?tab=model-trace`), and calls `resize()` on ECharts instances when a panel becomes
visible. Only the active panel renders, so datasets are only charted when their
tab is opened.

Tab grouping:
- **Overview** — Speed of light, Roofline, Bubble, Aggregate bars, Histogram.
- **Trace (1-core)** — Timeline, Hierarchy, Flame, Latency hiding, Launches & metric lanes.
- **Model trace** — Qwen3-0.6B decode host timeline, tiles, diagnostics and status.
- **VLIW** — Bundle stream, GELU bundle table, model bundle table.
- **Streams** — Buffer streams (FIFO depth), GELU traffic amplification, measured bank conflicts/DMA.
- **Traffic** — Array-edge traffic split: dual-axis bar chart + per-stream table.
- **Host & power** — Host vs device, Estimated bandwidth, Host metrics (pmode + readback).
- **Data** — dataset/build manifest.

The sections below are the underlying views:

| Section | Dataset | Renderer |
|---|---|---|
| 01 Timeline | `trace_1core_timeline.viz.json` | ECharts `custom` floating bars, one row per track |
| 02 Hierarchy | `trace_1core_hierarchy.viz.json` | indented collapsible tree rows, dispatch → tile → windows/DMA/vector/stalls |
| 03 Host vs device | `trace_1core_host.viz.json` (kind `timeline`, x in **µs**) | wall / fdinfo device busy / host tax / device window cards per active dispatch; d0 warmup |
| 04 Model trace (Qwen3-0.6B decode) | `model_trace_host.viz.json` + `model_trace_tiles.viz.json` + `model_trace_diagnostics.viz.json` | Qwen3-0.6B decode host timeline (10 dispatches, host cards), trace tile table, trace diagnostics; windows are `_tile` kernel calls |
| Model trace: Per-dispatch panorama | `model_dispatch.json` (raw `xdna.dispatch/v1`, wrapped as `table`) | wall, host tax, tax % of wall, windows, windows/tile, median cycles per dispatch |
| Model trace: Kernel calls per dispatch | `model_trace_kernels.json` (raw `xdna.trace/v1`, wrapped as `table`) | d2–d5 exact dispatch split, windows/tiles/median/total cycles and windows per tile; `dispatch_source=meta_windows_total` |
| 05 Flame | `trace_1core_flame.viz.json` | d3 v7 + d3-flame-graph, width = ns |
| 06 VLIW bundles | `gelu_bundles.viz.json` (kind `bundle_table`) | per-loop GELU bundle table: stage, slot columns, NOPs, post-RA asm |
| 07 Model bundles | `model_bundles.viz.json` (kind `bundle_table`) | 8-loop Qwen3-0.6B Q4_1 fused-kernel TOC + bundle/instruction table; model profiling status card |
| 08 Bundle stream | `model_stream.viz.json` + `gelu_stream.viz.json` (kind `bundle_stream`) | CFG (18 nodes/30 edges for model) + multi-select 7-slot-row swimlane, node boundaries, on-demand table |
| 09 Launches & metric lanes | `trace_1core_launches.viz.json` (kind `table`) + `trace_1core_lanes.viz.json` (kind `lanes`) | HTML launch table + 512-cycle sampled lanes; row click syncs dispatch |
| 10 Speed of light | `sol.viz.json` | bars, fraction of hardware peak, 100% markLine |
| 11 Roofline | `roofline.viz.json` (kind `roofline`) | ECharts scatter + flat/slope ceilings on log axes |
| 12 Estimated bandwidth | `trace_1core_bandwidth.viz.json` (kind `lanes`) | estimated GB/s line/area; dashed 14.48 GB/s reference peak |
| 13 Latency hiding | `trace_1core_activity_timeline.viz.json` + `trace_1core_overlap.viz.json` | custom multi-row timeline + overlap bars |
| 14 Bubble budget | `bubble.viz.json` | stacked bars, static cycle budget |
| 15 Bars | `pmode`, `vliw`, `coverage` | ECharts bar; stacked when `payload.stacked` |
| 16 Line | `readback.viz.json` | ECharts line + `markLine` annotations |
| 17 Histogram | `trace_1core_histogram.viz.json` | ECharts bars, x labels are cycle ranges |
| Streams: Buffer streams | `model_buffers.json` (raw `xdna.buffers/v1`, wrapped as `bars`) | in-flight bytes per column vs bytes needed at 1 µs; 9B decode design; FIFO depth |
| Streams: GELU traffic | `gelu_traffic.json` (raw `xdna.traffic/v1`, wrapped as `table`) | channel/BD/byte table + 1.00× amplification; GELU fixture |
| Streams: Bank conflicts | hardcoded measured counters | core L1 conflicts, memtile banks 0–15 (not yet run), shim finished BDs |
| Traffic: Array-edge traffic | `traffic_split_bars.json` (bars) + `traffic_split.json` (raw `xdna.split/v1`, wrapped as `table`) | dual-axis MB/events chart + per-stream A/C/D/X table, amplification, source; 1 byte-less stream |
| 18 Data | build manifest | dataset table (31 datasets), source SHA-256, versions |

**Model trace note:** d0 is 2353.3 µs wall (2120.4 busy + 232.8 tax, warmup); d1 is 208.0 µs
wall (90.9 busy + 117.1 tax) — host tax ≈ 117 µs on a 208 µs dispatch. A trace window is
one `_tile` kernel call (~1k cycles). With `ARTLITE_PROFILE_COUNT_WINDOWS=1`,
`dispatch_source=meta_windows_total` gives the exact per-dispatch split; without
that switch it is approximate and the report warns `W_DISPATCH_GUESS`.

**Bundle tables** (`gelu_bundles`, `model_bundles`) are **static post-RA
assembly**, not runtime PC traces. Loop names are shown as exported; model
names are mangled `gqd_*` dequant/GEMV stages. The renderer draws rows =
bundles, columns = slots (`lda ldb st vec mv alu lng`), cell intensity = ops,
and the per-bundle instruction list with `nopa/nopb/nops/nopx/nopv…` muted.
Only the selected loop is rendered; the model section has an 8-loop
table-of-contents with II and bundle count.

**Bundle stream** is the CFG + swimlane overview. The CFG has **18 nodes / 30
edges** for the model (13 self-loops) and 5 / 8 for GELU; node labels are short
function names with `II ×iters`, and loop nodes carry `↻ ×iters` arcs. `next`
edges are program order; hardware loops are self-edges because there is no
branch back to the header (`lc/ls/le`). Multi-select nodes (default all) are
concatenated into a single **7-slot-row swimlane** on x = concatenated bundle
index, with dashed node boundaries and labels. `Select all`/`Clear` and a
per-node summary (bundles/II/iters/cycles) sit next to the selection; the
detail table is opened on demand. Static post-RA asm in emission order, not a
runtime PC trace; functions without loop metadata still appear.

**Model profiling status** (hardcoded measured note in the model bundles
section, Qwen3-0.6B Q4_1): counters ✅ `samples=4 metrics=192`, phases ✅,
static bundles ✅, trace ❌ (`full-ELF can’t take trace lowering`).

A **diagnostics panel** sits under the header:
`trace_1core_diagnostics.viz.json` (kind `diagnostics`) renders warn/info badges
and the `W_*` / `I_*` items with severity colours. The warn count is also in a
header chip.

### Units / conventions

- Timeline, hierarchy, flame and activity timelines are **ns**; the host/device
  timeline is **µs** (`units.x = "us"`). Axes convert ns to µs/ms at render time;
  host tooltips show µs and ms. Histogram x is cycles; readback y is µs.
- `category: "suspect"` intervals are red/hatched; their width is not kernel
  time. In the host view the suspect row is **host gap** between dispatches.
- **Host vs device:** host wall is `perf_counter` submit→dispatch return;
  **host tax = wall − fdinfo device busy**. Dispatch 0 is warmup and includes
  context/PDI setup: wall 660.840 µs = busy 187.045 + tax 473.795; dispatch 1:
  wall 194.374 = busy 68.408 + tax 125.966. Stat cards and callout follow the
  active dispatch; the warmup badge appears only for d0.
- **Estimated bandwidth:** derived from `2048 B/call × windows / time`; it is
  **logical traffic, NOT measured DRAM bandwidth**. Dashed reference is
  14.48 GB/s; estimated max ~11.10 GB/s for dispatch 0.
- **Hierarchy:** labels are mlir-aie trace packet ids, not physical tiles. Group
  rows have no bars; the tree coalesces ≤4 ns gaps for ECharts performance
  (12,121 intervals → 2,733 drawn), exact intervals remain in the
  latency/activity view.
- **Launches:** row click selects the active dispatch and synchronizes the
  timeline zoom, host cards/timeline, metric lanes and estimated-bandwidth panel.
  `window.XDNA_VIZ_ACTIVE_DISPATCH` exposes the selection. Bundle tables are
  static and unaffected by the dispatch switch.
- **Metric lanes:** 512-cycle busy fractions, not hardware counters.
- **Roofline / SOL** use export values; `distance` is `roof / achieved`.

## Renderer architecture / how to add a renderer

Renderers are classic scripts loaded before `app.js`; no modules, no bundler.

- `core.js` owns shared state, utilities, the dispatch bus and the registry.
- Every renderer calls either:
  - `XDNA_APP.register(kind, fn)` — fallback for a whole kind; or
  - `XDNA_APP.registerDataset(key, fn)` — override for one export key.
- `app.js` has a `RENDER_KEYS` list and calls `renderKey(key)`; the registry
  resolves dataset override first, then kind fallback.
- Renderers use `XDNA_APP.mountECharts(...)`, `statCard`, `noteBlock`,
  `setText`, etc.; active-dispatch listeners use
  `XDNA_APP.onActiveDispatch(fn)`.
- `renderers/bundles.js` is intentionally shared: it registers kind
  `bundle_table` for `gelu_bundles`, then registers `model_bundles` via
  `registerDataset` with different DOM ids. No second file is needed when the
  data shape is the same.
- `renderers/bundleStream.js` handles kind `bundle_stream` and reads both
  `model_stream`/`gelu_stream` from `XDNA_APP.VIZ`: CFG + multi-select swimlane
  with a dataset selector. Its detail table reuses `XDNA_APP.bundleTableHtml`
  from `bundles.js` rather than duplicating table code.

To add one:

1. Put `docs/viz/data/<stem>.viz.json` in place and run `build.py`.
2. Create `renderers/<name>.js` (or register the new stem in an existing
   same-shape renderer) and register it:
   ```js
   (function (X) {
     "use strict";
     X.register("mykind", function renderMyKind(data, ctx) { /* ... */ });
     // or: X.registerDataset("<stem>", renderMyView);
   })(window.XDNA_APP);
   ```
3. Add a `<script src="renderers/<name>.js"></script>` before `app.js`.
4. Add the `<section>`/chart container to `index.html`, and add the stem to
   `RENDER_KEYS` in `app.js`.
5. `node --check` the module, then run `build.py --check` and the headless
   screenshot check.

## Rebuild `data.js`

`data.js` is generated and **must not be hand-edited**:

```bash
python3 docs/viz/web/build.py            # writes docs/viz/web/data.js
python3 docs/viz/web/build.py --check    # validate inputs only, write nothing
```

The script reads `docs/viz/data/*.viz.json` plus the raw buffer/traffic reports
(currently **31 datasets total**), validates the
`xdna.viz/v1` envelope and per-kind payloads (`timeline`, `flame`, `bars`,
`line`, `histogram`, `roofline`, `diagnostics`, `table`, `lanes`,
`bundle_table`, `bundle_stream`), assigns `window.XDNA_VIZ` keyed by file stem and adds a
deterministic `window.XDNA_VIZ_BUILD` manifest (SHA-256 digest + per-file
hashes). Rebuilding from unchanged JSON is byte-identical.

## Verify

```bash
cd /path/to/xdna-prof
python3 docs/viz/web/build.py
node --check docs/viz/web/core.js
for f in docs/viz/web/renderers/*.js docs/viz/web/app.js; do node --check "$f"; done
node --check docs/viz/web/data.js
```

Headless render (Playwright + Chrome for Testing 159 / Chromium 1255):

```bash
npx playwright screenshot --full-page \
  "file://$PWD/docs/viz/web/index.html" /tmp/viz/web19.png
# per-tab screenshots: /tmp/viz/web15-{overview,trace,model-trace,vliw,host-power,data}.png
# Streams tab: /tmp/viz/web16.png
# Model trace tab: /tmp/viz/web18.png
# Traffic tab: /tmp/viz/web19.png
```

Expected `window.XDNA_VIZ_STATUS`:

```json
{"ok": true, "datasets": 31, "expectedDatasets": 31, "charts": 22,
 "canvases": 23, "flameSvgs": 1, "errors": [],
 "activeDispatch": 0, "lanesSeries": 5, "bandwidthSeries": 1,
 "stream": {"dataset": "model_stream", "functions": 13, "bundles": 1038,
            "slotRows": 7, "cfg": {"nodes": 18, "edges": 30, "loops": 13},
            "selectedNodes": 18, "concatenatedBundles": 818},
 "diagnostics": {"info": 1, "warn": 1, "error": 0}}
```

**22 charts after all tabs have been opened:** timeline, hierarchy, host/device,
model host/device, flame, bundle-stream CFG, bundle-stream swimlane, buffer
streams, array-edge traffic, metric lanes, estimated bandwidth, SOL, roofline,
activity, overlap, bubble, 2 `pmode` panels, vliw, coverage, readback, histogram.
Bundle/table traffic + launch table + diagnostics panels are HTML; model trace
contributes one host timeline chart only. Charts are lazy: an initial Overview load
reports only its own charts.
**23 canvases** because the dense activity custom series uses three canvas
layers. Request log has **zero** non-`file:` URLs.

## Vendored libraries

| Library | Version | File | License |
|---|---|---|---|
| ECharts | 5.6.0 | `vendor/echarts.min.js` | Apache-2.0 |
| d3 | 7.9.2 | `vendor/d3.min.js` | ISC |
| d3-flame-graph | 5.0.0 | `vendor/d3-flamegraph.umd.min.js` | Apache-2.0 |

They were installed from npm and copied from their published `dist/` bundles.
`d3-flame-graph`'s UMD factory is at `window.flamegraph.default`; tooltip at
`window.flamegraph.tooltip`. License texts are in `vendor/licenses/`.
