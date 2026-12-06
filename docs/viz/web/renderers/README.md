# Renderers

Each file is a classic script that registers into `window.XDNA_APP`:

```js
(function (X) {
  "use strict";
  var state = X.state;
  X.register("mykind", function (data, ctx) { /* ... */ });
})(window.XDNA_APP);
```

- `X.register(kind, fn)` is the fallback for a whole `xdna.viz` kind.
- `X.registerDataset(stem, fn)` overrides one export key (e.g. `trace_1core_host`).
- Use `X.mountECharts`, `X.statCard`, `X.noteBlock`, `X.setText`,
  `X.onActiveDispatch`, `X.registerAction` from the core API.
- Add the file to `index.html` before `app.js`, add the dataset key to
  `RENDER_KEYS` in `app.js`, then run `build.py` and `node --check`.

## Files

| file | kinds / datasets |
|---|---|
| `timeline.js` | `timeline` (flat + `trace_1core_host`) |
| `hierarchy.js` | `trace_1core_hierarchy` (collapsible tree) |
| `flame.js` | `flame` (d3-flame-graph) |
| `bundles.js` | `bundle_table` (`gelu_bundles`) |
| `bars.js` | `bars` (`pmode`, `vliw`, `coverage`, `trace_1core_overlap`) |
| `sol.js` / `roofline.js` / `line.js` / `histogram.js` | the matching kinds |
| `activity.js` | `trace_1core_activity_timeline` |
| `lanes.js` / `bandwidth.js` | sampled lanes and estimated GB/s |
| `diagnostics.js` / `launches.js` | header panel and HTML launch table |
