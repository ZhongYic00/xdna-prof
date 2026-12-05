# Vendored libraries

These files are copied verbatim from the published npm `dist/` bundles so the
dashboard runs from `file://` with no CDN and no runtime network access.

| File | Package | Version | License | Source |
|---|---|---|---|---|
| `echarts.min.js` | `echarts` | 5.6.0 | Apache-2.0 | https://www.npmjs.com/package/echarts/v/5.6.0 |
| `d3.min.js` | `d3` | 7.9.2 | ISC | https://www.npmjs.com/package/d3/v/7.9.2 |
| `d3-flamegraph.umd.min.js` | `d3-flame-graph` | 5.0.0 | Apache-2.0 | https://www.npmjs.com/package/d3-flame-graph/v/5.0.0 |
| `d3-flamegraph.css` | `d3-flame-graph` | 5.0.0 | Apache-2.0 | same package, `dist/d3-flamegraph.css` |

License texts are in `licenses/`.

## Notes

- `d3-flame-graph` 5.x publishes a UMD bundle whose factory is exposed at
  `window.flamegraph.default`; its default tooltip helper is at
  `window.flamegraph.tooltip.defaultFlamegraphTooltip()`. `app.js` accounts for
  this.
- ECharts exposes `window.echarts`; d3 exposes `window.d3`.
- These are classic scripts (no ES modules) deliberately, so double-clicking
  `index.html` works without a local server.

## Refresh

```bash
mkdir -p /tmp/vizvendor && cd /tmp/vizvendor
npm init -y
npm install echarts@5.6.0 d3@7.9.2 d3-flame-graph@5.0.0
cp node_modules/echarts/dist/echarts.min.js            /path/to/docs/viz/web/vendor/
cp node_modules/d3/dist/d3.min.js                      /path/to/docs/viz/web/vendor/
cp node_modules/d3-flame-graph/dist/d3-flamegraph.umd.min.js /path/to/docs/viz/web/vendor/
cp node_modules/d3-flame-graph/dist/d3-flamegraph.css  /path/to/docs/viz/web/vendor/
```

Then update the version table above and `README.md` if versions change.
