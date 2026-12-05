/* XDNA profiling dashboard — renders every xdna.viz/v1 chart from window.XDNA_VIZ.
 * Classic script, no modules, no fetch, no network: works from file://.
 */
(function () {
  "use strict";

  var VIZ = window.XDNA_VIZ || {};
  var BUILD = window.XDNA_VIZ_BUILD || {};
  var EXPECTED_DATASETS = 12;

  var errors = [];
  var chartCount = 0;
  var echartsCharts = [];
  var flameChart = null;

  var COLORS = {
    blue: "#3470c8",
    blueDark: "#245699",
    blueSoft: "#e8f0fc",
    green: "#3c965a",
    red: "#c84646",
    redDark: "#7a2626",
    amber: "#e68c28",
    purple: "#825ab4",
    gray: "#969696",
    slate: "#64748b",
    ink: "#0f172a",
    ink2: "#334155",
    muted: "#64748b",
    line: "#e2e8f0"
  };
  var FALLBACK_SERIES = ["#3470c8", "#3c965a", "#e68c28", "#825ab4", "#c84646", "#969696", "#0f766e", "#7c3aed"];

  /* ---------------------------------------------------------------- utils */

  function $(id) {
    return document.getElementById(id);
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function isNum(v) {
    return typeof v === "number" && isFinite(v);
  }

  function num(value, digits) {
    if (!isNum(value)) return "—";
    var d = digits == null ? 2 : digits;
    return Number(value).toLocaleString("en-US", {
      minimumFractionDigits: d,
      maximumFractionDigits: d
    });
  }

  function numCompact(value) {
    if (!isNum(value)) return "—";
    if (Number.isInteger(value)) return value.toLocaleString("en-US");
    var abs = Math.abs(value);
    var digits = abs < 1 ? 4 : abs < 100 ? 2 : 0;
    return Number(value).toLocaleString("en-US", { maximumFractionDigits: digits });
  }

  function axisNum(value) {
    if (!isNum(value)) return "";
    var abs = Math.abs(value);
    var digits = abs >= 100 ? 0 : abs >= 10 ? 1 : 2;
    return String(Number(value.toFixed(digits)));
  }

  function humanNs(ns) {
    if (!isNum(ns)) return "—";
    var abs = Math.abs(ns);
    if (abs >= 1e6) return num(ns / 1e6, 2) + " ms";
    if (abs >= 1e3) return num(ns / 1e3, 2) + " µs";
    return num(ns, 1) + " ns";
  }

  function nsBoth(ns) {
    if (!isNum(ns)) return "—";
    var abs = Math.abs(ns);
    if (abs >= 1e6) return num(ns, 0) + " ns <span class='t-alt'>(" + num(ns / 1e6, 2) + " ms)</span>";
    if (abs >= 1e3) return num(ns, 1) + " ns <span class='t-alt'>(" + num(ns / 1e3, 2) + " µs)</span>";
    return num(ns, 1) + " ns";
  }

  function valueWithNs(ns) {
    if (!isNum(ns)) return "—";
    var human = humanNs(ns);
    if (Math.abs(ns) >= 1e3) return human + " (" + num(ns, 1) + " ns)";
    return human;
  }

  function cycles(value) {
    return isNum(value) ? num(value, 0) : "—";
  }

  function median(values) {
    if (!values.length) return null;
    var sorted = values.slice().sort(function (a, b) { return a - b; });
    var mid = Math.floor(sorted.length / 2);
    return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  }

  function timeUnit(spanNs) {
    if (isNum(spanNs) && spanNs >= 1e6) return { factor: 1e6, unit: "ms" };
    return { factor: 1e3, unit: "µs" };
  }

  function setText(id, text) {
    var node = $(id);
    if (node) node.textContent = text == null ? "" : String(text);
  }

  function statCard(value, label, sub, unit) {
    return '<div class="stat"><span class="k">' + esc(label) + "</span>" +
      '<span class="v">' + esc(value) + (unit ? "<small>" + esc(unit) + "</small>" : "") + "</span>" +
      '<span class="s">' + esc(sub) + "</span></div>";
  }

  function noteBlock(id, data, extra) {
    var node = $(id);
    if (!node) return;
    var notes = (data && data.notes ? data.notes.slice() : []).concat(extra || []);
    if (!notes.length) {
      node.hidden = true;
      node.textContent = "";
      return;
    }
    node.hidden = false;
    node.innerHTML = "<strong>Export notes / 导出说明:</strong><ul>" +
      notes.map(function (n) { return "<li>" + esc(n) + "</li>"; }).join("") +
      "</ul>";
  }

  function reportError(context, err) {
    var msg = context + ": " + (err && err.message ? err.message : String(err));
    errors.push(msg);
    if (window.console && console.error) console.error("[xdna-viz] " + msg, err);
  }

  function renderSafe(name, fn) {
    try {
      fn();
    } catch (err) {
      reportError(name, err);
    }
  }

  function requireDataset(key) {
    var data = VIZ[key];
    if (!data) throw new Error("missing window.XDNA_VIZ." + key + " (run build.py)");
    return data;
  }

  function seriesColor(palette, name, index) {
    if (palette && palette[name]) return palette[name];
    return FALLBACK_SERIES[index % FALLBACK_SERIES.length];
  }

  function applyHead(prefix, data) {
    setText(prefix + "-title", data.title || prefix);
    setText(prefix + "-subtitle", data.subtitle || "");
  }

  /* --------------------------------------------------------- chart mounting */

  function observeResize(node, fn) {
    var raf = 0;
    function run() {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(fn);
    }
    if (typeof ResizeObserver !== "undefined") {
      var ro = new ResizeObserver(run);
      ro.observe(node);
    } else {
      window.addEventListener("resize", run);
    }
  }

  function mountECharts(target, option) {
    var node = typeof target === "string" ? $(target) : target;
    if (!node) throw new Error("chart container not found: " + target);
    var chart = window.echarts.init(node, null, { renderer: "canvas" });
    chart.setOption(option);
    observeResize(node, function () { chart.resize(); });
    echartsCharts.push(chart);
    chartCount += 1;
    return chart;
  }

  /* ---------------------------------------------------------------- timeline */

  function renderTimeline(data) {
    var p = data.payload;
    var tracks = p.tracks;
    var domain = p.x_domain;
    if (!Array.isArray(domain) || domain.length !== 2) {
      domain = [Infinity, -Infinity];
      tracks.forEach(function (t) {
        t.intervals.forEach(function (iv) {
          domain[0] = Math.min(domain[0], iv.start);
          domain[1] = Math.max(domain[1], iv.end);
        });
      });
    }
    var spanNs = domain[1] - domain[0];
    var tu = timeUnit(spanNs);
    var factor = tu.factor;

    var allIntervals = [];
    var suspectCount = 0;
    var durations = [];
    var cycleValues = [];
    tracks.forEach(function (t) {
      t.intervals.forEach(function (iv) {
        allIntervals.push(iv);
        if (iv.category === "suspect") suspectCount += 1;
        durations.push(iv.end - iv.start);
        if (isNum(iv.value)) cycleValues.push(iv.value);
      });
    });
    var medNs = median(durations);

    /* stats */
    var stats = $("timeline-stats");
    if (stats) {
      stats.innerHTML =
        statCard(String(tracks.length), "Tracks", "one row per trace track") +
        statCard(String(allIntervals.length), "Intervals", suspectCount + " suspect · " + (allIntervals.length - suspectCount) + " window") +
        statCard(humanNs(spanNs), "Span", "x domain, converted from ns") +
        statCard(humanNs(medNs == null ? 0 : medNs), "Median window", "median " + (isNum(median(cycleValues)) ? cycles(median(cycleValues)) : "—") + " cycles");
    }
    var suspectNote = $("timeline-suspect-note");
    if (suspectNote) {
      suspectNote.textContent = suspectCount === 0
        ? "This export contains 0 suspect intervals; the red hatched style is still wired for future data."
        : "This export contains " + suspectCount + " suspect interval(s).";
    }

    setText("timeline-subtitle", (data.subtitle || "ns intervals per track") + " · " + tu.unit);

    var labels = tracks.map(function (t) {
      var text = t.label || t.id || "track";
      var m = /^(run \d+ dispatch \d+) (tile.*)$/.exec(text);
      return m ? m[1] + "\n" + m[2] : text;
    });

    var items = [];
    tracks.forEach(function (t, trackIndex) {
      t.intervals.forEach(function (iv) {
        items.push({
          value: [trackIndex, iv.start / factor, iv.end / factor],
          interval: iv,
          trackLabel: t.label || t.id,
          trackIndex: trackIndex
        });
      });
    });

    var trackCount = Math.max(1, tracks.length);
    var xName = (p.x_label || "time since first window (ns)").replace(/\(ns\)/, "(" + tu.unit + ")");

    var baseOption = {
      animation: false,
      grid: { left: 216, right: 28, top: 20, bottom: 72, containLabel: false },
      tooltip: {
        trigger: "item",
        confine: true,
        backgroundColor: "#ffffff",
        borderColor: "#dbe3ee",
        borderWidth: 1,
        padding: [10, 12],
        textStyle: { color: COLORS.ink, fontSize: 12.5 },
        extraCssText: "box-shadow:0 14px 36px -16px rgba(15,23,42,.45);border-radius:10px;",
        formatter: function (params) {
          var item = params && params.dataIndex != null ? items[params.dataIndex] : params.data;
          if (!item || !item.interval) return "";
          var iv = item.interval;
          var meta = iv.meta || {};
          var suspect = iv.category === "suspect";
          var cat = suspect
            ? '<span style="color:#c84646;font-weight:700">suspect</span>'
            : '<span style="color:#3470c8;font-weight:700">window</span>';
          var row = function (k, v) {
            return '<tr><td style="color:#64748b;padding:2px 12px 2px 0;vertical-align:top">' + k +
              '</td><td style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px;color:#0f172a">' + v + "</td></tr>";
          };
          var dispatchText = meta.dispatch == null ? "—" : esc(meta.dispatch);
          if (meta.run != null) dispatchText = "run " + esc(meta.run) + " · dispatch " + dispatchText;
          var out = '<div style="min-width:275px">' +
            '<div style="font-weight:650;font-size:13px;margin-bottom:1px">' + esc(iv.label || iv.id || "interval") + " " + cat + "</div>" +
            '<div style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:11px;color:#64748b;margin-bottom:7px">' + esc(item.trackLabel) + "</div>" +
            '<table style="border-collapse:collapse;font-size:12px;line-height:1.5">' +
            row("start", nsBoth(iv.start)) +
            row("end", nsBoth(iv.end)) +
            row("duration", nsBoth(iv.end - iv.start)) +
            row("cycles", cycles(iv.value)) +
            row("dispatch", dispatchText) +
            "</table>";
          if (suspect) {
            out += '<div style="margin-top:7px;padding-top:7px;border-top:1px solid #f0d2d2;color:#c84646;font-size:11.5px;max-width:300px">' +
              "Dropped marker — width is <b>not</b> kernel time. 该区间不是有效内核时间。</div>";
          }
          return out + "</div>";
        }
      },
      xAxis: {
        type: "value",
        min: domain[0] / factor,
        max: domain[1] / factor,
        name: xName,
        nameLocation: "middle",
        nameGap: 40,
        nameTextStyle: { color: COLORS.muted, fontSize: 11.5 },
        axisLabel: {
          color: COLORS.muted,
          fontSize: 11,
          hideOverlap: true,
          formatter: function (v) {
            /* ECharts appends a label at the exact max; avoid the "30 30.6" overlap. */
            if (Math.abs(v - domain[1] / factor) < 1e-6 && Math.abs((domain[1] / factor) % 5) > 1e-6) return "";
            return axisNum(v);
          }
        },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        axisTick: { lineStyle: { color: "#cbd5e1" } },
        splitLine: { show: true, lineStyle: { color: "#eef2f7" } },
        axisPointer: { label: { backgroundColor: COLORS.ink2 } }
      },
      yAxis: {
        type: "category",
        data: labels,
        inverse: true,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: COLORS.ink2, fontSize: 11.5, lineHeight: 15, width: 196, overflow: "truncate" },
        splitArea: { show: true, areaStyle: { color: ["#f8fafc", "#ffffff"] } }
      },
      dataZoom: [
        { type: "inside", xAxisIndex: 0, filterMode: "none", zoomOnMouseWheel: true, moveOnMouseMove: false },
        {
          type: "slider", xAxisIndex: 0, filterMode: "none", height: 16, bottom: 8,
          borderColor: "#e2e8f0", backgroundColor: "#f8fafc", fillerColor: "rgba(52,112,200,.14)",
          handleStyle: { color: "#ffffff", borderColor: COLORS.blue },
          moveHandleStyle: { color: COLORS.blue },
          dataBackground: { lineStyle: { color: "#94a3b8" }, areaStyle: { color: "#e2e8f0" } },
          textStyle: { color: COLORS.muted, fontSize: 10 },
          brushSelect: false
        }
      ],
      series: [{
        type: "custom",
        name: "trace windows",
        renderItem: function (params, api) {
          var track = api.value(0);
          var start = api.coord([api.value(1), track]);
          var end = api.coord([api.value(2), track]);
          if (!start || !end) return;
          var band = params.coordSys.height / trackCount;
          var height = Math.max(9, Math.min(28, band * 0.52));
          var x = Math.min(start[0], end[0]);
          var w = Math.max(1.6, Math.abs(end[0] - start[0]));
          var rect = echarts.graphic.clipRectByRect(
            { x: x, y: start[1] - height / 2, width: w, height: height },
            { x: params.coordSys.x, y: params.coordSys.y, width: params.coordSys.width, height: params.coordSys.height }
          );
          if (!rect) return;
          var suspect = params.dataIndex != null && items[params.dataIndex] && items[params.dataIndex].interval.category === "suspect";
          return {
            type: "rect",
            shape: rect,
            style: {
              fill: suspect ? COLORS.red : COLORS.blue,
              stroke: suspect ? COLORS.redDark : COLORS.blueDark,
              lineWidth: 1,
              lineDash: suspect ? [3, 2] : null,
              opacity: suspect ? 0.96 : 0.9
            },
            emphasis: {
              style: { fill: suspect ? "#a83636" : COLORS.blueDark, stroke: COLORS.ink, lineWidth: 1.5, opacity: 1 }
            }
          };
        },
        encode: { x: [1, 2], y: 0 },
        data: items,
        clip: true
      }]
    };

    var option = {
      baseOption: baseOption,
      media: [{
        query: { maxWidth: 600 },
        option: {
          grid: { left: 128, right: 14 },
          yAxis: { axisLabel: { width: 106, fontSize: 10.5 } }
        }
      }]
    };

    var chart = mountECharts("chart-timeline", option);
    var reset = $("timeline-reset");
    if (reset) {
      reset.addEventListener("click", function () {
        chart.dispatchAction({ type: "dataZoom", start: 0, end: 100 });
      });
    }
    noteBlock("timeline-notes", data, []);
  }

  /* ------------------------------------------------------------------- flame */

  function flameMeta(d) {
    var data = d && d.data ? d.data : d;
    return (data && data.meta) || {};
  }

  function flameValue(d) {
    var data = d && d.data ? d.data : d;
    return data && data.value;
  }

  function flameName(d) {
    var data = d && d.data ? d.data : d;
    return data && data.name;
  }

  function renderFlame(data) {
    var host = $("chart-flame");
    var details = $("flame-details");
    if (!host) throw new Error("chart-flame container missing");
    var fg = window.flamegraph && (window.flamegraph.default || window.flamegraph);
    if (typeof fg !== "function") throw new Error("d3-flame-graph not loaded (window.flamegraph.default missing)");
    if (typeof window.d3 === "undefined") throw new Error("d3 not loaded");

    setText("flame-subtitle", (data.subtitle || "dispatch → tile → call") + " · width = ns (" + humanNs(data.payload.root.value) + ")");

    function colorFor(d) {
      var m = flameMeta(d);
      if (m.suspect) return COLORS.red;
      var depth = d && typeof d.depth === "number" ? d.depth : inferDepth(d);
      if (depth === 0) return COLORS.slate;
      if (depth === 1) return COLORS.green;
      if (depth === 2) return COLORS.purple;
      return COLORS.blue;
    }

    function inferDepth(d) {
      var name = flameName(d) || "";
      if (name === "trace") return 0;
      if (/^dispatch /i.test(name)) return 1;
      if (/^tile/i.test(name)) return 2;
      return 3;
    }

    function showDetails(d) {
      if (!details || !d) return;
      var m = flameMeta(d);
      var value = flameValue(d);
      var breadcrumb = typeof d.ancestors === "function"
        ? d.ancestors().reverse().map(function (a) { return flameName(a); }).join(" › ")
        : flameName(d);
      details.innerHTML =
        "<div><strong>" + esc(flameName(d)) + "</strong>" +
        ' <span style="font-family:ui-monospace,Menlo,Consolas,monospace;color:#245699">' +
        esc(valueWithNs(value)) + "</span>" +
        (isNum(m.cycles) ? ' <span style="color:#64748b">· ' + cycles(m.cycles) + " cycles</span>" : "") +
        (m.suspect ? ' <span class="sus">· SUSPECT (dropped marker, not kernel time)</span>' : "") +
        "</div>" +
        '<div class="crumb" style="margin-top:3px">' + esc(breadcrumb) + "</div>";
    }

    function makeTooltip() {
      var tip = window.flamegraph.tooltip.defaultFlamegraphTooltip();
      tip.text(function (d) {
        var m = flameMeta(d);
        var value = flameValue(d);
        var text = (flameName(d) || "frame") + "\n" +
          "value: " + valueWithNs(value);
        if (isNum(m.cycles)) text += "\ncycles: " + cycles(m.cycles);
        if (m.suspect) text += "\nsuspect: YES — dropped marker, width is not kernel time";
        else if ("suspect" in m) text += "\nsuspect: no";
        return text;
      });
      return tip;
    }

    function build() {
      var width = Math.max(300, host.clientWidth - 24);
      if (flameChart && typeof flameChart.destroy === "function") {
        try { flameChart.destroy(); } catch (e) { /* ignore */ }
      }
      host.innerHTML = "";
      flameChart = fg()
        .width(width)
        .cellHeight(48)
        .transitionDuration(0)
        .sort(false)
        .minFrameSize(1)
        .setColorMapper(colorFor)
        .tooltip(makeTooltip())
        .onClick(showDetails);
      window.d3.select(host).datum(data.payload.root).call(flameChart);
      chartCount += 1;
    }

    build();
    var timer = 0;
    if (typeof ResizeObserver !== "undefined") {
      var ro = new ResizeObserver(function () {
        clearTimeout(timer);
        timer = setTimeout(build, 140);
      });
      ro.observe(host);
    } else {
      window.addEventListener("resize", function () {
        clearTimeout(timer);
        timer = setTimeout(build, 140);
      });
    }

    var reset = $("flame-reset");
    if (reset) {
      reset.addEventListener("click", function () {
        if (flameChart && typeof flameChart.resetZoom === "function") flameChart.resetZoom();
      });
    }
    noteBlock("flame-notes", data, [
      "Width is time (ns), not CPU-style stack depth; click a frame to zoom into it."
    ]);
  }

  /* -------------------------------------------------------------------- bars */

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
    setText(prefix + "-subtitle", (data.subtitle || "") + " · " + (p.stacked ? "stacked" : "grouped"));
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
      clock: { id: "clock", title: "H clock / 时钟 · MHz", yLabel: "H clock (MHz)", indices: [] },
      time: { id: "time", title: "Host & device time / 时间 · µs", yLabel: "time (µs)", indices: [] }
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
      "单位不同的量已拆成独立面板；只在同一面板内比较柱高。"
    ]);
  }

  /* -------------------------------------------------------------------- line */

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

  function percent(value, digits) {
    return isNum(value) ? num(value * 100, digits == null ? 1 : digits) + "%" : "—";
  }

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

  function mergeIntervals(intervals) {
    if (!intervals.length) return [];
    var sorted = intervals.slice().sort(function (a, b) { return a.start - b.start; });
    var out = [{ start: sorted[0].start, end: sorted[0].end }];
    for (var i = 1; i < sorted.length; i += 1) {
      var last = out[out.length - 1];
      if (sorted[i].start > last.end) out.push({ start: sorted[i].start, end: sorted[i].end });
      else last.end = Math.max(last.end, sorted[i].end);
    }
    return out;
  }

  function unionDuration(intervals) {
    return mergeIntervals(intervals).reduce(function (acc, iv) { return acc + (iv.end - iv.start); }, 0);
  }

  function intersectionDuration(a, b) {
    var ua = mergeIntervals(a);
    var ub = mergeIntervals(b);
    var i = 0, j = 0, total = 0;
    while (i < ua.length && j < ub.length) {
      var lo = Math.max(ua[i].start, ub[j].start);
      var hi = Math.min(ua[i].end, ub[j].end);
      if (hi > lo) total += hi - lo;
      if (ua[i].end < ub[j].end) i += 1;
      else j += 1;
    }
    return total;
  }

  function renderActivity(data) {
    var p = data.payload;
    applyHead("activity", data);
    var tracks = p.tracks || [];
    if (!tracks.length) {
      setText("activity-subtitle", "no activity spans");
      noteBlock("activity-notes", data, []);
      return;
    }
    var domain = p.x_domain;
    if (!Array.isArray(domain) || domain.length !== 2) {
      domain = [0, 0];
      tracks.forEach(function (t) {
        t.intervals.forEach(function (iv) {
          domain[0] = Math.min(domain[0], iv.start);
          domain[1] = Math.max(domain[1], iv.end);
        });
      });
    }
    var span = domain[1] - domain[0];
    var tu = timeUnit(span);

    /* Old exports had negative timestamps (the anchor was subtracted twice).
     * Normalize only if negatives are actually present; the current export starts
     * at 0, so this is a no-op and rows line up with the windows track. */
    var minStart = Infinity;
    tracks.forEach(function (t) {
      if (t.id === "windows") return;
      t.intervals.forEach(function (iv) { minStart = Math.min(minStart, iv.start); });
    });
    var offset = (isFinite(minStart) && minStart < 0) ? -minStart : 0;
    var normalized = tracks.map(function (t) {
      var shift = t.id === "windows" ? 0 : offset;
      var intervals = t.intervals.map(function (iv) {
        return {
          start: iv.start + shift,
          end: iv.end + shift,
          label: iv.label,
          category: iv.category,
          value: iv.value
        };
      });
      return { id: t.id, label: t.label, intervals: intervals };
    });

    var clipped = 0;
    var items = [];
    var adjustedById = {};
    normalized.forEach(function (t, ti) {
      var adjusted = [];
      t.intervals.forEach(function (iv) {
        var a = Math.max(iv.start, domain[0]);
        var b = Math.min(iv.end, domain[1]);
        if (b <= a) { clipped += 1; return; }
        if (a !== iv.start || b !== iv.end) clipped += 1;
        var adjustedIv = { start: a, end: b, label: iv.label, category: iv.category, value: iv.value };
        adjusted.push(adjustedIv);
        items.push({
          value: [ti, a / tu.factor, b / tu.factor],
          interval: adjustedIv,
          trackId: t.id,
          trackLabel: t.label
        });
      });
      adjustedById[t.id] = adjusted;
    });

    var colors = {
      windows: COLORS.blue,
      dma: COLORS.green,
      vector: COLORS.amber,
      mem_stall: COLORS.red,
      lock_stall: COLORS.purple
    };
    var labels = tracks.map(function (t) {
      return ((t.label || t.id).replace(/_/g, " ")) + " (" + t.intervals.length + ")";
    });

    var dmaIv = adjustedById.dma || [];
    var vecIv = adjustedById.vector || [];
    var memIv = adjustedById.mem_stall || [];
    var lockIv = adjustedById.lock_stall || [];
    var dmaFrac = span ? unionDuration(dmaIv) / span : 0;
    var vecFrac = span ? unionDuration(vecIv) / span : 0;
    var overlapFrac = span ? intersectionDuration(dmaIv, vecIv) / span : 0;
    var stallFrac = span ? unionDuration(memIv.concat(lockIv)) / span : 0;
    var windowFrac = span ? unionDuration(adjustedById.windows || []) / span : 0;

    var stats = $("activity-stats");
    if (stats) {
      stats.innerHTML =
        statCard(percent(dmaFrac, 1), "DMA busy", "merged PORT_RUNNING intervals") +
        statCard(percent(vecFrac, 1), "Vector busy", "merged INSTR_VECTOR intervals") +
        statCard(percent(overlapFrac, 1), "vector∩DMA", "genuine latency hiding") +
        statCard(percent(stallFrac, 1), "Stalls", "mem + lock stall, merged");
    }

    var option = {
      animation: false,
      grid: { left: 150, right: 28, top: 20, bottom: 78, containLabel: false },
      tooltip: {
        trigger: "item",
        confine: true,
        backgroundColor: "#ffffff",
        borderColor: "#dbe3ee",
        borderWidth: 1,
        padding: [10, 12],
        textStyle: { color: COLORS.ink, fontSize: 12.5 },
        extraCssText: "box-shadow:0 14px 36px -16px rgba(15,23,42,.45);border-radius:10px;",
        formatter: function (params) {
          if (!params || params.dataIndex == null) return "";
          var item = items[params.dataIndex];
          if (!item) return "";
          var iv = item.interval;
          var row = function (k, v) {
            return '<tr><td style="color:#64748b;padding:2px 12px 2px 0">' + k +
              '</td><td style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px">' + v + "</td></tr>";
          };
          return '<div style="min-width:250px"><div style="font-weight:650;margin-bottom:1px">' + esc(item.trackLabel) +
            " · " + esc(iv.label || "") + "</div>" +
            '<div style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:11px;color:#64748b;margin-bottom:6px">category ' +
            esc(iv.category || "—") + "</div>" +
            '<table style="border-collapse:collapse;font-size:12px;line-height:1.5">' +
            row("start", nsBoth(iv.start)) +
            row("end", nsBoth(iv.end)) +
            row("duration", nsBoth(iv.end - iv.start)) +
            row("cycles", cycles(iv.value)) +
            "</table></div>";
        }
      },
      xAxis: {
        type: "value",
        min: domain[0] / tu.factor,
        max: domain[1] / tu.factor,
        name: (p.x_label || "time (ns)").replace(/\(ns\)/, "(" + tu.unit + ")"),
        nameLocation: "middle",
        nameGap: 40,
        nameTextStyle: { color: COLORS.muted, fontSize: 11.5 },
        axisLabel: {
          color: COLORS.muted,
          fontSize: 11,
          hideOverlap: true,
          formatter: function (v) {
            if (Math.abs(v - domain[1] / tu.factor) < 1e-6 && Math.abs((domain[1] / tu.factor) % 5) > 1e-6) return "";
            return axisNum(v);
          }
        },
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        splitLine: { show: true, lineStyle: { color: "#eef2f7" } }
      },
      yAxis: {
        type: "category",
        data: labels,
        inverse: true,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: COLORS.ink2, fontSize: 11, width: 138, overflow: "truncate" },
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
      series: [{
        type: "custom",
        name: "activity",
        renderItem: function (params, api) {
          var trackIndex = api.value(0);
          var start = api.coord([api.value(1), trackIndex]);
          var end = api.coord([api.value(2), trackIndex]);
          if (!start || !end) return;
          var band = params.coordSys.height / Math.max(1, tracks.length);
          var height = Math.max(8, Math.min(24, band * 0.5));
          var rect = echarts.graphic.clipRectByRect(
            { x: Math.min(start[0], end[0]), y: start[1] - height / 2, width: Math.max(0.7, Math.abs(end[0] - start[0])), height: height },
            { x: params.coordSys.x, y: params.coordSys.y, width: params.coordSys.width, height: params.coordSys.height }
          );
          if (!rect) return;
          var item = items[params.dataIndex];
          var color = item ? (colors[item.trackId] || COLORS.blue) : COLORS.blue;
          return {
            type: "rect",
            shape: rect,
            style: { fill: color, stroke: color, lineWidth: 0, opacity: 0.9 },
            emphasis: { style: { fill: color, opacity: 1, stroke: COLORS.ink, lineWidth: 1 } }
          };
        },
        encode: { x: [1, 2], y: 0 },
        data: items,
        clip: true
      }]
    };
    option = {
      baseOption: option,
      media: [{
        query: { maxWidth: 600 },
        option: {
          grid: { left: 108, right: 14 },
          yAxis: { axisLabel: { width: 94, fontSize: 10 } }
        }
      }]
    };
    var chart = mountECharts("chart-activity", option);
    var reset = $("activity-reset");
    if (reset) {
      reset.addEventListener("click", function () {
        chart.dispatchAction({ type: "dataZoom", start: 0, end: 100 });
      });
    }
    setText("activity-subtitle", (data.subtitle || "") + " · " + tracks.length + " tracks" +
      (offset ? " · normalized +" + num(offset / 1000, 2) + " µs" : ""));

    var callout = $("activity-callout");
    if (callout) {
      var ratio = dmaFrac ? overlapFrac / dmaFrac : 0;
      callout.className = "callout " + (ratio < 0.6 ? "bound" : "good");
      callout.innerHTML = "<h4>Latency hiding / 延迟隐藏</h4><p>" +
        "Windows cover <b>" + percent(windowFrac, 1) + "</b> of the dispatch. DMA is busy <b>" + percent(dmaFrac, 1) +
        "</b>, vector <b>" + percent(vecFrac, 1) + "</b>, and only <b>" + percent(overlapFrac, 1) +
        "</b> is genuine overlap. That is <b>" + percent(ratio, 0) + "</b> of the DMA stream hidden by compute" +
        (ratio < 0.6 ? "; the two streams mostly serialize." : "; the streams overlap well.") +
        "<br><span class=\"zh\">DMA 与 vector 只有 " + percent(overlapFrac, 1) + " 的区间真正重叠；低重叠说明两条流基本串行。</span>" +
        (offset ? "<br><span class=\"zh\">活动区间已按导出偏移归一化 +" + num(offset / 1000, 3) + " µs，覆盖比例与 overlap bars 一致。</span>" : "") +
        "</p>";
    }
    noteBlock("activity-notes", data, [
      offset ? "Renderer normalized the activity streams by +" + num(offset / 1000, 3) + " µs (export offset) to align with the dispatch window; coverage fractions then match the overlap bars." : "Activity timestamps align with the dispatch window as exported.",
      clipped ? clipped + " interval(s) fell outside x_domain and were clipped." : "All intervals are inside x_domain."
    ]);
  }

  /* ----------------------------------------------------------- overlap bars */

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
        "Static budget only; measured stalls are in the activity timeline above. · 仅为静态预算。"
      ])
    });
    setText("bubble-subtitle", data.subtitle || "cycles per call (stacked)");
  }

  /* -------------------------------------------------------------------- data */

  function describeDataset(data) {
    var p = data.payload;
    switch (data.kind) {
      case "timeline": {
        var intervals = p.tracks.reduce(function (a, t) { return a + t.intervals.length; }, 0);
        var suspects = p.tracks.reduce(function (a, t) {
          return a + t.intervals.filter(function (i) { return i.category === "suspect"; }).length;
        }, 0);
        return p.tracks.length + " tracks · " + intervals + " intervals · " + suspects + " suspect";
      }
      case "flame": {
        var nodes = 0, suspects = 0, stack = [p.root];
        while (stack.length) {
          var node = stack.pop();
          nodes += 1;
          if ((node.meta || {}).suspect) suspects += 1;
          (node.children || []).forEach(function (c) { stack.push(c); });
        }
        return nodes + " nodes · " + suspects + " suspect";
      }
      case "roofline":
        return (p.points || []).length + " point(s) · " + (p.ceilings || []).length + " ceilings";
      case "bars":
        return p.categories.length + " categories · " + p.series.length + " series · " + (p.stacked ? "stacked" : "grouped");
      case "line": {
        var points = p.series.reduce(function (a, s) { return a + s.points.length; }, 0);
        return p.series.length + " series · " + points + " points · " + (p.annotations || []).length + " annotation";
      }
      case "histogram":
        return p.bins.length + " bins";
      default:
        return data.kind;
    }
  }

  function renderDataTable() {
    var body = $("dataset-table-body");
    if (!body) return;
    var keys = Object.keys(VIZ);
    if (!keys.length) {
      body.innerHTML = '<tr><td colspan="6">window.XDNA_VIZ is empty — run build.py.</td></tr>';
      return;
    }
    var sources = (BUILD.sources || []).reduce(function (acc, s) {
      acc[s.name.replace(/\.viz\.json$/, "")] = s;
      return acc;
    }, {});
    body.innerHTML = keys.map(function (key, i) {
      var data = VIZ[key];
      var src = sources[key] || {};
      return "<tr><td>" + (i + 1) + "</td><td>" + esc(key) + "</td>" +
        '<td><span class="kind">' + esc(data.kind) + "</span></td>" +
        "<td>" + esc(describeDataset(data)) + "</td>" +
        "<td>" + esc(src.name || key + ".viz.json") + "</td>" +
        '<td class="sha" title="' + esc(src.sha256 || "") + '">' + esc((src.sha256 || "—").slice(0, 12)) + "</td></tr>";
    }).join("");
  }

  /* --------------------------------------------------------------- chrome/ui */

  function setStatus(kind, text, detail) {
    var dot = $("status-dot");
    var t = $("status-text");
    var d = $("status-detail");
    if (dot) dot.className = "dot " + kind;
    if (t) t.textContent = text;
    if (d) d.textContent = detail;
  }

  function showErrors() {
    var banner = $("error-banner");
    var list = $("error-list");
    if (!banner || !list) return;
    if (!errors.length) {
      banner.classList.remove("show");
      return;
    }
    list.innerHTML = errors.map(function (e) { return "<li>" + esc(e) + "</li>"; }).join("");
    banner.classList.add("show");
  }

  function setupNav() {
    var links = Array.prototype.slice.call(document.querySelectorAll(".nav-link"));
    if (!links.length) return;
    var sections = links.map(function (a) { return document.querySelector(a.getAttribute("href")); }).filter(Boolean);
    function activate(id) {
      links.forEach(function (a) {
        a.classList.toggle("is-active", a.getAttribute("href") === "#" + id);
      });
    }
    if (typeof IntersectionObserver !== "undefined") {
      var observer = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) activate(entry.target.id);
        });
      }, { rootMargin: "-25% 0px -62% 0px", threshold: 0 });
      sections.forEach(function (s) { observer.observe(s); });
    }
    links.forEach(function (a) {
      a.addEventListener("click", function () {
        activate(a.getAttribute("href").slice(1));
      });
    });
  }

  function updateChrome() {
    var datasetCount = Object.keys(VIZ).length;
    setText("chip-datasets", datasetCount + "/" + EXPECTED_DATASETS + " datasets");
    if (BUILD.digest) {
      setText("chip-fingerprint", "data sha256 " + BUILD.digest.slice(0, 8) + "…");
      setText("footer-digest", "Data digest " + BUILD.digest.slice(0, 24) + "…");
    }
    var libs = [];
    if (window.echarts && window.echarts.version) libs.push("ECharts " + window.echarts.version);
    if (window.d3 && window.d3.version) libs.push("d3 " + window.d3.version);
    libs.push("d3-flame-graph 5.0.0");
    setText("chip-libs", libs.join(" · "));

    var canvases = document.querySelectorAll("canvas").length;
    var svgs = document.querySelectorAll("#chart-flame svg").length;
    var ok = errors.length === 0 && datasetCount === EXPECTED_DATASETS;
    setStatus(
      ok ? "ok" : (errors.length ? "bad" : "warn"),
      ok ? datasetCount + "/" + EXPECTED_DATASETS + " datasets loaded" : (errors.length ? "Charts reported " + errors.length + " error(s)" : "Dataset count mismatch"),
      datasetCount + "/" + EXPECTED_DATASETS + " datasets · " + chartCount + " charts · " + canvases + " canvas / " + svgs + " flame svg"
    );

    window.XDNA_VIZ_CHARTS = { echarts: echartsCharts.slice(), flame: flameChart };

    window.XDNA_VIZ_STATUS = {
      ok: ok,
      datasets: datasetCount,
      expectedDatasets: EXPECTED_DATASETS,
      charts: chartCount,
      canvases: canvases,
      flameSvgs: svgs,
      errors: errors.slice(),
      versions: libs,
      build: { digest: BUILD.digest || null, schema: BUILD.schema || null }
    };
  }

  /* -------------------------------------------------------------------- boot */

  function init() {
    try {
      if (typeof window.echarts === "undefined") throw new Error("ECharts failed to load from vendor/echarts.min.js");
      if (typeof window.d3 === "undefined") throw new Error("d3 failed to load from vendor/d3.min.js");
      if (typeof window.flamegraph === "undefined") throw new Error("d3-flame-graph failed to load from vendor/d3-flamegraph.umd.min.js");

      renderSafe("timeline", function () { renderTimeline(requireDataset("trace_1core_timeline")); });
      renderSafe("flame", function () { renderFlame(requireDataset("trace_1core_flame")); });
      renderSafe("sol", function () { renderSol(requireDataset("sol")); });
      renderSafe("roofline", function () { renderRoofline(requireDataset("roofline")); });
      renderSafe("activity", function () { renderActivity(requireDataset("trace_1core_activity_timeline")); });
      renderSafe("overlap", function () { renderOverlap(requireDataset("trace_1core_overlap")); });
      renderSafe("bubble", function () { renderBubble(requireDataset("bubble")); });
      renderSafe("pmode", function () { renderPmode(requireDataset("pmode")); });
      renderSafe("vliw", function () {
        renderBars(requireDataset("vliw"), "vliw", "chart-vliw", {
          extraNotes: ["Bars are stacked on the same cycle slot, so the total can exceed 1.0."]
        });
      });
      renderSafe("coverage", function () {
        renderBars(requireDataset("coverage"), "coverage", "chart-coverage", { showLabels: true });
      });
      renderSafe("readback", function () { renderLine(requireDataset("readback")); });
      renderSafe("histogram", function () { renderHistogram(requireDataset("trace_1core_histogram")); });

      renderDataTable();
      setupNav();
    } catch (err) {
      reportError("init", err);
    }
    showErrors();
    updateChrome();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
