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
  function renderLine(data) {
    var p = data.payload;
    applyHead("readback", data);
    var annotations = p.annotations || [];
    var annotationLegend = $("readback-annotations");
    if (annotationLegend) {
      annotationLegend.innerHTML = annotations.length
        ? annotations.map(function (a) {
          return '<span><i class="swatch suspect"></i>annotation: <b>' + esc(a.label || "line") +
            '</b> <span class="legend-hint">y = ' + esc(numCompact(a.y)) + " " + esc(p.y_label || "") + "</span></span>";
        }).join("")
        : '<span class="legend-hint">No annotations in this export.</span>';
    }

    var series = p.series.map(function (s, si) {
      var color = FALLBACK_SERIES[si % FALLBACK_SERIES.length];
      var obj = {
        name: s.name,
        type: "line",
        data: s.points,
        smooth: false,
        symbol: "circle",
        symbolSize: 9,
        showSymbol: true,
        lineStyle: { width: 2.5, color: color },
        itemStyle: { color: color, borderColor: "#ffffff", borderWidth: 2 },
        areaStyle: {
          color: {
            type: "linear", x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: "rgba(52,112,200,.18)" },
              { offset: 1, color: "rgba(52,112,200,.01)" }
            ]
          }
        },
        label: {
          show: true,
          position: "top",
          distance: 7,
          color: COLORS.blueDark,
          fontSize: 11,
          fontWeight: 600,
          formatter: function (params) { return numCompact(params.value[1]); }
        },
        emphasis: { focus: "series" }
      };
      if (si === 0 && annotations.length) {
        obj.markLine = {
          silent: true,
          symbol: "none",
          lineStyle: { type: "dashed", color: COLORS.red, width: 1.5 },
          label: {
            show: true,
            position: "insideEndTop",
            color: COLORS.redDark,
            fontSize: 11,
            fontWeight: 600,
            backgroundColor: "rgba(255,255,255,.9)",
            padding: [2, 5],
            borderRadius: 4
          },
          data: annotations.map(function (a) {
            return {
              yAxis: a.y,
              label: { formatter: a.label || numCompact(a.y) }
            };
          })
        };
      }
      return obj;
    });

    var option = {
      animation: false,
      grid: { left: 58, right: 34, top: 48, bottom: 62, containLabel: true },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "cross", label: { backgroundColor: COLORS.ink2 } },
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
          var x = rows[0].axisValue;
          var body = rows.map(function (r) {
            return '<tr><td style="padding:2px 12px 2px 0">' + r.marker + esc(r.seriesName) + "</td>" +
              '<td style="text-align:right;font-family:ui-monospace,Menlo,Consolas,monospace">' +
              numCompact(r.value[1]) + "</td></tr>";
          }).join("");
          return '<div><div style="font-weight:650;margin-bottom:4px">' + esc(p.x_label || "x") + ": " + esc(x) + "</div>" +
            '<table style="border-collapse:collapse;font-size:12px">' + body + "</table></div>";
        }
      },
      xAxis: {
        type: "value",
        name: p.x_label || "",
        nameLocation: "middle",
        nameGap: 34,
        nameTextStyle: { color: COLORS.muted, fontSize: 11.5 },
        min: function (v) { return v.min - (v.max - v.min) * 0.07; },
        max: function (v) { return v.max + (v.max - v.min) * 0.07; },
        axisLabel: { color: COLORS.muted, fontSize: 11 },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        splitLine: { show: false }
      },
      yAxis: {
        type: "value",
        name: p.y_label || "",
        nameLocation: "end",
        nameGap: 10,
        nameTextStyle: { color: COLORS.muted, fontSize: 11, align: "left" },
        min: function (v) { return Math.floor(v.min - (v.max - v.min) * 0.12); },
        max: function (v) { return Math.ceil(v.max + (v.max - v.min) * 0.14); },
        axisLabel: { color: COLORS.muted, fontSize: 10.5, formatter: function (v) { return numCompact(v); } },
        axisLine: { show: false },
        splitLine: { lineStyle: { color: "#eef2f7" } }
      },
      series: series
    };

    mountECharts("chart-readback", option);
    setText("readback-subtitle", (data.subtitle || p.y_label || "") + (annotations.length ? " · " + annotations.length + " annotation" : ""));
    noteBlock("readback-notes", data, []);
  }

  /* --------------------------------------------------------------- histogram */

  X.register("line", renderLine);

})(window.XDNA_APP);
