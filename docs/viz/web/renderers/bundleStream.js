/* Bundle stream: CFG + multi-select slot swimlane.
 * Static post-RA asm in emission order, not a runtime PC trace.
 */
(function (X) {
  "use strict";

  var state = X.state;
  var $ = X.$;
  var esc = X.esc;
  var numCompact = X.numCompact;
  var setText = X.setText;
  var noteBlock = X.noteBlock;
  var mountECharts = X.mountECharts;
  var observeResize = X.observeResize;
  var COLORS = X.COLORS;

  var SLOT_STYLE = {
    lda: { hex: "#3470c8", rgb: "52,112,200" },
    ldb: { hex: "#3c965a", rgb: "60,150,90" },
    st: { hex: "#e68c28", rgb: "230,140,40" },
    vec: { hex: "#c84646", rgb: "200,70,70" },
    mv: { hex: "#825ab4", rgb: "130,90,180" },
    alu: { hex: "#969696", rgb: "150,150,150" },
    lng: { hex: "#0f766e", rgb: "15,118,110" }
  };

  var streamData = null;
  var activeKey = "model_stream";
  var initialized = false;
  var functions = [];
  var functionsById = {};
  var nodes = [];
  var nodesById = {};
  var edges = [];
  var slotOrder = [];
  var selectedIds = {};
  var cfgChart = null;
  var swimChart = null;
  var entries = [];
  var cells = [];
  var boundaryNodes = [];
  var dotLoopIters = {};

  function datasetLabel(key, data) {
    var p = data.payload;
    if (key === "model_stream") return "Qwen3-0.6B fused GEMV · " + p.total_bundles + " bundles";
    return "GELU fixture · " + p.total_bundles + " bundles";
  }

  function shortName(name) {
    if (/gelu_lut/.test(name)) return "gelu_lut";
    if (/gelu_tab/.test(name)) return "gelu_tab";
    if (/^gelu_/.test(name)) return name;
    var parts = String(name).split("_");
    if (parts.length >= 3) return parts[0] + "_" + parts[1];
    return name;
  }

  function nodeText(node) {
    var s = node.ii != null ? "II=" + node.ii : "whole fn";
    if (node.iters != null) s += " ×" + node.iters;
    if (dotLoopIters[node.id] != null) s += " ↻";
    return s;
  }

  function nodeFullSub(node) {
    var fn = functionsById[node.function] || {};
    return sCombine(node, fn);
  }

  function sCombine(node, fn) {
    var bits = [];
    bits.push(node.bundles + " bundles");
    if (node.ii != null) bits.push("II=" + node.ii);
    if (node.iters != null) bits.push("×" + node.iters);
    if (fn && fn.cycles != null) bits.push("cycles=" + numCompact(fn.cycles));
    if (dotLoopIters[node.id] != null) bits.push("↻×" + dotLoopIters[node.id]);
    return bits.join(" · ");
  }

  function selectedNodeIds() {
    return nodes.map(function (n) { return n.id; }).filter(function (id) { return selectedIds[id]; });
  }

  function selectedEntries() {
    var list = selectedNodeIds().map(function (id) { return nodesById[id]; })
      .filter(Boolean).sort(function (a, b) { return a.start - b.start; });
    var out = [];
    var offset = 0;
    list.forEach(function (node) {
      var fn = functionsById[node.function] || { bundles: [] };
      var bundles = (fn.bundles || []).filter(function (b) { return b.index >= node.start && b.index < node.end; });
      if (!bundles.length) {
        bundles = (fn.bundles || []).filter(function (b) { return b.index >= node.start && b.index <= node.end; });
      }
      out.push({ node: node, fn: fn, bundles: bundles, start: offset, end: offset + bundles.length });
      offset += bundles.length;
    });
    return out;
  }

  /* ------------------------------------------------------------------ CFG */

  function buildCfgOption() {
    var nodeEl = $("chart-cfg");
    var width = Math.max(1200, nodeEl ? nodeEl.clientWidth : 1200);
    var count = Math.max(1, nodes.length);
    var nodeIndex = {};
    nodes.forEach(function (n, i) { nodeIndex[n.id] = i; });
    var flowEdges = edges.filter(function (e) { return e.kind === "next" && nodeIndex[e.from] != null && nodeIndex[e.to] != null; });
    var loopEdges = edges.filter(function (e) { return e.kind === "loop" && nodeIndex[e.from] != null; });

    function nodeW(api) {
      return Math.min(82, Math.max(46, api.size([1, 0])[0] * 0.82));
    }

    var cfgNodes = nodes.map(function (n, i) {
      return { value: [i, 0.5], node: n };
    });
    var nextData = flowEdges.map(function (e) {
      return { value: [nodeIndex[e.from], nodeIndex[e.to]], edge: e };
    });
    var loopData = loopEdges.map(function (e) {
      return { value: [nodeIndex[e.from], 0.5], edge: e };
    });

    return {
      animation: false,
      grid: { left: 12, right: 12, top: 8, bottom: 8 },
      tooltip: {
        trigger: "item",
        confine: true,
        backgroundColor: "#ffffff",
        borderColor: "#dbe3ee",
        borderWidth: 1,
        padding: [8, 11],
        textStyle: { color: COLORS.ink, fontSize: 11.5 },
        extraCssText: "box-shadow:0 14px 36px -16px rgba(15,23,42,.45);border-radius:10px;",
        formatter: function (params) {
          if (params.seriesId === "cfg-nodes" && cfgNodes[params.dataIndex]) {
            var node = cfgNodes[params.dataIndex].node;
            return "<div><b>" + esc(shortName(node.label)) + " · " + esc(node.block || "whole fn") + "</b><br>" +
              "<span style='font-family:ui-monospace,Menlo,monospace'>" + nodeFullSub(node) + "</span>" +
              "<br><span style='color:#64748b'>" + esc(node.function) + "</span></div>";
          }
          if (params.seriesId === "cfg-next" && nextData[params.dataIndex]) {
            var ne = nextData[params.dataIndex].edge;
            return "<div><b>next edge</b><br><span style='font-family:ui-monospace,Menlo,monospace'>" +
              esc(shortName(nodesById[ne.from].label)) + " → " +
              esc(shortName(nodesById[ne.to].label)) + "</span></div>";
          }
          if (params.seriesId === "cfg-loops" && loopData[params.dataIndex]) {
            var le = loopData[params.dataIndex].edge;
            return "<div><b>self-loop edge</b><br><span style='font-family:ui-monospace,Menlo,monospace'>" +
              esc(shortName(nodesById[le.from].label)) + " ↻ ×" + esc(le.iters) + "</span></div>";
          }
          return "";
        }
      },
      xAxis: { type: "value", min: -0.5, max: count - 0.5, show: false },
      yAxis: { type: "value", min: 0, max: 1, show: false },
      series: [
        {
          id: "cfg-next",
          type: "custom",
          z: 1,
          renderItem: function (params, api) {
            var a = api.value(0);
            var b = api.value(1);
            var pa = api.coord([a, 0.5]);
            var pb = api.coord([b, 0.5]);
            var half = nodeW(api) / 2;
            var x1 = pa[0] + half;
            var x2 = pb[0] - half;
            if (x2 <= x1) return;
            var y = pa[1];
            return {
              type: "group",
              children: [
                {
                  type: "line",
                  shape: { x1: x1, y1: y, x2: x2, y2: y },
                  style: { stroke: "#94a3b8", lineWidth: 1.3 }
                },
                {
                  type: "polygon",
                  shape: { points: [[x2 - 5, y - 3], [x2, y], [x2 - 5, y + 3]] },
                  style: { fill: "#94a3b8" }
                }
              ]
            };
          },
          data: nextData
        },
        {
          id: "cfg-loops",
          type: "custom",
          z: 2,
          renderItem: function (params, api) {
            var idx = api.value(0);
            var p = api.coord([idx, 0.5]);
            var w = nodeW(api);
            var top = p[1] - 21;
            var left = p[0] - w * 0.28;
            var right = p[0] + w * 0.28;
            var control = 30;
            var band = loopData[params.dataIndex];
            if (!band) return;
            var text = "↻ ×" + band.edge.iters;
            return {
              type: "group",
              children: [
                {
                  type: "bezierCurve",
                  shape: {
                    x1: left, y1: top, x2: right, y2: top,
                    cpx1: left - 7, cpy1: top - control,
                    cpx2: right + 7, cpy2: top - control
                  },
                  style: { stroke: COLORS.red, lineWidth: 1.2, lineDash: [3, 2] }
                },
                {
                  type: "text",
                  style: {
                    text: text, x: p[0], y: top - 26, fill: COLORS.redDark,
                    font: "9px ui-monospace,Menlo,monospace", align: "center", verticalAlign: "middle"
                  }
                }
              ]
            };
          },
          data: loopData
        },
        {
          id: "cfg-nodes",
          type: "custom",
          z: 4,
          renderItem: function (params, api) {
            var idx = api.value(0);
            var p = api.coord([idx, 0.5]);
            var item = cfgNodes[params.dataIndex];
            if (!item) return;
            var node = item.node;
            var selected = !!selectedIds[node.id];
            var w = nodeW(api);
            var h = 40;
            return {
              type: "group",
              cursor: "pointer",
              children: [
                {
                  type: "rect",
                  shape: { x: p[0] - w / 2, y: p[1] - h / 2, width: w, height: h, r: 6 },
                  style: {
                    fill: selected ? COLORS.blue : "#ffffff",
                    stroke: selected ? COLORS.blueDark : "#94a3b8",
                    lineWidth: selected ? 1.8 : 1.1,
                    shadowBlur: selected ? 7 : 0,
                    shadowColor: "rgba(52,112,200,.24)"
                  }
                },
                {
                  type: "text",
                  style: {
                    text: shortName(node.label) + "\n" + nodeText(node),
                    x: p[0], y: p[1], fill: selected ? "#ffffff" : COLORS.ink,
                    font: "8.5px ui-monospace,Menlo,monospace", lineHeight: 10.5,
                    align: "center", verticalAlign: "middle", width: w - 4, overflow: "truncate"
                  }
                }
              ]
            };
          },
          data: cfgNodes
        }
      ]
    };
  }

  function refreshCfgChart() {
    var nodeEl = $("chart-cfg");
    if (!nodeEl) return;
    var option = buildCfgOption();
    if (!cfgChart) {
      cfgChart = mountECharts("chart-cfg", option, "chart-cfg");
      state.cfgChart = cfgChart;
      cfgChart.on("click", function (params) {
        if (params.seriesId !== "cfg-nodes" || !params.data || !params.data.node) return;
        var node = params.data.node;
        if (selectedIds[node.id]) delete selectedIds[node.id];
        else selectedIds[node.id] = true;
        refreshSelection();
      });
    } else {
      cfgChart.setOption(option, true);
    }
    cfgChart.resize();
  }

  /* -------------------------------------------------------------- swimlane */

  function rebuildSwimlaneData() {
    entries = selectedEntries();
    cells = [];
    boundaryNodes = [];
    var offset = 0;
    entries.forEach(function (entry) {
      boundaryNodes.push({ node: entry.node, entry: entry, x: offset });
      entry.bundles.forEach(function (b) {
        var local = b.index - entry.node.start;
        if (local < 0) local = offset - entry.start + (b.index - entry.node.start);
        var slots = (b.slots && Array.isArray(b.slots)) ? b.slots : [];
        slotOrder.forEach(function (slot, si) {
          var ops = slots[si] || 0;
          if (ops > 0) {
            cells.push({
              value: [entry.start + (b.index - entry.node.start), si],
              bundle: b,
              entry: entry,
              slot: slot,
              ops: ops
            });
          }
        });
      });
      offset += entry.bundles.length;
    });
  }

  function rebuildSwimlane() {
    rebuildSwimlaneData();
    var total = entries.reduce(function (acc, e) { return acc + e.bundles.length; }, 0);
    var nodeEl = $("chart-stream");
    var height = Math.max(300, slotOrder.length * 30 + 96);
    if (nodeEl) nodeEl.style.height = height + "px";
    var xMax = Math.max(1, total);
    var option = {
      animation: false,
      grid: { left: 58, right: 24, top: 30, bottom: 72, containLabel: true },
      tooltip: {
        trigger: "item",
        confine: true,
        backgroundColor: "#ffffff",
        borderColor: "#dbe3ee",
        borderWidth: 1,
        padding: [8, 11],
        textStyle: { color: COLORS.ink, fontSize: 11.5 },
        extraCssText: "box-shadow:0 14px 36px -16px rgba(15,23,42,.45);border-radius:10px;",
        formatter: function (params) {
          if (params.dataIndex == null) return "";
          if (params.seriesId === "stream-cells") {
            var c = cells[params.dataIndex];
            if (!c) return "";
            var f = c.entry.fn;
            var slotVals = slotOrder.map(function (s, i) {
              return (c.bundle.slots && c.bundle.slots[i]) ? s + ":" + c.bundle.slots[i] : null;
            }).filter(Boolean).join(" ");
            return '<div style="min-width:230px"><div style="font-weight:650">' +
              esc(shortName(c.entry.node.label)) + " · " + esc(c.entry.node.block || "whole fn") + "</div>" +
              '<div style="font-family:ui-monospace,Menlo,monospace;font-size:12px">bundle ' + esc(c.bundle.index) +
              " · slot " + esc(c.slot) + "</div>" +
              '<div style="color:#64748b;font-size:11px;margin-top:2px">' + esc(slotVals || "—") +
              " · nops " + esc(c.bundle.nops == null ? "—" : c.bundle.nops) + "</div></div>";
          }
          var b = boundaryNodes[params.dataIndex];
          if (b) return '<div><b>' + esc(shortName(b.node.label)) + " · " + esc(b.node.block || "whole fn") +
            "</b><br><span style='font-family:ui-monospace,Menlo,monospace;font-size:11px'>" +
            nodeFullSub(b.node) + "</span><br><span style='color:#64748b;font-size:11px'>click for bundle table</span></div>";
          return "";
        }
      },
      xAxis: {
        type: "value",
        min: 0,
        max: xMax,
        name: "concatenated bundle index (selected CFG nodes)",
        nameLocation: "middle",
        nameGap: 38,
        nameTextStyle: { color: COLORS.muted, fontSize: 11 },
        axisLabel: { color: COLORS.muted, fontSize: 10, formatter: function (v) { return v; } },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        splitLine: { show: true, lineStyle: { color: "#eef2f7" } }
      },
      yAxis: {
        type: "category",
        data: slotOrder.map(function (s) { return s.toUpperCase(); }),
        inverse: true,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: COLORS.ink2, fontSize: 10.5 },
        splitArea: { show: true, areaStyle: { color: ["#f8fafc", "#ffffff"] } }
      },
      dataZoom: [
        { type: "inside", xAxisIndex: 0, filterMode: "none", zoomOnMouseWheel: true, moveOnMouseMove: false },
        {
          type: "slider", xAxisIndex: 0, filterMode: "none", height: 15, bottom: 8,
          borderColor: "#e2e8f0", backgroundColor: "#f8fafc", fillerColor: "rgba(52,112,200,.14)",
          handleStyle: { color: "#ffffff", borderColor: COLORS.blue },
          dataBackground: { lineStyle: { color: "#94a3b8" }, areaStyle: { color: "#e2e8f0" } },
          textStyle: { color: COLORS.muted, fontSize: 10 },
          brushSelect: false
        }
      ],
      series: [
        {
          id: "stream-cells",
          type: "custom",
          z: 2,
          renderItem: function (params, api) {
            var x = api.value(0);
            var slot = api.value(1);
            var p = api.coord([x, slot]);
            var band = params.coordSys.height / Math.max(1, slotOrder.length);
            var cellW = Math.max(0.8, (api.coord([x + 1, slot])[0] || p[0]) - p[0]);
            var h = Math.max(4, band * 0.48);
            var rect = echarts.graphic.clipRectByRect(
              { x: p[0], y: p[1] - h / 2, width: cellW, height: h },
              { x: params.coordSys.x, y: params.coordSys.y, width: params.coordSys.width, height: params.coordSys.height }
            );
            if (!rect) return;
            var c = cells[params.dataIndex];
            var style = SLOT_STYLE[c ? c.slot : "alu"] || SLOT_STYLE.alu;
            return {
              type: "rect",
              shape: rect,
              style: { fill: style.hex, stroke: style.hex, lineWidth: 0.3, opacity: 0.88 },
              cursor: "pointer"
            };
          },
          cursor: "pointer",
          data: cells
        },
        {
          id: "stream-boundaries",
          type: "custom",
          z: 4,
          renderItem: function (params, api) {
            var b = boundaryNodes[params.dataIndex];
            if (!b) return;
            var x = api.coord([b.x, 0])[0];
            var top = params.coordSys.y;
            var bottom = top + params.coordSys.height;
            var label = shortName(b.node.label);
            var children = [{
              type: "line",
              shape: { x1: x, y1: top, x2: x, y2: bottom },
              style: { stroke: "rgba(36,86,153,.55)", lineWidth: 1, lineDash: [3, 3] }
            }];
            if (b.entry.end - b.entry.start > 2) {
              children.push({
                type: "text",
                style: {
                  text: label, x: x + 3, y: top + (params.dataIndex % 2 ? 12 : 1),
                  fill: "#245699", font: "8px ui-monospace,Menlo,monospace",
                  verticalAlign: "top"
                }
              });
            }
            return { type: "group", cursor: "pointer", children: children };
          },
          cursor: "pointer",
          data: boundaryNodes.map(function (b) { return { value: [b.x, 0], node: b.node, boundary: b }; })
        }
      ]
    };
    if (!swimChart) {
      swimChart = mountECharts("chart-stream", option, "chart-stream");
      state.streamChart = swimChart;
      swimChart.on("click", function (params) {
        if (params.seriesId === "stream-cells") {
          var c = cells[params.dataIndex];
          if (c) openNodeDetail(c.entry.node);
        } else if (params.seriesId === "stream-boundaries") {
          var b = boundaryNodes[params.dataIndex];
          if (b) openNodeDetail(b.node);
        }
      });
    } else {
      swimChart.setOption(option, true);
      swimChart.resize();
    }
    setText("stream-swimlane-subtitle", selectedNodeIds().length + " node(s) · " + total +
      " bundles · " + slotOrder.length + " slot rows");
    return total;
  }

  /* ---------------------------------------------------------- summaries/detail */

  function nodeCycles(node) {
    var fn = functionsById[node.function];
    return fn && fn.cycles != null ? numCompact(fn.cycles) : "—";
  }

  function buildSelectionSummary() {
    var el = $("stream-selection-summary");
    if (!el) return;
    var ids = selectedNodeIds();
    if (!ids.length) {
      el.innerHTML = '<div class="stream-empty">No CFG nodes selected. Click a node in the CFG to add it.</div>';
      return;
    }
    el.innerHTML = ids.map(function (id) {
      var node = nodesById[id];
      var fn = functionsById[node.function] || {};
      return '<div class="stream-node-card">' +
        '<span class="node-name">' + esc(shortName(node.label)) + " · " + esc(node.block || "whole fn") + "</span>" +
        '<span class="node-meta">' + esc(node.bundles) + " bundles · II=" + esc(node.ii == null ? "—" : node.ii) +
        (node.iters != null ? " ×" + esc(node.iters) : "") + " · cycles=" + esc(nodeCycles(node)) + "</span>" +
        '<button class="node-table" type="button" data-node-id="' + esc(node.id) + '">table</button></div>';
    }).join("");
  }

  function openNodeDetail(node) {
    if (!node) return;
    var fn = functionsById[node.function] || { bundles: [] };
    var bundles = (fn.bundles || []).filter(function (b) { return b.index >= node.start && b.index < node.end; });
    if (!bundles.length) {
      bundles = (fn.bundles || []).filter(function (b) { return b.index >= node.start && b.index <= node.end; });
    }
    var detail = $("stream-detail");
    var table = $("stream-detail-table");
    if (!detail || !table) return;
    setText("stream-detail-title", shortName(node.label) + " · " + (node.block || "whole function"));
    setText("stream-detail-subtitle", "bundles " + node.start + "–" + (node.end - 1) + " · " +
      bundles.length + " rows · " + nodeFullSub(node));
    table.innerHTML = X.bundleTableHtml(bundles, slotOrder);
    detail.hidden = false;
    window.XDNA_VIZ_STREAM_DETAIL = {
      node: node.id,
      function: node.function,
      block: node.block,
      start: node.start,
      end: node.end,
      bundles: bundles.length,
      ii: node.ii,
      iters: node.iters
    };
  }

  function refreshSelection() {
    var total = rebuildSwimlane();
    buildSelectionSummary();
    refreshCfgChart();
    var ids = selectedNodeIds();
    window.XDNA_VIZ_STREAM.selectedNodes = ids.length;
    window.XDNA_VIZ_STREAM.concatenatedBundles = total;
    window.XDNA_VIZ_STREAM.slotRows = slotOrder.length;
  }

  /* ------------------------------------------------------------------- boot */

  function selectDataset(key) {
    if (!streamData || !streamData[key]) return;
    activeKey = key;
    var data = streamData[key];
    var p = data.payload;
    functions = p.functions || [];
    functionsById = {};
    functions.forEach(function (f) { functionsById[f.name] = f; });
    nodes = (p.cfg && p.cfg.nodes) || [];
    nodesById = {};
    nodes.forEach(function (n) { nodesById[n.id] = n; });
    edges = (p.cfg && p.cfg.edges) || [];
    slotOrder = p.slot_order || [];
    dotLoopIters = {};
    edges.forEach(function (e) {
      if (e.kind === "loop" && e.from === e.to) dotLoopIters[e.from] = e.iters;
    });
    selectedIds = {};
    nodes.forEach(function (n) { selectedIds[n.id] = true; });

    setText("stream-title", data.title || "VLIW bundle stream");
    setText("stream-subtitle", (data.subtitle || "") + " · static");
    setText("stream-state", datasetLabel(key, data));
    var loops = edges.filter(function (e) { return e.kind === "loop"; }).length;
    setText("stream-summary", nodes.length + " CFG nodes · " + edges.length + " edges · " +
      p.total_bundles + " bundles in emission order");
    setText("stream-cfg-stats", nodes.length + " nodes / " + edges.length + " edges / " +
      loops + " self-loops");
    var tabs = $("stream-dataset-tabs");
    if (tabs) {
      Array.prototype.forEach.call(tabs.querySelectorAll(".stream-dataset-tab"), function (btn) {
        var selected = btn.getAttribute("data-dataset") === key;
        btn.classList.toggle("is-active", selected);
        btn.setAttribute("aria-pressed", selected ? "true" : "false");
      });
    }
    var detail = $("stream-detail");
    if (detail) detail.hidden = true;

    window.XDNA_VIZ_STREAM = {
      dataset: key,
      functions: functions.length,
      bundles: p.total_bundles,
      slotRows: slotOrder.length,
      cfg: { nodes: nodes.length, edges: edges.length, loops: loops },
      selectedNodes: nodes.length,
      concatenatedBundles: 0
    };
    refreshSelection();
    var legend = $("stream-slot-legend");
    if (legend) {
      legend.innerHTML = slotOrder.map(function (slot) {
        var s = SLOT_STYLE[slot] || { hex: "#969696" };
        return '<span><i class="swatch" style="background:' + s.hex + '"></i>' + esc(slot.toUpperCase()) + "</span>";
      }).join("") + '<span class="legend-hint">each row = slot · lit cell = one slot op</span>';
    }
    noteBlock("stream-notes", data, [
      "Swimlane rows are VLIW slots; selected CFG nodes are concatenated in program order. · 泳道行是 VLIW slot；选中 CFG 节点按程序顺序拼接。"
    ]);
  }

  function init(data) {
    streamData = {
      model_stream: X.VIZ.model_stream,
      gelu_stream: X.VIZ.gelu_stream
    };
    var tabs = $("stream-dataset-tabs");
    if (tabs) {
      tabs.innerHTML = ["model_stream", "gelu_stream"].map(function (key) {
        var item = streamData[key];
        if (!item) return "";
        return '<button class="lanes-tab stream-dataset-tab" type="button" data-dataset="' + key +
          '" aria-pressed="false">' + esc(datasetLabel(key, item)) + "</button>";
      }).join("");
      tabs.addEventListener("click", function (event) {
        var btn = event.target && event.target.closest ? event.target.closest(".stream-dataset-tab") : null;
        if (btn) selectDataset(btn.getAttribute("data-dataset"));
      });
    }
    var summary = $("stream-selection-summary");
    if (summary) {
      summary.addEventListener("click", function (event) {
        var btn = event.target && event.target.closest ? event.target.closest(".node-table") : null;
        if (btn) openNodeDetail(nodesById[btn.getAttribute("data-node-id")]);
      });
    }
    var selectAll = $("stream-select-all");
    if (selectAll) {
      selectAll.addEventListener("click", function () {
        selectedIds = {};
        nodes.forEach(function (n) { selectedIds[n.id] = true; });
        refreshSelection();
      });
    }
    var clear = $("stream-clear");
    if (clear) {
      clear.addEventListener("click", function () {
        selectedIds = {};
        refreshSelection();
      });
    }
    selectDataset(streamData.model_stream ? "model_stream" : "gelu_stream");
    noteBlock("stream-notes", data, [
      "Static post-RA asm of the built object in emission order, not a runtime PC trace. Loop nodes are self-edges because the hardware loop has no back-branch node (lc/ls/le counted). · 静态 post-RA 汇编、按发射顺序；循环节点是自环，因为硬件循环没有回头分支节点。"
    ]);
  }

  X.register("bundle_stream", function (data, ctx) {
    if (initialized) return;
    initialized = true;
    init(data);
  });
})(window.XDNA_APP);
