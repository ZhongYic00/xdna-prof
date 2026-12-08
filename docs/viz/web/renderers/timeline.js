/* Timeline renderer: flat trace tracks and the host-vs-device correlation view.
 * Registered as kind "timeline"; trace_1core_host overrides by dataset key.
 */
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
  var cycles = X.cycles;
  var median = X.median;
  var timeUnit = X.timeUnit;
  var setText = X.setText;
  var statCard = X.statCard;
  var noteBlock = X.noteBlock;
  var mountECharts = X.mountECharts;
  var COLORS = X.COLORS;

  function formatTime(value, rawUnit) {
    if (!isNum(value)) return "—";
    if (rawUnit === "us") {
      var alt = Math.abs(value) >= 1000
        ? ' <span class="t-alt">(' + num(value / 1000, 3) + " ms)</span>"
        : "";
      return num(value, 3) + " µs" + alt;
    }
    return nsBoth(value);
  }

  function spanText(value, rawUnit) {
    if (!isNum(value)) return "—";
    if (rawUnit === "us") {
      if (Math.abs(value) >= 1000) return num(value / 1000, 3) + " ms";
      return num(value, 3) + " µs";
    }
    return humanNs(value);
  }

  function drawTimeline(data, cfg) {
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
    var rawUnit = data.units && data.units.x === "us" ? "us" : "ns";
    var valuesAreUs = rawUnit === "us";
    var span = domain[1] - domain[0];
    var factor = valuesAreUs ? 1 : timeUnit(span).factor;
    var unit = valuesAreUs ? "µs" : (factor === 1e6 ? "ms" : "µs");
    var base = cfg.stateBase;
    var prefix = cfg.prefix;

    var allIntervals = [];
    var suspectCount = 0;
    var durations = [];
    var cycleValues = [];
    tracks.forEach(function (t) {
      t.intervals.forEach(function (iv) {
        allIntervals.push(iv);
        if (iv.category === "suspect") suspectCount += 1;
        durations.push(iv.end - iv.start);
        cycleValues.push(iv.value);
      });
    });

    var hostTrack = tracks.filter(function (t) { return t.id === "host" || /host dispatch/.test(t.label || ""); })[0];
    var devTrack = tracks.filter(function (t) { return t.id === "device" || /device/.test(t.label || ""); })[0];
    var hostStats = (p.host_stats || []).slice();

    function intervalForDispatch(track, dispatch) {
      if (!track) return null;
      for (var i = 0; i < track.intervals.length; i += 1) {
        var iv = track.intervals[i];
        var d = iv.meta && iv.meta.dispatch != null ? iv.meta.dispatch : null;
        if (d == null) {
          var m = /dispatch (\d+)/.exec(iv.label || "");
          if (m) d = Number(m[1]);
        }
        if (Number(d) === Number(dispatch)) return iv;
      }
      return null;
    }

    function renderHostStats(dispatch) {
      var hs = null;
      for (var i = 0; i < hostStats.length; i += 1) {
        if (Number(hostStats[i].dispatch) === Number(dispatch)) { hs = hostStats[i]; break; }
      }
      var hostIv = intervalForDispatch(hostTrack, dispatch);
      var devIv = intervalForDispatch(devTrack, dispatch);
      var wall = hs && isNum(hs.wall_us) ? hs.wall_us : (hostIv ? hostIv.value : NaN);
      var busy = hs && isNum(hs.busy_us) ? hs.busy_us : (devIv ? devIv.value : NaN);
      var tax = hs && isNum(hs.tax_us) ? hs.tax_us : (isNum(wall) && isNum(busy) ? wall - busy : NaN);
      var warmup = !!(hs && hs.warmup);
      var devWindow = devIv ? devIv.value : NaN;
      var stats = $(cfg.statsId || "host-stats");
      if (stats) {
        stats.innerHTML =
          statCard(num(wall, 3) + " µs", "Host wall", warmup ? "warmup · includes context/PDI setup" : "submit→dispatch return (includes sync)") +
          statCard(num(busy, 3) + " µs", "Device busy (fdinfo)", "fdinfo device busy, not kernel window") +
          statCard(num(tax, 3) + " µs", "Host tax", "wall − fdinfo device busy") +
          statCard(num(devWindow, 3) + " µs", "Device window", "first→last kernel window");
      }
      var badge = $(cfg.warmupId || "host-warmup");
      if (badge) {
        badge.hidden = !warmup;
        badge.textContent = "warmup";
      }
      var callout = $(cfg.calloutId || "host-callout");
      if (callout) {
        callout.className = "callout " + (warmup ? "bound" : "info");
        callout.innerHTML = "<h4>Host tax = wall − fdinfo device busy / 主机税 = wall − fdinfo 设备忙</h4><p>" +
          (warmup ? "<b>Dispatch 0 is the warmup dispatch.</b> " : "") +
          "Wall <b>" + num(wall, 3) + " µs</b> = fdinfo device busy <b>" + num(busy, 3) +
          " µs</b> + host tax <b>" + num(tax, 3) + " µs</b>. Device window is <b>" + num(devWindow, 3) +
          " µs</b>; the wall span includes device wait and sync, not only host work." +
          (warmup ? " Dispatch 0 also includes context/PDI setup, so its tax is not a steady-state cost." : "") +
          "<br><span class=\"zh\">主机税 = wall − fdinfo 设备忙；dispatch 0 是 warmup，含 context/PDI setup，不能当作稳态开销。</span></p>";
      }
    }

    if (cfg.stats !== "host") {
      var medNs = median(durations);
      var stats = $("timeline-stats");
      if (stats) {
        stats.innerHTML =
          statCard(String(tracks.length), "Tracks", "one row per trace track") +
          statCard(String(allIntervals.length), "Intervals", suspectCount + " suspect · " + (allIntervals.length - suspectCount) + " window") +
          statCard(spanText(span, rawUnit), "Span", "x domain, " + rawUnit + " → " + unit) +
          statCard(spanText(medNs == null ? 0 : medNs, rawUnit), "Median window", "median " + (isNum(median(cycleValues)) ? cycles(median(cycleValues)) : "—") + " cycles");
      }
    }

    setText(prefix + "-subtitle", (data.subtitle || "ns intervals per track") + " · " + unit);
    if (prefix === "timeline") {
      var suspectNote = $("timeline-suspect-note");
      if (suspectNote) {
        suspectNote.textContent = suspectCount === 0
          ? "This export contains 0 suspect intervals; the red hatched style is still wired for future data."
          : "This export contains " + suspectCount + " suspect interval(s).";
      }
    }

    var labels = tracks.map(function (t) {
      var text = t.label || t.id || "track";
      if (prefix === "timeline") {
        var m = /^(run \d+ dispatch \d+) (tile.*)$/.exec(text);
        return m ? m[1] + "\n" + m[2] : text;
      }
      return text;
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

    var dispatchRanges = {};
    tracks.forEach(function (t, ti) {
      t.intervals.forEach(function (iv) {
        var d = iv.meta && iv.meta.dispatch != null ? iv.meta.dispatch : null;
        if (d == null) {
          var m = /dispatch (\d+)/.exec(iv.label || "");
          if (m) d = Number(m[1]);
        }
        if (d == null) return;
        var r = dispatchRanges[d] || (dispatchRanges[d] = { min: Infinity, max: -Infinity, trackIndex: ti });
        if (r.trackIndex == null) r.trackIndex = ti;
        r.min = Math.min(r.min, iv.start);
        r.max = Math.max(r.max, iv.end);
      });
    });
    state[base + "Dispatch"] = dispatchRanges;
    state[base + "Domain"] = domain;
    state[base + "Factor"] = factor;

    var dispatchKeys = Object.keys(dispatchRanges).map(Number).sort(function (a, b) { return a - b; });
    var initialDispatch = (state.activeDispatch != null && dispatchRanges[state.activeDispatch])
      ? state.activeDispatch
      : (dispatchKeys.length ? dispatchKeys[0] : 0);
    var initialTrack = dispatchRanges[initialDispatch] ? dispatchRanges[initialDispatch].trackIndex : 0;

    var trackCount = Math.max(1, tracks.length);
    var xName = (p.x_label || "time since first window (ns)")
      .replace(/\((?:ns|us)\)/, "(" + unit + ")");

    var highlightSeries = {
      id: "dispatch-highlight",
      type: "custom",
      silent: true,
      z: 0,
      tooltip: { show: false },
      renderItem: function (params, api) {
        var track = api.value(0);
        var band = params.coordSys.height / trackCount;
        return {
          type: "rect",
          shape: {
            x: params.coordSys.x,
            y: params.coordSys.y + band * track - band * 0.46,
            width: params.coordSys.width,
            height: band * 0.92
          },
          style: { fill: "rgba(52,112,200,.10)", stroke: "rgba(52,112,200,.35)", lineWidth: 1 },
          silent: true
        };
      },
      data: [{ value: [initialTrack] }]
    };

    var option = {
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
          var catColor = (data.palette && data.palette[iv.category]) || (suspect ? COLORS.red : COLORS.blue);
          var cat = '<span style="color:' + catColor + ';font-weight:700">' + esc(iv.category || "interval") + "</span>";
          var row = function (k, v) {
            return '<tr><td style="color:#64748b;padding:2px 12px 2px 0;vertical-align:top">' + k +
              '</td><td style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px;color:#0f172a">' + v + "</td></tr>";
          };
          var labelDispatch = /dispatch (\d+)/.exec(iv.label || "");
          var dispatchText = meta.dispatch == null
            ? (labelDispatch ? labelDispatch[1] : "—")
            : esc(meta.dispatch);
          if (meta.run != null) dispatchText = "run " + esc(meta.run) + " · dispatch " + dispatchText;
          var out = '<div style="min-width:275px">' +
            '<div style="font-weight:650;font-size:13px;margin-bottom:1px">' + esc(iv.label || iv.id || "interval") + " " + cat + "</div>" +
            '<div style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:11px;color:#64748b;margin-bottom:7px">' + esc(item.trackLabel) + "</div>" +
            '<table style="border-collapse:collapse;font-size:12px;line-height:1.5">' +
            row("start", formatTime(iv.start, rawUnit)) +
            row("end", formatTime(iv.end, rawUnit)) +
            row("duration", formatTime(iv.end - iv.start, rawUnit)) +
            (rawUnit === "us" ? row("span", formatTime(iv.value, rawUnit)) : row("cycles", cycles(iv.value))) +
            row("dispatch", dispatchText) +
            "</table>";
          if (rawUnit === "us") {
            var hs = null;
            for (var hi = 0; hi < hostStats.length; hi += 1) {
              var hd = labelDispatch ? Number(labelDispatch[1]) : null;
              if (hd != null && Number(hostStats[hi].dispatch) === hd) { hs = hostStats[hi]; break; }
            }
            out += '<div style="margin-top:7px;padding-top:7px;border-top:1px solid #e2e8f0;color:#475569;font-size:11px;max-width:315px">' +
              "host tax = wall − fdinfo device busy" +
              (hs ? " · " + num(hs.wall_us, 3) + " = " + num(hs.busy_us, 3) + " + " + num(hs.tax_us, 3) + " µs" : "") +
              (hs && hs.warmup ? " · warmup includes context/PDI setup" : "") +
              "</div>";
          }
          if (suspect) {
            out += '<div style="margin-top:7px;padding-top:7px;border-top:1px solid #f0d2d2;color:#c84646;font-size:11.5px;max-width:300px">' +
              (iv.id && iv.id.indexOf("g") === 0 ? "Host gap — host work between dispatches, not device time." : "Dropped marker — width is not kernel time.") +
              " 该区间不是有效内核时间。</div>";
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
      series: [highlightSeries, {
        type: "custom",
        name: cfg.seriesName || "trace windows",
        renderItem: function (params, api) {
          var track = api.value(0);
          var start = api.coord([api.value(1), track]);
          var end = api.coord([api.value(2), track]);
          if (!start || !end) return;
          var band = params.coordSys.height / trackCount;
          var height = Math.max(9, Math.min(28, band * 0.52));
          var rect = echarts.graphic.clipRectByRect(
            { x: Math.min(start[0], end[0]), y: start[1] - height / 2, width: Math.max(1.6, Math.abs(end[0] - start[0])), height: height },
            { x: params.coordSys.x, y: params.coordSys.y, width: params.coordSys.width, height: params.coordSys.height }
          );
          if (!rect) return;
          var item = params.dataIndex != null ? items[params.dataIndex] : null;
          var suspect = !!(item && item.interval.category === "suspect");
          var fill = (item && data.palette && data.palette[item.interval.category]) || (suspect ? COLORS.red : COLORS.blue);
          return {
            type: "rect",
            shape: rect,
            style: {
              fill: fill,
              stroke: suspect ? COLORS.redDark : (item && data.palette && data.palette[item.interval.category]) || COLORS.blueDark,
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

    var wrapped = {
      baseOption: option,
      media: [{
        query: { maxWidth: 600 },
        option: {
          grid: { left: 128, right: 14 },
          yAxis: { axisLabel: { width: 106, fontSize: 10.5 } }
        }
      }]
    };

    var chart = mountECharts(cfg.chartId, wrapped, cfg.chartId);
    state[base + "Chart"] = chart;
    if (cfg.stats === "host") renderHostStats(initialDispatch);

    var reset = $(cfg.resetId);
    if (reset) {
      reset.addEventListener("click", function () {
        chart.dispatchAction({ type: "dataZoom", start: 0, end: 100 });
        setText(cfg.stateId, "All dispatches · active " + (state.activeDispatch == null ? "—" : state.activeDispatch));
      });
    }

    X.onActiveDispatch(function (dispatch, opts) {
      var current = state[base + "Chart"];
      var range = state[base + "Dispatch"][dispatch];
      if (!current || !range) return;
      var d0 = state[base + "Domain"][0];
      var d1 = state[base + "Domain"][1];
      var total = d1 - d0;
      if (opts.zoom !== false && total) {
        current.dispatchAction({
          type: "dataZoom",
          start: Math.max(0, 100 * (range.min - d0) / total - 0.4),
          end: Math.min(100, 100 * (range.max - d0) / total + 0.4)
        });
      }
      current.setOption({ series: [{ id: "dispatch-highlight", data: [{ value: [range.trackIndex] }] }] });
      setText(cfg.stateId, "Active dispatch " + dispatch + " · " +
        spanText(range.min, rawUnit) + "–" + spanText(range.max, rawUnit));
      if (cfg.stats === "host") renderHostStats(dispatch);
    });

    noteBlock(cfg.notesId, data, cfg.extraNotes || []);
  }

  function renderTimeline(data) {
    drawTimeline(data, {
      stateBase: "timeline",
      prefix: "timeline",
      chartId: "chart-timeline",
      stats: "trace",
      resetId: "timeline-reset",
      stateId: "timeline-dispatch-state",
      notesId: "timeline-notes",
      seriesName: "trace windows"
    });
  }

  function renderHost(data) {
    drawTimeline(data, {
      stateBase: "host",
      prefix: "host",
      chartId: "chart-host",
      stats: "host",
      resetId: "host-reset",
      stateId: "host-state",
      notesId: "host-notes",
      statsId: "host-stats",
      warmupId: "host-warmup",
      calloutId: "host-callout",
      seriesName: "host vs device"
    });
  }

  function renderModelHost(data) {
    drawTimeline(data, {
      stateBase: "modelHost",
      prefix: "model-host",
      chartId: "chart-model-host",
      stats: "host",
      resetId: "model-host-reset",
      stateId: "model-host-state",
      notesId: "model-host-notes",
      statsId: "model-host-stats",
      warmupId: "model-host-warmup",
      calloutId: "model-host-callout",
      seriesName: "model host vs device"
    });
  }

  X.register("timeline", renderTimeline);
  X.registerDataset("trace_1core_host", renderHost);
  X.registerDataset("model_trace_host", renderModelHost);
})(window.XDNA_APP);
