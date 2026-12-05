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

  X.registerDataset("trace_1core_activity_timeline", renderActivity);

})(window.XDNA_APP);
