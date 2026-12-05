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
  function renderSol(data) {
    var p = data.payload;
    applyHead("sol", data);
    var categories = p.categories || [];
    var values = (p.series && p.series[0] && p.series[0].values) || [];
    var colors = [COLORS.blue, COLORS.green, COLORS.amber, COLORS.purple, COLORS.red];
    var maxIndex = 0;
    values.forEach(function (v, i) { if (isNum(v) && v > (values[maxIndex] || 0)) maxIndex = i; });
    var maxValue = isNum(values[maxIndex]) ? values[maxIndex] : 0;

    var option = {
      animation: false,
      grid: { left: 58, right: 30, top: 44, bottom: 58, containLabel: true },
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
          return '<div style="min-width:210px"><div style="font-weight:650;margin-bottom:4px">' + esc(categories[i]) + "</div>" +
            '<div style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px">' + percent(values[i], 2) +
            " of peak</div>" +
            '<div style="color:#64748b;font-size:11px;margin-top:2px">100% = hardware ceiling / 100% 即硬件上限</div></div>';
        }
      },
      xAxis: {
        type: "category",
        data: categories,
        axisTick: { show: false },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        axisLabel: { color: COLORS.ink2, fontSize: 11.5, interval: 0, width: 180, overflow: "break" }
      },
      yAxis: {
        type: "value",
        min: 0,
        max: 1.12,
        name: p.y_label || "fraction of peak",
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
        name: (p.series && p.series[0] && p.series[0].name) || "SOL",
        data: values.map(function (v, i) {
          return { value: v, itemStyle: { color: colors[i % colors.length], borderRadius: [4, 4, 0, 0] } };
        }),
        barWidth: "42%",
        itemStyle: { borderRadius: [4, 4, 0, 0] },
        label: {
          show: true,
          position: "top",
          distance: 5,
          color: COLORS.ink2,
          fontSize: 11,
          fontWeight: 600,
          formatter: function (params) { return percent(params.value, 1); }
        },
        markLine: {
          silent: true,
          symbol: "none",
          lineStyle: { type: "dashed", color: COLORS.red, width: 1.5 },
          label: {
            show: true,
            position: "insideEndTop",
            formatter: "100% = hardware ceiling",
            color: COLORS.redDark,
            fontSize: 10.5,
            backgroundColor: "rgba(255,255,255,.92)",
            padding: [2, 5],
            borderRadius: 4
          },
          data: [{ yAxis: 1 }]
        }
      }]
    };
    option = {
      baseOption: option,
      media: [{
        query: { maxWidth: 600 },
        option: {
          grid: { left: 44, right: 14, bottom: 78 },
          xAxis: { axisLabel: { width: 92, fontSize: 9.5, lineHeight: 12 } },
          yAxis: { axisLabel: { fontSize: 9.5 } }
        }
      }]
    };
    mountECharts("chart-sol", option);

    var callout = $("sol-callout");
    if (callout) {
      var busiest = categories[maxIndex] || "resource";
      if (maxValue < 0.5) {
        callout.className = "callout bound";
        callout.innerHTML = "<h4>Latency-bound, not saturated / 延迟受限，而不是饱和</h4><p>" +
          "No resource is above 50% of its hardware ceiling. The busiest is <b>" + esc(busiest) + "</b> at <b>" +
          percent(maxValue, 1) + "</b>; the other two are lower. That pattern means the kernel is waiting on " +
          "latency / serialization, not limited by raw compute or DDR bandwidth." +
          "<br><span class=\"zh\">没有任何资源超过硬件上限的 50%；最忙的 " + esc(busiest) + " 也只有 " + percent(maxValue, 1) +
          "。这是延迟/串行受限，不是算力或带宽打满。</span></p>";
      } else {
        callout.className = "callout info";
        callout.innerHTML = "<h4>Saturated resource / 饱和资源</h4><p>The busiest resource is <b>" + esc(busiest) +
          "</b> at <b>" + percent(maxValue, 1) + "</b> of its hardware ceiling." +
          "<br><span class=\"zh\">最忙的资源是 " + esc(busiest) + "，达到硬件上限的 " + percent(maxValue, 1) + "。</span></p>";
      }
    }
    noteBlock("sol-notes", data, [
      "100% on this chart means the hardware ceiling; no kernel can sustain it. 100% 是理论天花板，不是可达目标。"
    ]);
  }

  /* ---------------------------------------------------------------- roofline */

  X.registerDataset("sol", renderSol);

})(window.XDNA_APP);
