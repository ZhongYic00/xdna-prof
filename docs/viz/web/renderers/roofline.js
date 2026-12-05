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
  function renderRoofline(data) {
    var p = data.payload;
    applyHead("roofline", data);
    var point = (p.points || [])[0];
    if (!point) {
      setText("roofline-subtitle", "no shape inputs in this export");
      noteBlock("roofline-notes", data, ["No point: the analysis export has no --macs/--bytes shape inputs."]);
      return;
    }
    var ceilings = p.ceilings || [];
    var flat = null;
    var slope = null;
    ceilings.forEach(function (c) {
      if (c.type === "flat") flat = c;
      if (c.type === "slope") slope = c;
    });
    var x = point.intensity;
    var y = point.throughput;
    var xMin = Math.min(0.1, x / 2);
    var xMax = Math.max(1.0, x * 2, flat && slope ? (flat.y / slope.slope) * 4 : 0);
    var roofY = Math.min(
      isNum(flat && flat.y) ? flat.y : Infinity,
      isNum(slope && slope.slope) ? slope.slope * x : Infinity
    );
    if (!isFinite(roofY)) roofY = null;
    var yMax = Math.max(10, (roofY || y) * 1.6, slope && slope.slope ? slope.slope * xMax * 1.15 : 0);

    var series = [];
    if (flat) {
      series.push({
        name: flat.name || "flat ceiling",
        type: "line",
        data: [[xMin, flat.y], [xMax, flat.y]],
        symbol: "none",
        lineStyle: { color: COLORS.red, width: 2.4, type: "dashed" },
        endLabel: { show: true, formatter: flat.name || "flat", color: COLORS.redDark, fontSize: 11, fontWeight: 600 },
        z: 3
      });
    }
    if (slope) {
      series.push({
        name: slope.name || "slope ceiling",
        type: "line",
        data: [[xMin, slope.slope * xMin], [xMax, slope.slope * xMax]],
        symbol: "none",
        lineStyle: { color: COLORS.green, width: 2.4 },
        endLabel: { show: true, formatter: slope.name || "slope", color: "#245c3a", fontSize: 11, fontWeight: 600 },
        z: 3
      });
    }
    series.push({
      name: "kernel",
      type: "scatter",
      data: [{ value: [x, y], name: point.name || "kernel" }],
      symbolSize: 18,
      itemStyle: { color: COLORS.purple, borderColor: "#ffffff", borderWidth: 2.5 },
      label: {
        show: true,
        position: "right",
        distance: 8,
        color: COLORS.ink,
        fontSize: 11.5,
        fontWeight: 650,
        formatter: (point.name || "kernel") + "\n" + num(x, 3) + " ops/B · " + num(y, 2) + " ops/cyc",
        lineHeight: 15,
        backgroundColor: "rgba(255,255,255,.92)",
        padding: [3, 6],
        borderRadius: 5
      },
      markLine: roofY ? {
        silent: true,
        symbol: ["none", "none"],
        lineStyle: { type: "dashed", color: COLORS.red, width: 1.5 },
        label: {
          show: true,
          position: "middle",
          formatter: (isNum(p.distance) ? num(p.distance, 2) + "× below roof" : "gap to roof"),
          color: COLORS.redDark,
          fontSize: 10.5,
          backgroundColor: "rgba(255,255,255,.92)",
          padding: [2, 5],
          borderRadius: 4
        },
        data: [[{ coord: [x, y] }, { coord: [x, roofY] }]]
      } : undefined,
      z: 10
    });

    var option = {
      animation: false,
      grid: { left: 64, right: 150, top: 58, bottom: 62, containLabel: true },
      legend: {
        top: 8,
        left: "center",
        itemWidth: 12,
        itemHeight: 8,
        itemGap: 16,
        textStyle: { color: COLORS.ink2, fontSize: 11.5 }
      },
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
          if (params.seriesName === "kernel" || params.seriesType === "scatter") {
            return '<div style="min-width:225px"><div style="font-weight:650;margin-bottom:4px">' + esc(point.name || "kernel") + "</div>" +
              '<table style="border-collapse:collapse;font-size:12px;line-height:1.6">' +
              '<tr><td style="color:#64748b;padding-right:12px">' + esc(p.x_label || "intensity") + '</td><td style="font-family:ui-monospace,Menlo,Consolas,monospace">' + num(x, 4) + "</td></tr>" +
              '<tr><td style="color:#64748b;padding-right:12px">' + esc(p.y_label || "throughput") + '</td><td style="font-family:ui-monospace,Menlo,Consolas,monospace">' + num(y, 4) + "</td></tr>" +
              '<tr><td style="color:#64748b;padding-right:12px">bound</td><td>' + esc(point.bound || "—") + "</td></tr>" +
              (roofY ? '<tr><td style="color:#64748b;padding-right:12px">modelled roof</td><td style="font-family:ui-monospace,Menlo,Consolas,monospace">' + num(roofY, 2) + "</td></tr>" : "") +
              (isNum(p.distance) ? '<tr><td style="color:#64748b;padding-right:12px">distance</td><td style="font-family:ui-monospace,Menlo,Consolas,monospace;color:#c84646">' + num(p.distance, 2) + "×</td></tr>" : "") +
              "</table></div>";
          }
          var value = params.value;
          return '<div style="font-weight:650">' + esc(params.seriesName) + "</div>" +
            '<div style="color:#64748b;font-size:11.5px;margin-top:2px">ceiling: ' + esc(Array.isArray(value) ? num(value[1], 2) + " ops/cyc at " + num(value[0], 3) + " ops/B" : "") + "</div>";
        }
      },
      xAxis: {
        type: "log",
        logBase: 10,
        min: xMin,
        max: xMax,
        name: p.x_label || "ops per byte",
        nameLocation: "middle",
        nameGap: 36,
        nameTextStyle: { color: COLORS.muted, fontSize: 11.5 },
        axisLabel: { color: COLORS.muted, fontSize: 10.5, formatter: function (v) { return axisNum(v); } },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        splitLine: { show: true, lineStyle: { color: "#f1f5f9" } }
      },
      yAxis: {
        type: "log",
        logBase: 10,
        min: 0.5,
        max: yMax,
        name: p.y_label || "ops per cycle",
        nameLocation: "end",
        nameGap: 12,
        nameTextStyle: { color: COLORS.muted, fontSize: 11, align: "left" },
        axisLabel: { color: COLORS.muted, fontSize: 10.5, formatter: function (v) { return axisNum(v); } },
        axisLine: { show: false },
        splitLine: { lineStyle: { color: "#eef2f7" } }
      },
      series: series
    };
    option = {
      baseOption: option,
      media: [{
        query: { maxWidth: 720 },
        option: {
          grid: { left: 38, right: 126 },
          legend: { itemGap: 6, textStyle: { fontSize: 9.5 } },
          xAxis: { nameGap: 30 },
          yAxis: { nameGap: 10 },
          series: [{ endLabel: { fontSize: 9 } }, { endLabel: { fontSize: 9 } }]
        }
      }]
    };
    mountECharts("chart-roofline", option);

    var stats = $("roofline-stats");
    if (stats) {
      stats.innerHTML =
        statCard(num(x, 4), "Intensity", p.x_label || "ops per byte") +
        statCard(num(y, 4), "Throughput", p.y_label || "ops per cycle") +
        statCard(roofY == null ? "—" : num(roofY, 2), "Ceiling at point", "min(flat, slope·x)") +
        statCard(isNum(p.distance) ? num(p.distance, 2) + "×" : "—", "Distance to roof", "roof / achieved");
    }
    var callout = $("roofline-callout");
    if (callout) {
      callout.className = "callout info";
      callout.innerHTML = "<h4>Reading the roofline / 如何读屋顶线</h4><p>" +
        "The kernel sits at <b>" + num(x, 3) + " ops/byte</b> and <b>" + num(y, 2) + " ops/cycle</b>. " +
        (roofY == null ? "" : "At this intensity the applicable ceiling is <b>" + num(roofY, 2) + " ops/cycle</b>; ") +
        (isNum(p.distance) ? "the export reports <b>" + num(p.distance, 2) + "×</b> distance (roof / achieved), and " : "") +
        "bound=<b>" + esc(point.bound || "—") + "</b>. The dashed vertical segment is that gap." +
        "<br><span class=\"zh\">点为 kernel；两条线是 issue-width 与 DDR 屋顶。距离 = roof / achieved（倍数），不是绝对差值。</span></p>";
    }
    noteBlock("roofline-notes", data, [
      "Distance is a ratio (roof / achieved), not an absolute ops/cycle gap. · 距离是倍数，不是绝对差值。"
    ]);
  }

  /* --------------------------------------------------------- activity timeline */

  X.register("roofline", renderRoofline);

})(window.XDNA_APP);
