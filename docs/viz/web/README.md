# XDNA viz dashboard (offline, static)

A single-page chart dashboard for the `xdna-prof` `xdna.viz/v1` exports.
It is **fully offline**: all datasets and all JS libraries are local files,
there is no `fetch`, no CDN, no HTTP server and no build step at run time.
Double-click `index.html` (a `file://` URL) and the page works.

```
docs/viz/web/
├── index.html                  # header/status, diagnostics, nav, chart cards (EN + 中文)
├── app.js                      # ECharts + d3-flame-graph + launch/hierarchy UI
├── data.js                     # GENERATED: window.XDNA_VIZ = <16 datasets> (~4.3 MB)
├── build.py                    # reads ../data/*.viz.json, writes data.js
├── README.md                   # this file
└── vendor/
    ├── echarts.min.js          # ECharts 5.6.0            (Apache-2.0)
    ├── d3.min.js               # d3 7.9.2                 (ISC)
    ├── d3-flamegraph.umd.min.js# d3-flame-graph 5.0.0     (Apache-2.0)
    ├── d3-flamegraph.css       # d3-flame-graph styles
    └── licenses/               # upstream license texts
```

`docs/viz/data/` currently has **17 JSON files**: **16 `*.viz.json`** exports
plus the raw `trace_1core.json` report. `build.py` embeds the 16 `xdna.viz` datasets
(the raw report is not an envelope and is not rendered).

## Open the page

```bash
# from the repository root
xdg-open docs/viz/web/index.html      # or just double-click it in a file manager
```

No server. A browser with `file://` + classic `<script>` support is enough
(Chrome/Chromium/Firefox/Safari current versions). The page contains:

| Section | Dataset | Renderer |
|---|---|---|
| 01 Timeline | `trace_1core_timeline.viz.json` | ECharts `custom` floating bars, one row per track |
| 02 Hierarchy | `trace_1core_hierarchy.viz.json` | indented collapsible tree rows, dispatch → tile → class |
| 03 Flame | `trace_1core_flame.viz.json` | d3 v7 + d3-flame-graph, width = ns |
| 04 Launches & metric lanes | `trace_1core_launches.viz.json` (kind `table`) + `trace_1core_lanes.viz.json` (kind `lanes`) | HTML launch table + ECharts sampled lanes; row click syncs dispatch |
| 05 Speed of light | `sol.viz.json` | bars, fraction of hardware peak, 100% markLine |
| 06 Roofline | `roofline.viz.json` (kind `roofline`) | ECharts scatter + flat/slope ceilings on log axes |
| 07 Latency hiding | `trace_1core_activity_timeline.viz.json` + `trace_1core_overlap.viz.json` | custom multi-row timeline + overlap bars |
| 08 Bubble budget | `bubble.viz.json` | stacked bars, static cycle budget |
| 09 Bars | `pmode`, `vliw`, `coverage` | ECharts bar; stacked when `payload.stacked` |
| 10 Line | `readback.viz.json` | ECharts line + `markLine` annotations |
| 11 Histogram | `trace_1core_histogram.viz.json` | ECharts bars, x labels are cycle ranges |
| 12 Data | build manifest | dataset table, source SHA-256, versions |

A **diagnostics panel** sits under the header (not a chart section):
`trace_1core_diagnostics.viz.json` (kind `diagnostics`) renders warn/info badges
and the `W_*` / `I_*` items with severity colours. The warn count is also in a
header chip.

### Units / conventions

- Timeline, hierarchy, flame and activity timelines are **ns**. The axes
  convert ns to **µs** (or **ms** for larger spans) at render time; tooltips
  show both ns and the converted value. Histogram x is **cycles**; readback y
  is **µs**.
- `category: "suspect"` intervals are drawn **red + hatched**; they come from
  a dropped trace marker and their width is **not** kernel time.
- **Hierarchy** labels are mlir-aie **trace packet ids** (`tile(2,0)`), not
  physical tile coordinates. Group rows deliberately have no bars; only class
  rows carry intervals. To keep ECharts fast, the tree coalesces sub-pixel gaps
  (≤4 ns) for drawing (11,992 intervals → 2,604 drawn); exact intervals remain
  in the latency/activity view. Collapse/expand uses the group buttons above
  the chart (`dispatch 0`, `dispatch 0 › tile(2,0)`, …).
- **Launches**: the HTML table is the cross-chart selector. Clicking a row
  sets the active dispatch, zooms the timeline and switches the lanes panel.
  `window.XDNA_VIZ_ACTIVE_DISPATCH` exposes the current selection.
- **Metric lanes**: **512-cycle busy fractions** per class (the XDNA analogue
  of Nsight's sampled GPU metrics), **not hardware counters**. Five overlaid
  line/area series per panel; the dispatch selector switches panels.
- Flame frames carry `meta.cycles` and `meta.suspect`; suspect frames are red.
- Bar y labels come from `payload.y_label`, legends from `payload.series`.
  `pmode` mixes MHz and µs, so it is split into two unit panels.
- **Roofline:** x = ops/byte (log), y = ops/cycle (log), flat line = issue
  width, slope line = DDR read. `distance` is a ratio (`roof / achieved`), not
  an absolute gap.
- **SOL:** 100% is the hardware ceiling, not an achievable target. If no bar
  clears 50%, the card calls the kernel latency-bound.
- **Latency hiding:** an earlier activity export subtracted the dispatch anchor
  twice, producing negative timestamps. `app.js` guards the fix with
  `min(start) < 0`; the current export has all starts ≥ 0, so **no offset is
  applied**. Coverage fractions (36.4% DMA, 47.7% vector, 16.5% overlap,
  6.1% stalls) match `trace_1core_overlap.viz.json`.

## Rebuild `data.js`

`data.js` is generated and **must not be hand-edited**:

```bash
python3 docs/viz/web/build.py            # writes docs/viz/web/data.js
python3 docs/viz/web/build.py --check    # validate inputs only, write nothing
```

The script:

1. globs `docs/viz/data/*.viz.json` (currently **16** files);
2. validates the `xdna.viz/v1` envelope and the payload shape for each kind
   (`timeline`, `flame`, `bars`, `line`, `histogram`, `roofline`,
   `diagnostics`, `table`, `lanes`);
3. assigns each document to `window.XDNA_VIZ`, keyed by the file stem
   (`trace_1core_timeline`, `trace_1core_hierarchy`, `trace_1core_diagnostics`,
   `trace_1core_launches`, `trace_1core_lanes`, …);
4. adds `window.XDNA_VIZ_BUILD` with a deterministic SHA-256 digest,
   per-file hashes and counts.

Output is deterministic: rebuilding from unchanged JSON is byte-identical
(there is no build timestamp). Run it again after adding/replacing an export in
`docs/viz/data/`. A new dataset also needs a matching renderer branch in
`app.js`; the data table and build manifest update automatically.

## Vendored libraries

| Library | Version | File | License |
|---|---|---|---|
| ECharts | 5.6.0 | `vendor/echarts.min.js` | Apache-2.0 |
| d3 | 7.9.2 | `vendor/d3.min.js` | ISC |
| d3-flame-graph | 5.0.0 | `vendor/d3-flamegraph.umd.min.js` | Apache-2.0 |

They were installed from npm and copied from their published `dist/`
directories; no runtime rewriting. `d3-flame-graph`'s UMD bundle exposes the
factory at `window.flamegraph.default` (hence `app.js` uses
`window.flamegraph.default || window.flamegraph`) and the default tooltip at
`window.flamegraph.tooltip`. License texts are in `vendor/licenses/`.

## Verify

```bash
cd /home/zyc/Github/xdna-prof
python3 docs/viz/web/build.py
node --check docs/viz/web/app.js
node --check docs/viz/web/data.js
```

Headless render (verified with Playwright + Chrome for Testing 159 /
Chromium 1255 at 1440×1000; mobile checked at 390×844). With Playwright installed:

```bash
npx playwright screenshot --full-page \
  "file:///home/zyc/Github/xdna-prof/docs/viz/web/index.html" /tmp/viz/web6.png
```

During development the page was also inspected with `page.evaluate()`:
`window.XDNA_VIZ_STATUS` is

```json
{"ok": true, "datasets": 16, "expectedDatasets": 16, "charts": 15,
 "canvases": 16, "flameSvgs": 1, "errors": [],
 "activeDispatch": 0, "lanesSeries": 5,
 "diagnostics": {"info": 1, "warn": 1, "error": 0}}
```

and the request log contains **zero** non-`file:` URLs. Fifteen charts: 1
timeline, 1 hierarchy, 1 flame, 1 SOL, 1 roofline, 1 activity timeline, 1
overlap, 1 bubble, 1 lanes, 2 split `pmode` panels, 1 `vliw`, 1 `coverage`,
1 `readback`, 1 histogram. `canvases` is 16 because the dense activity custom
series uses three canvas layers. The launch table and diagnostics panel are
HTML, not charts.

## Design notes

- **Timeline is the primary trace view.** 64 windows per dispatch at ~180 ns
  are ~7 px wide at full span; slider/inside zoom and per-bar hit areas make
  them inspectable. The active dispatch is highlighted and `Fit all` restores
  the full 30.6 µs trace.
- **Hierarchy** is the Nsight-style tree: dispatch and tile rows are structural; class rows show merged DMA/vector/stall activity. Collapsing a dispatch removes its tile subtree; collapsing a tile removes its class rows.
- **Launches / lanes** make the trace interactive: the launch row is the
  dispatch selector, and the sampled lanes switch together with the timeline
  zoom. The active dispatch is shown in pills and in
  `window.XDNA_VIZ_ACTIVE_DISPATCH`.
- **Flame ordering is preserved** (`.sort(false)`), so calls read left-to-right
  in dispatch order rather than alphabetically.
- **Roofline / SOL** are the “where are we against hardware?” views; both fail
  loudly if the export lacks shape inputs instead of fabricating a ceiling.
- **No dark magic**: no bundler, no module loader, no fetch, no external fonts.
  The only non-local dependency would be a browser; all assets are in this
  directory.
