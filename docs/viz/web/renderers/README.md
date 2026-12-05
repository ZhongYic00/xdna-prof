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
