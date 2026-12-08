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
- `X.registerDataset(stem, fn)` overrides one export key.
- `renderers/bundles.js` is shared by `gelu_bundles` and `model_bundles`:
  the kind fallback handles GELU, and a `registerDataset` registration gives
  the model table its own DOM ids. Add another same-shape dataset there rather
  than cloning the renderer.
- `renderers/bundleStream.js` renders kind `bundle_stream` as a CFG plus a
  multi-select slot-row swimlane; it reads both `model_stream` and
  `gelu_stream` from `XDNA_APP.VIZ` and reuses `XDNA_APP.bundleTableHtml` for
  its opt-in detail table.
- Use `X.mountECharts`, `X.statCard`, `X.noteBlock`, `X.setText`,
  `X.onActiveDispatch`, `X.registerAction` from the core API.
- Add the file to `index.html` before `app.js`, add the dataset key to
  `RENDER_KEYS` in `app.js`, then run `build.py` and `node --check`.
