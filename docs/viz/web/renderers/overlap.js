(function (X) {
  "use strict";
  var state = X.state;
  var $ = X.$;
  var esc = X.esc;
  var isNum = X.isNum;
  var num = X.num;
  var numCompact = X.numCompact;
  var axisNum = X.axisNum;
  var humanNs = X.humanNs;
  var nsBoth = X.nsBoth;
  var valueWithNs = X.valueWithNs;
  var cycles = X.cycles;
  var median = X.median;
  var timeUnit = X.timeUnit;
  var percent = X.percent;
  var setText = X.setText;
  var statCard = X.statCard;
  var noteBlock = X.noteBlock;
  var mountECharts = X.mountECharts;
  var seriesColor = X.seriesColor;
  var applyHead = X.applyHead;
  var COLORS = X.COLORS;
  var FALLBACK_SERIES = X.FALLBACK_SERIES;
  function renderOverlap(data) {
    var p = data.payload;
    applyHead("overlap", data);
    var categories = p.categories || [];
    var values = (p.series && p.series[0] && p.series[0].values) || [];
    var colors = [COLORS.blue, COLORS.green, COLORS.amber, "#0f766e", COLORS.red, COLORS.purple];
    var dma = values[1] || 0;
    var vec = values[2] || 0;
    var ov = values[3] || 0;
    var mem = values[4] || 0;
    var lock = values[5] || 0;
    var ratio = dma ? ov / dma : 0;

    var option = {
      animation: false,
      grid: { left: 58, right: 28, top: 42, bottom: 54, containLabel: true },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow", shadowStyle: { color: "rgba(52,112,200,.06)" } },
        confine: true,
        backgroundColor: "#ffffff",
        borderColor: "#dbe3ee",
        borderWidth: 1,
        padding: [9, 12],
        textStyle: { color: COLORS.ink, fontSize: 12 },
        extraCssText: "box-shadow:0 14px 36px -16px rgba(15,23,42,.45);border-radius:10px;",
        formatter: function (params) {
          var rows = Array.isArray(params) ? params : [params];
          if (!rows.length) return "";
          var i = rows[0].dataIndex;
          return '<div><div style="font-weight:650;margin-bottom:4px">' + esc(categories[i]) + "</div>" +
            '<div style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px">' + percent(values[i], 1) +
            " of dispatch span</div></div>";
        }
      },
      xAxis: {
        type: "category",
        data: categories,
        axisTick: { show: false },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        axisLabel: { color: COLORS.ink2, fontSize: 11, interval: 0, width: 160, overflow: "break" }
      },
      yAxis: {
        type: "value",
        min: 0,
        max: 1.08,
        name: p.y_label || "fraction of dispatch span",
        nameLocation: "end",
        nameGap: 10,
        nameTextStyle: { color: COLORS.muted, fontSize: 11, align: "left" },
        axisLabel: { color: COLORS.muted, fontSize: 10.5, formatter: function (v) { return percent(v, 0); } },
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: "#eef2f7" } }
      },
      series: [{
        type: "bar",
        name: (p.series && p.series[0] && p.series[0].name) || "fraction",
        data: values.map(function (v, i) {
          return { value: v, itemStyle: { color: colors[i % colors.length], borderRadius: [4, 4, 0, 0] } };
        }),
        barWidth: "54%",
        label: {
          show: true,
          position: "top",
          distance: 4,
          color: COLORS.ink2,
          fontSize: 10.5,
          formatter: function (params) { return percent(params.value, 1); }
        },
        markLine: {
          silent: true,
          symbol: "none",
          lineStyle: { type: "dashed", color: "#94a3b8", width: 1.2 },
          label: { show: true, position: "insideEndTop", formatter: "100% of span", color: COLORS.muted, fontSize: 10 },
          data: [{ yAxis: 1 }]
        },
        emphasis: { focus: "series" }
      }]
    };
    mountECharts("chart-overlap", option);

    var callout = $("overlap-callout");
    if (callout) {
      callout.className = "callout " + (ratio < 0.6 ? "bound" : "good");
      callout.innerHTML = "<h4>Serialization / 串行化</h4><p>" +
        "DMA <b>" + percent(dma, 1) + "</b> · vector <b>" + percent(vec, 1) + "</b> · overlap <b>" + percent(ov, 1) +
        "</b>. Only <b>" + percent(ratio, 0) + "</b> of the DMA busy time is overlapped by vector work" +
        (ratio < 0.6 ? "; most of the memory stream is exposed." : "; most of the memory stream is hidden.") +
        " Stalls add <b>" + percent(mem + lock, 1) + "</b>." +
        "<br><span class=\"zh\">overlap 只占 DMA 忙碌时间的 " + percent(ratio, 0) + "，大部分访存时间没有被计算掩盖；stall 另占 " + percent(mem + lock, 1) + "。</span></p>";
    }
    noteBlock("overlap-notes", data, [
      "A low overlap with high DMA + vector means the streams serialize instead of hiding latency. · 低 overlap 说明串行。"
    ]);
  }

  /* ------------------------------------------------------------ bubble budget */

  X.registerDataset("trace_1core_overlap", renderOverlap);

})(window.XDNA_APP);
