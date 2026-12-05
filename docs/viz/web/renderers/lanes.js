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
  var setActiveDispatch = X.setActiveDispatch;

  var LANE_SERIES = [
    { key: "windows", name: "windows", color: COLORS.blue, fill: "rgba(52,112,200,.12)" },
    { key: "dma", name: "DMA", color: COLORS.green, fill: "rgba(60,150,90,.10)" },
    { key: "vector", name: "vector", color: COLORS.amber, fill: "rgba(230,140,40,.10)" },
    { key: "mem_stall", name: "mem stall", color: COLORS.red, fill: "rgba(200,70,70,.10)" },
    { key: "lock_stall", name: "lock stall", color: COLORS.purple, fill: "rgba(130,90,180,.10)" }
  ];
  function buildLaneOption(panel, payload) {
    var xs = panel.x || [];
    var spanNs = xs.length ? xs[xs.length - 1] - xs[0] : 0;
    var tu = timeUnit(spanNs);
    var factor = tu.factor;
    var series = LANE_SERIES.map(function (def, i) {
      var ys = panel.series[def.key] || [];
      var data = [];
      for (var j = 0; j < xs.length; j += 1) data.push([xs[j] / factor, ys[j] == null ? 0 : ys[j]]);
      return {
        name: def.name,
        type: "line",
        data: data,
        symbol: "none",
        smooth: false,
        connectNulls: false,
        lineStyle: { width: 1.8, color: def.color },
        itemStyle: { color: def.color },
        areaStyle: { color: def.fill },
        emphasis: { focus: "series" },
        z: i + 2
      };
    });
    return {
      animation: false,
      grid: { left: 64, right: 26, top: 58, bottom: 58, containLabel: true },
      legend: {
        top: 8,
        left: "center",
        itemWidth: 11,
        itemHeight: 8,
        itemGap: 13,
        textStyle: { color: COLORS.ink2, fontSize: 11.5 }
      },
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
          var header = rows[0].axisValue + " " + tu.unit + " · bin " + payload.bin_cycles + " cycles";
          var body = rows.map(function (r) {
            return '<tr><td style="padding:2px 12px 2px 0">' + r.marker + esc(r.seriesName) + "</td>" +
              '<td style="text-align:right;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px">' +
              percent(r.value[1], 1) + "</td></tr>";
          }).join("");
          return '<div style="min-width:205px"><div style="font-weight:650;margin-bottom:4px">' + esc(header) + "</div>" +
            '<table style="border-collapse:collapse;font-size:12px;line-height:1.5">' + body + "</table></div>";
        }
      },
      xAxis: {
        type: "value",
        min: 0,
        max: Math.max(0.001, (xs.length ? xs[xs.length - 1] : 0) / factor),
        name: "time since dispatch start (" + tu.unit + ")",
        nameLocation: "middle",
        nameGap: 36,
        nameTextStyle: { color: COLORS.muted, fontSize: 11.5 },
        axisLabel: { color: COLORS.muted, fontSize: 10.5, formatter: function (v) { return axisNum(v); } },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        splitLine: { show: true, lineStyle: { color: "#eef2f7" } }
      },
      yAxis: {
        type: "value",
        min: 0,
        max: 1.05,
        name: "busy fraction",
        nameLocation: "end",
        nameGap: 10,
        nameTextStyle: { color: COLORS.muted, fontSize: 11, align: "left" },
        axisLabel: { color: COLORS.muted, fontSize: 10.5, formatter: function (v) { return percent(v, 0); } },
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: "#eef2f7" } }
      },
      series: series
    };
  }

  function updateLanesForDispatch(dispatch) {
    if (!state.lanesChart || !state.lanesPanels.length) return;
    var panel = null;
    for (var i = 0; i < state.lanesPanels.length; i += 1) {
      if (Number(state.lanesPanels[i].dispatch) === Number(dispatch)) { panel = state.lanesPanels[i]; break; }
    }
    if (!panel) panel = state.lanesPanels[0];
    state.lanesChart.setOption(buildLaneOption(panel, state.lanesData), true);
    setText("lanes-subtitle", panel.name + " · bin=" + state.lanesData.bin_cycles + " cycles · busy fraction");
    Array.prototype.forEach.call(document.querySelectorAll(".lanes-tab"), function (btn) {
      var selected = Number(btn.getAttribute("data-dispatch")) === Number(panel.dispatch);
      btn.classList.toggle("is-active", selected);
      btn.setAttribute("aria-pressed", selected ? "true" : "false");
    });
    state.lanesSeries = 5;
    window.XDNA_VIZ_LANES_SERIES = 5;
  }

  function renderLanes(data) {
    state.lanesData = data.payload;
    state.lanesPanels = state.lanesData.panels || [];
    applyHead("lanes", data);
    var tabs = $("lanes-dispatch-tabs");
    if (tabs) {
      tabs.innerHTML = state.lanesPanels.map(function (panel) {
        return '<button class="lanes-tab dispatch-tab" type="button" data-dispatch="' + esc(panel.dispatch) +
          '" aria-pressed="false">' + esc(panel.name) + "</button>";
      }).join("");
      tabs.addEventListener("click", function (event) {
        var btn = event.target && event.target.closest ? event.target.closest(".lanes-tab") : null;
        if (btn) setActiveDispatch(Number(btn.getAttribute("data-dispatch")));
      });
    }
    var initial = state.lanesPanels.filter(function (p) { return Number(p.dispatch) === Number(state.activeDispatch); })[0] || state.lanesPanels[0];
    if (!initial) throw new Error("lanes has no panels");
    state.lanesChart = mountECharts("chart-lanes", buildLaneOption(initial, state.lanesData));
    window.XDNA_VIZ_LANES_SERIES = 5;
    updateLanesForDispatch(initial.dispatch);
    noteBlock("lanes-notes", data, [
      "512-cycle busy fractions per class, sampled like Nsight GPU metrics; these are NOT hardware counters. · 这是 512-cycle 忙比例，不是硬件计数器。"
    ]);
  }

  /* -------------------------------------------------------------------- data */

  X.register("lanes", renderLanes);
  X.onActiveDispatch(function (dispatch) { updateLanesForDispatch(dispatch); });

})(window.XDNA_APP);
