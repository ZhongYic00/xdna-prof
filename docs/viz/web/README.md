# XDNA viz dashboard (offline, static)

A single-page chart dashboard for the `xdna-prof` `xdna.viz/v1` exports.
It is **fully offline**: all seven datasets and all JS libraries are local
files, there is no `fetch`, no CDN, no HTTP server and no build step at run
time. Double-click `index.html` (a `file://` URL) and the page works.

```
docs/viz/web/
├── index.html                  # header/status, section nav, chart cards (EN + 中文)
├── app.js                      # ECharts + d3-flame-graph renderers
├── data.js                     # GENERATED: window.XDNA_VIZ = <7 datasets>
├── build.py                    # reads ../data/*.viz.json, writes data.js
├── README.md                   # this file
└── vendor/
    ├── echarts.min.js          # ECharts 5.6.0            (Apache-2.0)
    ├── d3.min.js               # d3 7.9.2                 (ISC)
    ├── d3-flamegraph.umd.min.js# d3-flame-graph 5.0.0     (Apache-2.0)
    ├── d3-flamegraph.css       # d3-flame-graph styles
    └── licenses/               # upstream license texts
```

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
| 02 Flame | `trace_1core_flame.viz.json` | d3 v7 + d3-flame-graph, width = ns |
| 03 Bars | `pmode`, `vliw`, `coverage` | ECharts bar; stacked when `payload.stacked` |
| 04 Line | `readback.viz.json` | ECharts line + `markLine` annotations |
| 05 Histogram | `trace_1core_histogram.viz.json` | ECharts bars, x labels are cycle ranges |
| 06 Data | build manifest | dataset table, source SHA-256, versions |

### Units / conventions

- Timeline and flame values are **ns**. The timeline axis converts ns to
  **µs** (or **ms** for larger spans) at render time; tooltips show both ns and
  the converted value. Histogram x is **cycles**; readback y is **µs**.
- `category: "suspect"` intervals are drawn **red + hatched**; they come from
  a dropped trace marker and their width is **not** kernel time. The timeline
  section explains this inline.
- Flame frames carry `meta.cycles` and `meta.suspect`; suspect frames are red
  in the flame graph and the hover tooltip says why.
- Bar y labels come from `payload.y_label`, legends from `payload.series`.
  `pmode` mixes MHz and µs, so it is split into two unit panels.

## Rebuild `data.js`

`data.js` is generated and **must not be hand-edited**:

```bash
python3 docs/viz/web/build.py            # writes docs/viz/web/data.js
python3 docs/viz/web/build.py --check    # validate inputs only, write nothing
```

The script:

1. globs `docs/viz/data/*.viz.json` (currently 7 files);
2. validates the `xdna.viz/v1` envelope and the payload shape for each kind;
3. assigns each document to `window.XDNA_VIZ`, keyed by the file stem
   (`trace_1core_timeline`, `trace_1core_flame`, …);
4. adds `window.XDNA_VIZ_BUILD` with a deterministic SHA-256 digest,
   per-file hashes and counts.

Output is deterministic: rebuilding from unchanged JSON is byte-identical
(there is no build timestamp). Run it again after adding/replacing an export in
`docs/viz/data/`. A new dataset also needs a matching renderer branch in
`app.js`; the data table updates automatically.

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
Chromium 1255 at 1440×1000 and 390×844 viewports). With Playwright installed:

```bash
npx playwright screenshot --full-page \
  "file:///home/zyc/Github/xdna-prof/docs/viz/web/index.html" /tmp/xdna-dashboard.png
```

During development the page was also inspected with `page.evaluate()`:
`window.XDNA_VIZ_STATUS` must be

```json
{"ok": true, "datasets": 7, "expectedDatasets": 7, "charts": 8,
 "canvases": 7, "flameSvgs": 1, "errors": [], "httpRequests": []}
```

Eight charts: 1 timeline + 1 flame + 2 split `pmode` panels + 1 `vliw` +
1 `coverage` + 1 `readback` + 1 histogram. A full-page screenshot from the
verification run is `docs/figures`-independent and lives outside this directory;
the numbers above are reproducible from the status object.

## Design notes

- **Timeline is the primary view.** 64 windows per dispatch at ~180 ns are
  ~7 px wide at full span; the slider/inside zoom and per-bar hit areas make
  them inspectable, and tooltips carry `label/start/end/cycles/dispatch`.
  Track labels are split into `run N dispatch M / tile(...)`.
- **Flame ordering is preserved** (`.sort(false)`), so calls read left-to-right
  in dispatch order rather than alphabetically.
- **No dark magic**: no bundler, no module loader, no fetch, no external fonts.
  The only non-local dependency would be a browser; all assets are in this
  directory.
