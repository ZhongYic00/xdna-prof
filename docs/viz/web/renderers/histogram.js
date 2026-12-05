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
  function renderHistogram(data) {
    var p = data.payload;
    applyHead("hist", data);
    var bins = p.bins;
    var labels = bins.map(function (b) { return numCompact(b.x0) + "–" + numCompact(b.x1); });
    var counts = bins.map(function (b) { return b.count; });
    var total = counts.reduce(function (a, b) { return a + b; }, 0);
    var peakIndex = 0;
    counts.forEach(function (c, i) { if (c > counts[peakIndex]) peakIndex = i; });
    var peak = bins[peakIndex];
    var meanCycles = total ? bins.reduce(function (acc, b) { return acc + ((b.x0 + b.x1) / 2) * b.count; }, 0) / total : NaN;

    var option = {
      animation: false,
      grid: { left: 52, right: 24, top: 42, bottom: 66, containLabel: true },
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
          var b = bins[i];
          var c = b.count;
          var pct = total ? (100 * c / total) : 0;
          return '<div><div style="font-weight:650;margin-bottom:4px">' + esc(rows[0].axisValueLabel) + " cycles</div>" +
            '<div style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px">' +
            esc(num(c, 0)) + " windows" + (total ? " · " + num(pct, 1) + "%" : "") + "</div>" +
            '<div style="color:#64748b;font-size:11px;margin-top:2px">bin ' + esc(numCompact(b.x0)) + " → " + esc(numCompact(b.x1)) + " cycles</div></div>";
        }
      },
      xAxis: {
        type: "category",
        data: labels,
        name: p.x_label || "cycles",
        nameLocation: "middle",
        nameGap: 36,
        nameTextStyle: { color: COLORS.muted, fontSize: 11.5 },
        axisTick: { show: false },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        axisLabel: { color: COLORS.ink2, fontSize: 10.5, interval: 0, rotate: bins.length > 12 ? 35 : 0 }
      },
      yAxis: {
        type: "value",
        name: p.y_label || "count",
        nameLocation: "end",
        nameGap: 10,
        nameTextStyle: { color: COLORS.muted, fontSize: 11, align: "left" },
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: COLORS.muted, fontSize: 10.5 },
        splitLine: { lineStyle: { color: "#eef2f7" } },
        minInterval: 1
      },
      series: [{
        type: "bar",
        name: p.y_label || "count",
        data: bins.map(function (b, i) {
          return {
            value: b.count,
            itemStyle: {
              color: i === peakIndex ? COLORS.blueDark : COLORS.blue,
              borderRadius: [4, 4, 0, 0]
            }
          };
        }),
        barWidth: "58%",
        emphasis: { itemStyle: { color: COLORS.blueDark } },
        label: {
          show: true,
          position: "top",
          distance: 4,
          color: COLORS.ink2,
          fontSize: 10.5,
          formatter: function (params) { return params.value > 0 ? numCompact(params.value) : ""; }
        }
      }]
    };

    mountECharts("chart-histogram", option);
    setText("hist-subtitle", (data.subtitle || "cycles per window") + " · " + bins.length + " bins");
    noteBlock("hist-notes", data, [
      "Total " + num(total, 0) + " windows · peak " + numCompact(peak.x0) + "–" + numCompact(peak.x1) +
      " cycles (" + num(peak.count, 0) + ", " + num(total ? 100 * peak.count / total : 0, 1) + "%) · mean bin center " +
      (isNum(meanCycles) ? num(meanCycles, 1) : "—") + " cycles."
    ]);
  }

  /* ------------------------------------------------------------ speed of light */

  X.register("histogram", renderHistogram);

})(window.XDNA_APP);
