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
  function barOption(spec) {
    var stacked = !!spec.stacked;
    var categories = spec.categories;
    var yLabel = spec.yLabel || "";
    var showLegend = spec.showLegend !== false;
    var showLabels = spec.showLabels === true;
    var series = spec.series.map(function (s, i) {
      var color = seriesColor(spec.palette, s.name, i);
      return {
        name: s.name,
        type: "bar",
        data: s.values,
        stack: stacked ? "total" : undefined,
        barMaxWidth: stacked ? 38 : 28,
        barGap: stacked ? undefined : "18%",
        itemStyle: {
          color: color,
          borderRadius: stacked ? 0 : [3, 3, 0, 0]
        },
        emphasis: { focus: "series" },
        label: showLabels ? {
          show: true,
          position: "top",
          distance: 3,
          color: COLORS.ink2,
          fontSize: 10.5,
          formatter: function (p) { return numCompact(p.value); }
        } : undefined
      };
    });

    return {
      animation: false,
      grid: { left: 58, right: 24, top: showLegend ? 58 : 34, bottom: yLabel ? 56 : 38, containLabel: true },
      legend: showLegend ? {
        top: 8,
        left: "center",
        itemWidth: 11,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { color: COLORS.ink2, fontSize: 11.5 }
      } : { show: false },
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
          var title = rows.length ? rows[0].axisValueLabel || rows[0].axisValue : "";
          var sum = 0;
          var body = rows.map(function (r) {
            var v = typeof r.value === "number" ? r.value : r.value && r.value[1];
            if (isNum(v)) sum += v;
            return '<tr><td style="padding:2px 12px 2px 0">' + r.marker +
              '<span style="color:#334155">' + esc(r.seriesName) + "</span></td>" +
              '<td style="text-align:right;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px">' +
              numCompact(v) + "</td></tr>";
          }).join("");
          if (stacked && rows.length > 1) {
            body += '<tr><td style="padding-top:5px;border-top:1px solid #e2e8f0;color:#64748b">total</td>' +
              '<td style="padding-top:5px;border-top:1px solid #e2e8f0;text-align:right;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px">' +
              numCompact(sum) + "</td></tr>";
          }
          return '<div style="min-width:200px"><div style="font-weight:650;margin-bottom:5px">' + esc(title) + "</div>" +
            '<table style="border-collapse:collapse;font-size:12px;line-height:1.55">' + body + "</table></div>";
        }
      },
      xAxis: {
        type: "category",
        data: categories,
        axisTick: { show: false },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        axisLabel: { color: COLORS.ink2, fontSize: 11, interval: 0, width: 170, overflow: "break", lineHeight: 14 }
      },
      yAxis: {
        type: "value",
        name: yLabel,
        nameLocation: "end",
        nameGap: 10,
        nameTextStyle: { color: COLORS.muted, fontSize: 11, align: "left" },
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: COLORS.muted, fontSize: 10.5, formatter: function (v) { return numCompact(v); } },
        splitLine: { lineStyle: { color: "#eef2f7" } }
      },
      series: series
    };
  }

  function renderBars(data, prefix, containerId, opts) {
    var p = data.payload;
    applyHead(prefix, data);
    setText(prefix + "-subtitle", (data.subtitle || "") + " " + (p.stacked ? "stacked" : "grouped"));
    var spec = {
      categories: p.categories,
      series: p.series,
      stacked: !!p.stacked,
      yLabel: p.y_label || "",
      palette: data.palette,
      showLabels: opts && opts.showLabels,
      showLegend: true
    };
    var option = barOption(spec);
    if (opts && opts.logY) {
      option.yAxis.type = "log";
      option.yAxis.min = 1;
      option.yAxis.logBase = 10;
    }
    mountECharts(containerId, option);
    noteBlock(prefix + "-notes", data, (opts && opts.extraNotes) || []);
  }

  function groupPmode(p) {
    var groups = {
      clock: { id: "clock", title: "H clock · MHz", yLabel: "H clock (MHz)", indices: [] },
      time: { id: "time", title: "Host & device time · µs", yLabel: "time (µs)", indices: [] }
    };
    p.categories.forEach(function (cat, i) {
      var isClock = /MHz|GHz|kHz|\bHz\b|clock/i.test(cat);
      (isClock ? groups.clock : groups.time).indices.push(i);
    });
    return [groups.clock, groups.time].filter(function (g) { return g.indices.length > 0; });
  }

  function renderPmode(data) {
    var p = data.payload;
    applyHead("pmode", data);
    setText("pmode-subtitle", "grouped · mixed units split into unit panels");
    var wrap = $("chart-pmode");
    if (!wrap) throw new Error("chart-pmode container missing");
    wrap.innerHTML = "";
    var groups = groupPmode(p);
    groups.forEach(function (g, gi) {
      var panel = document.createElement("div");
      panel.className = "pmode-panel";
      var h = document.createElement("h4");
      h.textContent = g.title;
      var div = document.createElement("div");
      div.className = "chart";
      div.id = "chart-pmode-" + g.id;
      panel.appendChild(h);
      panel.appendChild(div);
      wrap.appendChild(panel);
      mountECharts(div, barOption({
        categories: p.categories.filter(function (_, i) { return g.indices.indexOf(i) >= 0; }),
        series: p.series.map(function (s) {
          return { name: s.name, values: g.indices.map(function (i) { return s.values[i]; }) };
        }),
        stacked: false,
        yLabel: g.yLabel,
        palette: data.palette,
        showLegend: gi === 0,
        showLabels: true
      }));
    });
    noteBlock("pmode-notes", data, [
      "Mixed units: the clock metric (MHz) and the time metrics (µs) are split into separate panels, so bars are only comparable within a panel.",
      ""
    ]);
  }

  /* -------------------------------------------------------------------- line */

  function renderBubble(data) {
    var p = data.payload;
    var totals = (p.categories || []).map(function (_, i) {
      return p.series.reduce(function (acc, s) { return acc + (s.values[i] || 0); }, 0);
    });
    var extra = (p.categories || []).map(function (cat, i) {
      return cat + ": " + numCompact(totals[i]) + " cycles total";
    });
    renderBars(data, "bubble", "chart-bubble", {
      extraNotes: extra.concat([
        "Static budget only; measured stalls are in the activity timeline above. "
      ])
    });
    setText("bubble-subtitle", data.subtitle || "cycles per call (stacked)");
  }

  /* ------------------------------------------------------------ diagnostics */

  function renderBuffers(data) {
    var p = data.payload;
    renderBars(data, "buffers", "chart-buffers", { showLabels: true, showLegend: true });
    var ll = p.little_law || {};
    var stats = $("buffers-stats");
    if (stats) {
      stats.innerHTML =
        statCard(num(p.total_in_flight_bytes, 0) + " B", "Total in flight", "8 columns · FIFO depth") +
        statCard(num(ll.bandwidth_share_gbps, 2) + " GB/s", "Bandwidth share", "per column") +
        statCard("2.46 µs", "Coverable latency", "per column at 6.24 GB/s") +
        statCard("9.1 KiB", "Tightest stream", "q35m_a* depth 1");
    }
    setText("buffers-title", "In-flight bytes vs latency coverage");
    setText("buffers-subtitle", "bytes per column · second series = needed at 1 µs");
    noteBlock("buffers-notes", data, [
      "No cache and no prefetcher on the array; FIFO depth is the latency-hiding mechanism.",
      "Measured/derived on the 9B decode design; the weight streams q35m_a* are depth 1."
    ]);
  }

  function renderTrafficSplitBars(data) {
    var p = data.payload;
    applyHead("traffic-split-chart", data);
    setText("traffic-split-chart-subtitle", "per shim channel, attributed by the design's route endpoints");
    var option = {
      animation: false,
      grid: { left: 64, right: 64, top: 62, bottom: 46, containLabel: true },
      legend: {
        top: 8, left: "center", itemWidth: 11, itemHeight: 8, itemGap: 16,
        textStyle: { color: COLORS.ink2, fontSize: 11.5 }
      },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        confine: true,
        backgroundColor: "#ffffff", borderColor: "#dbe3ee", borderWidth: 1,
        padding: [9, 12], textStyle: { color: COLORS.ink, fontSize: 12 },
        extraCssText: "box-shadow:0 14px 36px -16px rgba(15,23,42,.45);border-radius:10px;",
        formatter: function (params) {
          var rows = Array.isArray(params) ? params : [params];
          var head = rows.length ? rows[0].axisValueLabel || rows[0].axisValue : "";
          return "<div style='min-width:220px'><div style='font-weight:650;margin-bottom:4px'>" + esc(head) + "</div>" +
            rows.map(function (r) {
              var unit = r.seriesName.indexOf("MB") >= 0 ? " MB" : " events";
              return "<div style='font-size:12px'>" + r.marker + esc(r.seriesName) + ": <b>" +
                numCompact(r.value) + "</b>" + unit + "</div>";
            }).join("") + "</div>";
        }
      },
      xAxis: {
        type: "category",
        data: p.categories || [],
        axisTick: { show: false },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        axisLabel: { color: COLORS.ink2, fontSize: 11, interval: 0 }
      },
      yAxis: [
        {
          type: "value", name: "measured MB", position: "left",
          nameTextStyle: { color: COLORS.muted, fontSize: 10.5 },
          axisLabel: { color: COLORS.muted, fontSize: 10.5 },
          splitLine: { lineStyle: { color: "#eef2f7" } }
        },
        {
          type: "value", name: "events / dispatch", position: "right",
          nameTextStyle: { color: COLORS.muted, fontSize: 10.5 },
          axisLabel: { color: COLORS.muted, fontSize: 10.5 },
          splitLine: { show: false }
        }
      ],
      series: [
        {
          name: (p.series[0] || {}).name || "measured bytes (MB)",
          type: "bar", yAxisIndex: 0, barMaxWidth: 34,
          data: (p.series[0] || {}).values || [],
          itemStyle: { color: COLORS.blue, borderRadius: [3, 3, 0, 0] },
          label: { show: true, position: "top", fontSize: 9.5, color: COLORS.muted,
            formatter: function (x) { return numCompact(x.value); } }
        },
        {
          name: (p.series[1] || {}).name || "descriptor events / dispatch",
          type: "bar", yAxisIndex: 1, barMaxWidth: 34,
          data: (p.series[1] || {}).values || [],
          itemStyle: { color: COLORS.amber, borderRadius: [3, 3, 0, 0] }
        }
      ]
    };
    mountECharts("chart-traffic-split", option);
    noteBlock("traffic-split-chart-notes", data, []);
  }

  X.register("bars", renderBars);
  X.registerDataset("traffic_split_bars", renderTrafficSplitBars);
  X.registerDataset("model_buffers", renderBuffers);
  X.registerDataset("vliw", function (data) {
    renderBars(data, "vliw", "chart-vliw", {
      extraNotes: ["Bars are stacked on the same cycle slot, so the total can exceed 1.0."]
    });
  });
  X.registerDataset("coverage", function (data) {
    renderBars(data, "coverage", "chart-coverage", { showLabels: true });
  });
  X.registerDataset("pmode", renderPmode);
  X.registerDataset("bubble", renderBubble);

})(window.XDNA_APP);
