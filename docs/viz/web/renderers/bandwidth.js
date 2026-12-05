/* Estimated bandwidth lanes. Logical traffic (2048 B/call), NOT a DRAM counter. */
(function (X) {
  "use strict";
  var state = X.state;
  var $ = X.$;
  var esc = X.esc;
  var isNum = X.isNum;
  var num = X.num;
  var numCompact = X.numCompact;
  var axisNum = X.axisNum;
  var timeUnit = X.timeUnit;
  var percent = X.percent;
  var setText = X.setText;
  var statCard = X.statCard;
  var noteBlock = X.noteBlock;
  var mountECharts = X.mountECharts;
  var applyHead = X.applyHead;
  var COLORS = X.COLORS;
  var setActiveDispatch = X.setActiveDispatch;

  function panelMax(panel) {
    var values = (panel.series && panel.series.estimated_gbps) || [];
    return values.length ? Math.max.apply(null, values) : 0;
  }

  function findPanel(dispatch) {
    for (var i = 0; i < state.bandwidthPanels.length; i += 1) {
      if (Number(state.bandwidthPanels[i].dispatch) === Number(dispatch)) return state.bandwidthPanels[i];
    }
    return state.bandwidthPanels[0];
  }

  function buildOption(panel) {
    var payload = state.bandwidthData;
    var xs = panel.x || [];
    var ys = (panel.series && panel.series.estimated_gbps) || [];
    var spanNs = xs.length ? xs[xs.length - 1] - xs[0] : 0;
    var tu = timeUnit(spanNs);
    var factor = tu.factor;
    var data = [];
    for (var i = 0; i < xs.length; i += 1) data.push([xs[i] / factor, ys[i] == null ? 0 : ys[i]]);
    var peak = payload.peak_gbps;
    var yMax = Math.max(peak * 1.15, panelMax(panel) * 1.1, 1);
    return {
      animation: false,
      grid: { left: 64, right: 30, top: 32, bottom: 62, containLabel: true },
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
          var row = rows[0];
          return '<div style="min-width:220px"><div style="font-weight:650;margin-bottom:4px">' +
            esc(panel.name) + " · " + esc(row.axisValue) + " " + tu.unit + "</div>" +
            '<div style="font-size:12px">Estimated bandwidth: <b>' + num(row.value[1], 3) + " GB/s</b></div>" +
            '<div style="color:#64748b;font-size:11px;margin-top:2px">derived from windows × ' +
            esc(payload.bytes_per_call) + " B/call · not a DRAM counter</div></div>";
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
        max: yMax,
        name: "GB/s (estimated)",
        nameLocation: "end",
        nameGap: 10,
        nameTextStyle: { color: COLORS.muted, fontSize: 11, align: "left" },
        axisLabel: { color: COLORS.muted, fontSize: 10.5, formatter: function (v) { return axisNum(v); } },
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: "#eef2f7" } }
      },
      series: [{
        name: "estimated GB/s",
        type: "line",
        data: data,
        symbol: "none",
        smooth: false,
        lineStyle: { width: 2.2, color: "#0f766e" },
        itemStyle: { color: "#0f766e" },
        areaStyle: { color: "rgba(15,118,110,.12)" },
        markLine: {
          silent: true,
          symbol: "none",
          lineStyle: { type: "dashed", color: COLORS.red, width: 1.5 },
          label: {
            show: true,
            position: "insideEndTop",
            formatter: "peak " + num(peak, 2) + " GB/s (reference)",
            color: COLORS.redDark,
            fontSize: 10.5,
            backgroundColor: "rgba(255,255,255,.92)",
            padding: [2, 5],
            borderRadius: 4
          },
          data: [{ yAxis: peak }]
        },
        z: 5
      }]
    };
  }

  function updateStats(panel) {
    var payload = state.bandwidthData;
    if (!payload) return;
    var peak = payload.peak_gbps;
    var max = panelMax(panel);
    var stats = $("bandwidth-stats");
    if (stats) {
      stats.innerHTML =
        statCard(num(peak, 2) + " GB/s", "Reference peak", "8 B/cyc per shim channel") +
        statCard(num(max, 2) + " GB/s", "Estimated max", panel.name + " · logical traffic") +
        statCard(num(peak - max, 2) + " GB/s", "Headroom", "peak − estimated max") +
        statCard(String(payload.bytes_per_call), "Bytes / call", payload.channels + " channel(s) · 2048 B/call");
    }
    var callout = $("bandwidth-callout");
    if (callout) {
      callout.className = "callout info";
      callout.innerHTML = "<h4>Estimated bandwidth — not a DRAM counter / 估算带宽，不是 DRAM 计数器</h4><p>" +
        "This lane is derived from <b>" + esc(payload.bytes_per_call) + " B/call</b> × windows distributed over window " +
        "duration. It is <b>logical traffic</b>, not measured DRAM bandwidth. The dashed reference is the peak " +
        "<b>" + num(peak, 2) + " GB/s</b> (8 B/cyc × " + esc(payload.channels) + " channel at 1.81 GHz). " +
        "Estimated max for " + esc(panel.name) + " is <b>" + num(panelMax(panel), 2) + " GB/s</b>." +
        "<br><span class=\"zh\">由 2048 B/call 与窗口时长推导，是逻辑流量，不是 DRAM 实测带宽；虚线是参考峰值 14.48 GB/s。</span></p>";
    }
    var basis = $("bandwidth-basis");
    if (basis) basis.textContent = payload.basis || "logical traffic, not a DRAM counter";
  }

  function updateBandwidthForDispatch(dispatch) {
    if (!state.bandwidthChart || !state.bandwidthPanels.length) return;
    var panel = findPanel(dispatch);
    state.bandwidthChart.setOption(buildOption(panel), true);
    setText("bandwidth-subtitle", panel.name + " · bin=" + state.bandwidthData.bin_cycles +
      " cycles · estimated from " + state.bandwidthData.bytes_per_call + " B/call");
    Array.prototype.forEach.call(document.querySelectorAll(".bandwidth-tab"), function (btn) {
      var selected = Number(btn.getAttribute("data-dispatch")) === Number(panel.dispatch);
      btn.classList.toggle("is-active", selected);
      btn.setAttribute("aria-pressed", selected ? "true" : "false");
    });
    setText("bandwidth-state", "Active dispatch " + panel.dispatch);
    updateStats(panel);
  }

  function renderBandwidth(data) {
    state.bandwidthData = data.payload;
    state.bandwidthPanels = state.bandwidthData.panels || [];
    applyHead("bandwidth", data);
    var tabs = $("bandwidth-dispatch-tabs");
    if (tabs) {
      tabs.innerHTML = state.bandwidthPanels.map(function (panel) {
        return '<button class="lanes-tab bandwidth-tab dispatch-tab" type="button" data-dispatch="' +
          esc(panel.dispatch) + '" aria-pressed="false">' + esc(panel.name) + "</button>";
      }).join("");
      tabs.addEventListener("click", function (event) {
        var btn = event.target && event.target.closest ? event.target.closest(".bandwidth-tab") : null;
        if (btn) setActiveDispatch(Number(btn.getAttribute("data-dispatch")));
      });
    }
    var initial = findPanel(state.activeDispatch == null ? 0 : state.activeDispatch);
    if (!initial) throw new Error("bandwidth has no panels");
    state.bandwidthChart = mountECharts("chart-bandwidth", buildOption(initial), "chart-bandwidth");
    state.bandwidthSeries = 1;
    updateBandwidthForDispatch(initial.dispatch);
    X.onActiveDispatch(function (dispatch) { updateBandwidthForDispatch(dispatch); });
    noteBlock("bandwidth-notes", data, [
      "Estimated from logical traffic, not a DRAM counter. 估算值，不是 DRAM 实测带宽。"
    ]);
  }

  X.registerDataset("trace_1core_bandwidth", renderBandwidth);
})(window.XDNA_APP);
