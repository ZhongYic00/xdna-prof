/* Bundle stream: program-order overview of a built .s (one lane per function).
 * Bundles are static post-RA asm; loop/function clicks open the reusable bundle table.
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
  var functions = [];
  var bundles = [];
  var loops = [];
  var slotOrder = [];
  var initialized = false;
  var chart = null;
  var laneData = [];
  var bundleData = [];
  var loopData = [];
  var selectedFunction = null;

  function datasetLabel(key, data) {
    var payload = data.payload;
    if (key === "model_stream") {
      return "Qwen3-0.6B fused GEMV · " + payload.total_bundles + " bundles";
    }
    return "GELU fixture · " + payload.total_bundles + " bundles";
  }

  function dominantSlot(bundle) {
    var best = null;
    var bestOps = 0;
    slotOrder.forEach(function (slot, i) {
      var ops = (bundle.slots || {})[slot] || 0;
      if (ops > bestOps) {
        bestOps = ops;
        best = slot;
      }
      if (ops === bestOps && best == null) best = slot;
    });
    return best && bestOps > 0 ? best : null;
  }

  function slotLegend() {
    var el = $("stream-slot-legend");
    if (!el) return;
    el.innerHTML = slotOrder.map(function (slot) {
      var s = SLOT_STYLE[slot] || { hex: "#969696" };
      return '<span><i class="swatch" style="background:' + s.hex + '"></i>' + esc(slot.toUpperCase()) + "</span>";
    }).join("") + '<span class="legend-hint">bar color = dominant slot · gray = nop-only</span>';
  }

  function buildFunctionIndex() {
    var el = $("stream-function-index");
    if (!el) return;
    el.innerHTML = functions.map(function (f, i) {
      var meta = f.count + " bundles";
      if (f.ii != null) meta += " · II=" + f.ii;
      if (f.iters != null) meta += " · ×" + f.iters;
      if (f.loops && f.loops.length) meta += " · " + f.loops.length + " loop" + (f.loops.length === 1 ? "" : "s");
      return '<button class="stream-fn-chip' + (selectedFunction === i ? " is-selected" : "") +
        '" type="button" data-fn-index="' + i + '">' +
        '<span class="fn-name">' + esc(f.name) + "</span>" +
        '<span class="fn-meta">' + esc(meta) + "</span></button>";
    }).join("");
  }

  function openDetail(fn, loop) {
    if (!fn) return;
    var start = loop ? loop.start : fn.start;
    var end = loop ? loop.end : fn.start + fn.count;
    var selected = bundles.filter(function (b) { return b.index >= start && b.index < end; });
    if (!selected.length) {
      // loop end may be inclusive in some exports
      selected = bundles.filter(function (b) { return b.index >= start && b.index <= end; });
    }
    var detail = $("stream-detail");
    var table = $("stream-detail-table");
    if (!detail || !table) return;
    var title = fn.name + (loop ? " · " + loop.label : " · full function");
    var ii = fLabel(fn);
    setText("stream-detail-title", title);
    setText("stream-detail-subtitle", "bundles " + start + "–" + (end - 1) + " · " +
      selected.length + " rows · " + ii);
    table.innerHTML = X.bundleTableHtml(selected, slotOrder);
    detail.hidden = false;
    window.XDNA_VIZ_STREAM_DETAIL = {
      function: fn.name,
      loop: loop ? loop.label : null,
      start: start,
      end: end,
      bundles: selected.length,
      ii: fn.ii,
      iters: fn.iters
    };
  }

  function fLabel(fn) {
    var s = "";
    if (fn.ii != null) s = "II=" + fn.ii;
    if (fn.iters != null) s += (s ? " · " : "") + "×" + fn.iters;
    return s || "II=—";
  }

  function buildOption() {
    var total = streamData[activeKey].payload.total_bundles;
    var count = functions.length;
    var height = Math.max(260, count * 28 + 108);
    var heightPx = height;
    laneData = [];
    bundleData = [];
    loopData = [];

    functions.forEach(function (f, fi) {
      laneData.push({ value: [fi, f.start, f.start + f.count], functionIndex: fi });
      (f.loops || []).forEach(function (lp) {
        loopData.push({ value: [fi, lp.start, lp.end], functionIndex: fi, loop: lp });
      });
      f.bundles.forEach(function (b) {
        bundleData.push({ value: [fi, b.index, b.index + 1], functionIndex: fi, bundle: b });
      });
    });

    function laneBand(params) {
      return params.coordSys.height / Math.max(1, count);
    }

    var option = {
      animation: false,
      grid: { left: 250, right: 22, top: 20, bottom: 72, containLabel: false },
      tooltip: {
        trigger: "item",
        confine: true,
        backgroundColor: "#ffffff",
        borderColor: "#dbe3ee",
        borderWidth: 1,
        padding: [9, 12],
        textStyle: { color: COLORS.ink, fontSize: 12 },
        extraCssText: "box-shadow:0 14px 36px -16px rgba(15,23,42,.45);border-radius:10px;",
        formatter: function (params) {
          if (!params || params.dataIndex == null) return "";
          if (params.seriesId === "stream-bundles") {
            var item = bundleData[params.dataIndex];
            if (!item) return "";
            var b = item.bundle;
            var f = functions[item.functionIndex];
            var slots = slotOrder.filter(function (s) { return (b.slots || {})[s]; })
              .map(function (s) { return s + ":" + b.slots[s]; }).join(" · ");
            return '<div style="min-width:250px"><div style="font-weight:650;margin-bottom:2px">' +
              esc(f.name) + " · bundle " + esc(b.index) + "</div>" +
              '<div style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:11px;color:#64748b">' +
              (slots ? "slots " + esc(slots) : "no slot ops") + " · nops " + esc(b.nops == null ? "—" : b.nops) + "</div>" +
              '<div class="insn-list" style="margin-top:5px">' +
              (b.instructions || []).slice(0, 5).map(function (t) { return X.bundleInstructionHtml(t); }).join("") + "</div></div>";
          }
          if (params.seriesId === "stream-loops") {
            var band = loopData[params.dataIndex];
            if (!band) return "";
            var lf = functions[band.functionIndex];
            return '<div><div style="font-weight:650">' + esc(lf.name) + " · " + esc(band.loop.label) + "</div>" +
              '<div style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px">' +
              "bundles " + esc(band.loop.start) + "–" + esc(band.loop.end - 1) + " · " + fLabel(lf) +
              "</div><div style='color:#64748b;font-size:11px;margin-top:2px'>click to open bundle table</div></div>";
          }
          var lane = laneData[params.dataIndex];
          if (lane) {
            var fn = functions[lane.functionIndex];
            return '<div><div style="font-weight:650">' + esc(fn.name) + "</div>" +
              '<div style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px">' +
              esc(fn.count) + " bundles · " + fLabel(fn) + " · " + esc((fn.loops || []).length) + " loop(s)</div></div>";
          }
          return "";
        }
      },
      xAxis: {
        type: "value",
        min: 0,
        max: total,
        name: streamData[activeKey].payload.x_label || "bundle index (program order)",
        nameLocation: "middle",
        nameGap: 40,
        nameTextStyle: { color: COLORS.muted, fontSize: 11.5 },
        axisLabel: { color: COLORS.muted, fontSize: 10.5, formatter: function (v) { return v; } },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        splitLine: { show: true, lineStyle: { color: "#eef2f7" } }
      },
      yAxis: {
        type: "category",
        data: functions.map(function (f) { return f.name; }),
        inverse: true,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: COLORS.ink2, fontSize: 10.5, width: 236, overflow: "truncate" },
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
          id: "stream-lanes",
          type: "custom",
          z: 0,
          cursor: "pointer",
          renderItem: function (params, api) {
            var fnIndex = api.value(0);
            var a = api.coord([api.value(1), fnIndex]);
            var b = api.coord([api.value(2), fnIndex]);
            var band = laneBand(params);
            var rect = echarts.graphic.clipRectByRect(
              { x: a[0], y: a[1] - band * 0.44, width: Math.max(1, b[0] - a[0]), height: band * 0.88 },
              { x: params.coordSys.x, y: params.coordSys.y, width: params.coordSys.width, height: params.coordSys.height }
            );
            if (!rect) return;
            return {
              type: "rect",
              shape: rect,
              style: { fill: "rgba(15,23,42,.022)", stroke: null },
              cursor: "pointer"
            };
          },
          data: laneData
        },
        {
          id: "stream-loops",
          type: "custom",
          z: 4,
          cursor: "pointer",
          renderItem: function (params, api) {
            var fnIndex = api.value(0);
            var a = api.coord([api.value(1), fnIndex]);
            var b = api.coord([api.value(2), fnIndex]);
            var band = laneBand(params);
            var x0 = Math.max(a[0], params.coordSys.x);
            var x1 = Math.min(b[0], params.coordSys.x + params.coordSys.width);
            if (x1 <= x0) return;
            var y = a[1] - band * 0.42;
            var h = band * 0.84;
            var item = loopData[params.dataIndex];
            var fn = functions[item.functionIndex];
            var label = item.loop.label + " · " + fLabel(fn);
            var children = [{
              type: "rect",
              shape: { x: x0, y: y, width: x1 - x0, height: h },
              style: { fill: "rgba(52,112,200,.075)", stroke: "rgba(52,112,200,.35)", lineWidth: 1, lineDash: [3, 2] }
            }];
            if (x1 - x0 > 42) {
              children.push({
                type: "text",
                style: {
                  text: label, x: x0 + 4, y: y + 1, fill: "#245699", font: "9px ui-monospace,Menlo,monospace",
                  width: Math.max(10, x1 - x0 - 8), overflow: "truncate", verticalAlign: "top"
                }
              });
            }
            return { type: "group", cursor: "pointer", children: children };
          },
          data: loopData
        },
        {
          id: "stream-bundles",
          type: "custom",
          z: 3,
          cursor: "pointer",
          renderItem: function (params, api) {
            var fnIndex = api.value(0);
            var a = api.coord([api.value(1), fnIndex]);
            var b = api.coord([api.value(2), fnIndex]);
            var band = laneBand(params);
            var h = Math.max(3, band * 0.44);
            var rect = echarts.graphic.clipRectByRect(
              { x: a[0], y: a[1] - h / 2, width: Math.max(0.8, b[0] - a[0]), height: h },
              { x: params.coordSys.x, y: params.coordSys.y, width: params.coordSys.width, height: params.coordSys.height }
            );
            if (!rect) return;
            var item = bundleData[params.dataIndex];
            var dom = item ? dominantSlot(item.bundle) : null;
            var style = dom ? SLOT_STYLE[dom] : null;
            return {
              type: "rect",
              shape: rect,
              style: {
                fill: style ? style.hex : "#cbd5e1",
                stroke: style ? style.hex : "#e2e8f0",
                lineWidth: 0.5,
                opacity: 0.95
              },
              cursor: "pointer"
            };
          },
          data: bundleData
        }
      ]
    };

    return {
      option: {
        baseOption: option,
        media: [{
          query: { maxWidth: 640 },
          option: {
            grid: { left: 118, right: 8 },
            yAxis: { axisLabel: { width: 106, fontSize: 9 } }
          }
        }]
      },
      height: heightPx
    };
  }

  function selectDataset(key) {
    if (!streamData || !streamData[key]) return;
    activeKey = key;
    var data = streamData[key];
    var payload = data.payload;
    functions = payload.functions || [];
    bundles = functions.reduce(function (acc, f) { return acc.concat(f.bundles || []); }, []);
    loops = functions.reduce(function (acc, f, fi) {
      return acc.concat((f.loops || []).map(function (lp) { return { fi: fi, lp: lp }; }));
    }, []);
    slotOrder = payload.slot_order || [];
    selectedFunction = null;

    var node = $("chart-stream");
    var built = buildOption();
    if (node) node.style.height = built.height + "px";
    if (!chart) {
      chart = mountECharts("chart-stream", built.option, "chart-stream");
      state.streamChart = chart;
      chart.on("click", function (params) {
        if (!params) return;
        if (params.seriesId === "stream-loops") {
          var band = loopData[params.dataIndex];
          if (band) openDetail(functions[band.functionIndex], band.loop);
        } else if (params.seriesId === "stream-lanes") {
          var lane = laneData[params.dataIndex];
          if (lane) openDetail(functions[lane.functionIndex], null);
        } else if (params.seriesId === "stream-bundles") {
          var item = bundleData[params.dataIndex];
          if (item) openDetail(functions[item.functionIndex], null);
        }
      });
    } else {
      chart.setOption(built.option, true);
      chart.resize();
    }

    setText("stream-title", data.title || "VLIW bundle stream");
    setText("stream-subtitle", (data.subtitle || "") + " · static");
    setText("stream-state", datasetLabel(key, data));
    setText("stream-summary", functions.length + " functions · " + payload.total_bundles +
      " bundles · " + slotOrder.length + " slots · x = bundle index (program order)");
    var tabs = $("stream-dataset-tabs");
    if (tabs) {
      Array.prototype.forEach.call(tabs.querySelectorAll(".stream-dataset-tab"), function (btn) {
        var selected = btn.getAttribute("data-dataset") === key;
        btn.classList.toggle("is-active", selected);
        btn.setAttribute("aria-pressed", selected ? "true" : "false");
      });
    }
    buildFunctionIndex();
    slotLegend();
    var detail = $("stream-detail");
    if (detail) detail.hidden = true;
    window.XDNA_VIZ_STREAM = {
      dataset: key,
      functions: functions.length,
      bundles: payload.total_bundles,
      slots: slotOrder.length,
      chart: "chart-stream"
    };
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
    var index = $("stream-function-index");
    if (index) {
      index.addEventListener("click", function (event) {
        var btn = event.target && event.target.closest ? event.target.closest(".stream-fn-chip") : null;
        if (!btn) return;
        var fi = Number(btn.getAttribute("data-fn-index"));
        selectedFunction = fi;
        buildFunctionIndex();
        openDetail(functions[fi], null);
        if (chart && functions[fi]) {
          var total = streamData[activeKey].payload.total_bundles;
          chart.dispatchAction({ type: "dataZoom", start: 100 * functions[fi].start / total,
            end: 100 * (functions[fi].start + functions[fi].count) / total });
        }
      });
    }
    selectDataset(streamData.model_stream ? "model_stream" : "gelu_stream");
    noteBlock("stream-notes", data, [
      "Static post-RA asm of the built object in emission order, not a runtime PC trace. Function names are mangled (gqd_* = dequant/GEMM stages); functions without loop metadata still appear because they exist in the object. · 静态 post-RA 汇编、按发射顺序排列，不是运行时 PC 轨迹；gqd_* 为反量化/GEMV 阶段，无循环元数据的函数仍然显示。",
      "Click a loop band or function lane (or a function chip) to open its bundle table. · 点击循环带、函数行或函数索引可打开对应指令束表。"
    ]);
  }

  X.register("bundle_stream", function (data, ctx) {
    if (initialized) return;
    initialized = true;
    init(data);
  });
})(window.XDNA_APP);
