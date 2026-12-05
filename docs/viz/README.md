# xdna.viz/v1 — 给前端/队友的图数据接口

这里只定义**数据**，不定义渲染器。所有图都由 `scripts/export_viz.py` 从工具报告
（`xdna.trace/v1`、`xdna.prof/v1`、`xdna.sched/v1`）导出；示例在 `data/`。

## 信封

```json
{
  "schema": "xdna.viz/v1",
  "kind": "timeline | flame | bars | line | histogram",
  "title": "…",
  "subtitle": "…",
  "units": {"x": "ns", "y": "cycles"},
  "palette": {"window": "#3470c8", "suspect": "#c84646", "…": "…"},
  "notes": ["给读图人的一句话"],
  "payload": { …按 kind 而定… }
}
```

- 时间统一用 **ns**（timeline/flame）；`histogram` 的 x 是 **cycles**；`readback` 的 y 是 **us**。
- `palette` 是建议色，渲染器可忽略。
- 所有数值都是数字，不是字符串；缺值用 `null`。

## 四种 payload

### timeline（推荐替代原来的 flame 图）

```json
"payload": {
  "tracks": [
    {
      "id": "r0-d0-tile-2-0",
      "label": "run 0 dispatch 0 tile(2,0)",
      "intervals": [
        {"id": "…", "start": 0.0, "end": 181.8, "label": "call 0",
         "category": "window", "value": 329.0, "meta": {"dispatch": 0}}
      ]
    }
  ],
  "x_domain": [0, 23608.3],
  "x_label": "time since first window (ns)"
}
```

Chart.js 浮动条：

```js
const rows = data.payload.tracks.map(t => t.intervals.map(i => ({
  x: t.label, y: [i.start, i.end], category: i.category
})));
```

ECharts 可用 `custom` series（`renderItem` 用 `api.coord([start, y])` 和
`api.coord([end, y])` 画矩形），或把每个 track 画成一行。

### flame（d3-flame-graph 直接吃）

```json
"payload": {
  "root": {
    "name": "trace", "value": 23608.3,
    "children": [
      {"name": "dispatch 0", "value": 11804.1, "children": [
        {"name": "tile(2,0)", "value": 11804.1, "children": [
          {"name": "call 0", "value": 181.8, "meta": {"cycles": 329.0, "suspect": false}}
        ]}
      ]}
    ]
  }
}
```

`value` 是 ns；`meta.suspect=true` 的窗口是丢 marker 后的错配，别当 kernel 时间。

### bars（分组或堆叠）

```json
"payload": {
  "categories": ["1 worker", "2 workers", "8 workers"],
  "series": [
    {"name": "expected", "values": [64, 128, 512]},
    {"name": "captured", "values": [64, 128, 119]}
  ],
  "stacked": false,
  "y_label": "windows per dispatch"
}
```

ECharts：

```js
option = {
  xAxis: {type: 'category', data: p.categories},
  yAxis: {type: 'value'},
  series: p.series.map(s => ({name: s.name, type: 'bar', data: s.values,
                              stack: p.stacked ? 'total' : undefined}))
};
```

### line

```json
"payload": {
  "x": [16, 24, 32],
  "series": [{"name": "measured", "points": [[16, 298.0], [24, 744.0], [32, 728.0]]}],
  "annotations": [{"y": 395.2, "label": "24.7 us/read"}],
  "x_label": "reads per dispatch", "y_label": "added time (us)"
}
```

### histogram

```json
"payload": {
  "bins": [{"x0": 329, "x1": 330, "count": 4}],
  "x_label": "cycles per window", "y_label": "count"
}
```

ECharts 用 `xAxis: {type:'category', data: bins.map(b=>b.x0+0.5)}`，
`series: [{type:'bar', data: bins.map(b=>b.count)}]`。

## 示例文件

| 文件 | 内容 |
|---|---|
| `data/trace_1core_timeline.viz.json` | 1 核 2 dispatch × 64 call 的轨迹（每 dispatch 一条 track） |
| `data/trace_1core_flame.viz.json` | 同上，层级 dispatch→tile→call |
| `data/trace_1core_histogram.viz.json` | 128 个窗口的周期分布 |
| `data/pmode.viz.json` | default/turbo 的 H clock、wall、busy |
| `data/vliw.viz.json` | GELU 两个循环的 slot 利用率（堆叠） |
| `data/readback.viz.json` | 8 核回读 vs 读次数 + 拟合线 |
| `data/coverage.viz.json` | 1/2/8 worker trace 覆盖 |

## 为什么原来的 flame 图难懂

1. 横轴是 **array cycles**，不是墙钟；没有可缩放的 ns 轴。
2. “宽度=时间”的图里，窄条没有标签，看起来像随机色块。
3. tile 标签是 mlir-aie 的 **packet id**（`tile(2,0)`），不是物理 tile 坐标。

所以接口把 **timeline** 作为主视图（tracks + intervals，天然可 hover/缩放），
flame 只保留给“层级时长占比”这一类问题。
