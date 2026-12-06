# XDNA viz dashboard (offline, static)

A single-page, Nsight-style dashboard for the `xdna-prof` `xdna.viz/v1` exports.
It is **fully offline**: all datasets and all JS libraries are local files,
there is no `fetch`, no CDN, no HTTP server and no build step at run time.
Double-click `index.html` (a `file://` URL) and the page works.

```
docs/viz/web/
├── index.html                  # header, diagnostics, 14-section nav, chart cards
├── data.js                     # GENERATED: window.XDNA_VIZ = <18 datasets> (~4.3 MB)
├── core.js                     # shared state/utilities/registry/dispatch bus
├── app.js                      # bootstrap: render loop, data table, chrome/status
├── renderers/                  # one module per kind / specialized view
│   ├── timeline.js             # flat trace + host-vs-device
│   ├── hierarchy.js            # collapsible dispatch → tile → class tree
│   ├── flame.js                # d3-flame-graph
│   ├── bars.js                 # generic bars + vliw/coverage/pmode/bubble
│   ├── sol.js                  # speed of light
│   ├── roofline.js             # roofline point + ceilings
│   ├── line.js                 # readback
│   ├── histogram.js            # window duration histogram
│   ├── activity.js             # 5-row latency-hiding timeline
│   ├── overlap.js              # latency coverage bars
│   ├── diagnostics.js          # diagnostics badge/panel
│   ├── launches.js             # launch table (cross-chart selector)
│   ├── lanes.js                # 512-cycle sampled metric lanes
│   └── bandwidth.js            # estimated bandwidth lanes
├── build.py                    # reads ../data/*.viz.json, writes data.js
├── README.md                   # this file
└── vendor/                     # local ECharts/d3/d3-flame-graph + licenses
```

`docs/viz/data/` currently has **18 `*.viz.json`** exports; `build.py`
embeds those 18 as `window.XDNA_VIZ`. The raw `trace_1core.json` and
`gelu_sched.json` are inputs/artifacts, not `xdna.viz` datasets.

## Open the page

```bash
# from the repository root
xdg-open docs/viz/web/index.html      # or double-click it in a file manager
```

No server. A browser with `file://` + classic `<script>` support is enough
(Chrome/Chromium/Firefox/Safari current versions). The page contains:

| Section | Dataset | Renderer |
|---|---|---|
| 01 Timeline | `trace_1core_timeline.viz.json` | ECharts `custom` floating bars, one row per track |
| 02 Hierarchy | `trace_1core_hierarchy.viz.json` | indented collapsible tree rows, dispatch → tile → windows/DMA/vector/stalls |
| 03 Host vs device | `trace_1core_host.viz.json` (kind `timeline`, x in **µs**) | host submit→return vs device windows; stat cards show wall / fdinfo busy / host tax / device window, and follow the active dispatch (d0 660.8 µs wall, tax 473.8, warmup; d1 194.4 / 126.0) |
| 04 Flame | `trace_1core_flame.viz.json` | d3 v7 + d3-flame-graph, width = ns |
| 04b VLIW bundles | `gelu_bundles.viz.json` (kind `bundle_table`) | per-loop bundle table: `stage = index % II`, slot columns (`lda ldb st vec mv alu lng`), nops, post-RA instruction text |
| 05 Launches & metric lanes | `trace_1core_launches.viz.json` (kind `table`) + `trace_1core_lanes.viz.json` (kind `lanes`) | HTML launch table + 512-cycle sampled lanes; row click syncs dispatch |
| 06 Speed of light | `sol.viz.json` | bars, fraction of hardware peak, 100% markLine |
| 07 Roofline | `roofline.viz.json` (kind `roofline`) | ECharts scatter + flat/slope ceilings on log axes |
| 08 Estimated bandwidth | `trace_1core_bandwidth.viz.json` (kind `lanes`) | estimated GB/s line/area; dashed 14.48 GB/s reference peak |
| 09 Latency hiding | `trace_1core_activity_timeline.viz.json` + `trace_1core_overlap.viz.json` | custom multi-row timeline + overlap bars |
| 10 Bubble budget | `bubble.viz.json` | stacked bars, static cycle budget |
| 11 Bars | `pmode`, `vliw`, `coverage` | ECharts bar; stacked when `payload.stacked` |
| 12 Line | `readback.viz.json` | ECharts line + `markLine` annotations |
| 13 Histogram | `trace_1core_histogram.viz.json` | ECharts bars, x labels are cycle ranges |
| 14 Data | build manifest | dataset table (19 datasets), source SHA-256, versions |

`gelu_bundles.viz.json` comes from `xdna-sched schedule --bundles`: the VLIW
bundle sequence is **static post-RA assembly**, not a runtime PC trace, and the
nop variants are slot fillers. It is the "see the instruction sequence and
annotate it" view; dynamic per-instruction annotation needs PC sampling
(`TraceMode.EventPC`) and a PC→bundle map, which is not implemented.

A **diagnostics panel** sits under the header:
`trace_1core_diagnostics.viz.json` (kind `diagnostics`) renders warn/info badges
and the `W_*` / `I_*` items with severity colours. The warn count is also in a
header chip.

### Units / conventions

- Timeline, hierarchy, flame and activity timelines are **ns**; the host/device
  timeline is **µs** (the payload says `units.x = "us"`). Axes convert ns to
  µs/ms at render time; host tooltips show µs and ms. Histogram x is cycles;
  readback y is µs.
- `category: "suspect"` intervals are red/hatched; their width is not kernel
  time. In the host view, the suspect row is specifically **host gap** between
  dispatches.
- **Host vs device:** host dispatch is `perf_counter` submit→return (the first
  call includes context/PDI setup, and the span includes device wait, not only
  host tax; output sync is outside it). Device windows is first→last kernel
  window. Dispatch 0 is
  **1,115.9 µs host vs 13.1 µs device** (~85×), dispatch 1 is 121.5 µs host
  and the gap is 348.9 µs. Host is the bottleneck, not the NPU.
- **Estimated bandwidth:** derived as `2048 B/call × windows / time`; it is
  **logical traffic, NOT measured DRAM bandwidth**. The dashed line is the
  14.48 GB/s reference peak (8 B/cyc × 1 channel at 1.81 GHz). Estimated max
  is ~11.10 GB/s for dispatch 0.
- **Hierarchy** labels are mlir-aie **trace packet ids**, not physical tile
  coordinates. Group rows have no bars. The tree coalesces sub-pixel gaps
  (≤4 ns) for ECharts performance (12,120 intervals → 2,732 drawn);
  exact intervals remain in the latency/activity view.
- **Launches:** clicking a row selects the active dispatch and synchronizes
  the timeline zoom, host timeline, metric lanes and estimated-bandwidth panel.
  `window.XDNA_VIZ_ACTIVE_DISPATCH` exposes the selection.
- **Metric lanes:** 512-cycle busy fractions, not hardware counters.
- Flame frames carry `meta.cycles` / `meta.suspect`; suspect frames are red.
- **Roofline / SOL** use export values; `distance` is `roof / achieved`, not
  an absolute gap.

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

To add one:

1. Put `docs/viz/data/<stem>.viz.json` in place and run `build.py`.
2. Create `renderers/<name>.js` and register it:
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

The script globs `docs/viz/data/*.viz.json` (currently **18**), validates the
`xdna.viz/v1` envelope and per-kind payloads (`timeline`, `flame`, `bars`,
`line`, `histogram`, `roofline`, `diagnostics`, `table`, `lanes`), assigns
`window.XDNA_VIZ` keyed by file stem and adds a deterministic
`window.XDNA_VIZ_BUILD` manifest (SHA-256 digest + per-file hashes). Rebuilding
from unchanged JSON is byte-identical.

## Verify

```bash
cd /home/zyc/Github/xdna-prof
python3 docs/viz/web/build.py
node --check docs/viz/web/core.js
for f in docs/viz/web/renderers/*.js docs/viz/web/app.js; do node --check "$f"; done
node --check docs/viz/web/data.js
```

Headless render (Playwright + Chrome for Testing 159 / Chromium 1255):

```bash
npx playwright screenshot --full-page \
  "file:///home/zyc/Github/xdna-prof/docs/viz/web/index.html" /tmp/viz/web8.png
```

Expected `window.XDNA_VIZ_STATUS`:

```json
{"ok": true, "datasets": 18, "expectedDatasets": 18, "charts": 17,
 "canvases": 18, "flameSvgs": 1, "errors": [],
 "activeDispatch": 0, "lanesSeries": 5, "bandwidthSeries": 1,
 "diagnostics": {"info": 1, "warn": 1, "error": 0}}
```

**17 charts:** timeline, hierarchy, host/device, flame, metric lanes, estimated
bandwidth, SOL, roofline, activity, overlap, bubble, 2 `pmode` panels, vliw,
coverage, readback, histogram. Launch table + diagnostics are HTML.
**18 canvases** because the dense activity custom series uses three canvas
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
