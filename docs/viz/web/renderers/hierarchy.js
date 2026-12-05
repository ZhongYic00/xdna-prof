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
  function hierarchyClassKey(id) {
    if (/windows/.test(id)) return "windows";
    if (/dma/.test(id)) return "dma";
    if (/vector/.test(id)) return "vector";
    if (/mem_stall/.test(id)) return "mem";
    if (/lock_stall/.test(id)) return "lock";
    return "group";
  }

  function hierarchyColor(key) {
    return {
      windows: COLORS.blue,
      dma: COLORS.green,
      vector: COLORS.amber,
      mem: COLORS.red,
      lock: COLORS.purple,
      group: COLORS.slate
    }[key] || COLORS.slate;
  }

  function hierarchyVisibleRows() {
    var byId = {};
    state.hierarchyTracks.forEach(function (t) { byId[t.id] = t; });
    return state.hierarchyTracks.filter(function (t) {
      var parent = t.parent;
      while (parent) {
        if (state.hierarchyCollapsed[parent]) return false;
        var p = byId[parent];
        parent = p ? p.parent : null;
      }
      return true;
    });
  }

  function hierarchyLabel(t) {
    var pad = new Array(t.depth + 1).join("\u00a0\u00a0\u00a0\u00a0");
    if (t.role === "group") return pad + (state.hierarchyCollapsed[t.id] ? "▶ " : "▼ ") + t.label;
    return pad + "· " + t.label;
  }

  /* Display-only coalescing: gaps <= 4 ns are sub-pixel at full span (~12 ns/px).
   * This keeps the tree fast; exact intervals stay in the latency/activity view. */
  function coalesceIntervals(intervals, gapNs) {
    var sorted = intervals.slice().sort(function (a, b) { return a.start - b.start; });
    var out = [];
    for (var i = 0; i < sorted.length; i += 1) {
      var iv = sorted[i];
      var last = out.length ? out[out.length - 1] : null;
      if (last && iv.start - last.end <= gapNs) {
        last.end = Math.max(last.end, iv.end);
        last.value = (last.value || 0) + (iv.value || 0);
        last.count += 1;
        if (iv.category === "suspect") last.category = "suspect";
      } else {
        out.push({
          start: iv.start,
          end: iv.end,
          label: iv.label,
          category: iv.category,
          value: iv.value,
          count: 1
        });
      }
    }
    return out;
  }

  function buildHierarchyOption() {
    var visible = hierarchyVisibleRows();
    state.hierarchyVisible = visible;
    var factor = state.hierarchyFactor;
    var domain = state.hierarchyDomain;
    var trackCount = Math.max(1, visible.length);
    var items = [];
    visible.forEach(function (t, ti) {
      coalesceIntervals(t.intervals, 4).forEach(function (iv) {
        items.push({
          value: [ti, iv.start / factor, iv.end / factor],
          interval: iv,
          track: t
        });
      });
    });
    var height = Math.max(280, visible.length * 42 + 86);
    var rich = {
      g: { color: COLORS.ink, fontWeight: 650, fontSize: 11.5 },
      windows: { color: "#245699", fontSize: 11 },
      dma: { color: "#2f7d49", fontSize: 11 },
      vector: { color: "#b56c13", fontSize: 11 },
      mem: { color: "#a83636", fontSize: 11 },
      lock: { color: "#6b46a0", fontSize: 11 }
    };

    var option = {
      animation: false,
      grid: { left: 216, right: 28, top: 18, bottom: 72, containLabel: false },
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
          var suspect = iv.category === "suspect";
          var row = function (k, v) {
            return '<tr><td style="color:#64748b;padding:2px 12px 2px 0">' + k +
              '</td><td style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px">' + v + "</td></tr>";
          };
          return '<div style="min-width:245px"><div style="font-weight:650;margin-bottom:1px">' +
            esc(item.track.label) + " · " + esc(iv.label || "") + "</div>" +
            '<div style="font-family:ui-monospace,Menlo,Consolas,monospace;font-size:11px;color:#64748b;margin-bottom:6px">category ' +
            esc(iv.category || "—") + "</div>" +
            '<table style="border-collapse:collapse;font-size:12px;line-height:1.5">' +
            row("start", nsBoth(iv.start)) +
            row("end", nsBoth(iv.end)) +
            row("duration", nsBoth(iv.end - iv.start)) +
            row("cycles", cycles(iv.value)) +
            "</table>" +
            (iv.count > 1 ? '<div style="margin-top:4px;color:#64748b;font-size:11px">coalesced from ' + iv.count + ' intervals (gaps ≤4 ns)</div>' : "") +
            (suspect ? '<div style="margin-top:5px;color:#c84646;font-size:11px">suspect: dropped marker, width is not kernel time</div>' : "") +
            "</div>";
        }
      },
      xAxis: {
        type: "value",
        min: domain[0] / factor,
        max: domain[1] / factor,
        name: (state.hierarchyData.payload.x_label || "time (ns)").replace(/\(ns\)/, "(" + (factor === 1e6 ? "ms" : "µs") + ")"),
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
        splitLine: { show: true, lineStyle: { color: "#eef2f7" } }
      },
      yAxis: {
        type: "category",
        data: visible.map(function (t) { return t.id; }),
        inverse: true,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          fontSize: 11.5,
          lineHeight: 15,
          width: 200,
          overflow: "truncate",
          rich: rich,
          formatter: function (value, index) {
            var t = visible[index];
            if (!t) return value;
            var pad = new Array(t.depth + 1).join("\u00a0\u00a0\u00a0\u00a0");
            if (t.role === "group") {
              return "{g|" + pad + (state.hierarchyCollapsed[t.id] ? "▶ " : "▼ ") + t.label + "}";
            }
            return "{" + hierarchyClassKey(t.id) + "|" + pad + "· " + t.label + "}";
          }
        },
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
        name: "hierarchy activity",
        renderItem: function (params, api) {
          var track = api.value(0);
          var start = api.coord([api.value(1), track]);
          var end = api.coord([api.value(2), track]);
          if (!start || !end) return;
          var band = params.coordSys.height / trackCount;
          var height = Math.max(7, Math.min(22, band * 0.52));
          var rect = echarts.graphic.clipRectByRect(
            { x: Math.min(start[0], end[0]), y: start[1] - height / 2, width: Math.max(0.8, Math.abs(end[0] - start[0])), height: height },
            { x: params.coordSys.x, y: params.coordSys.y, width: params.coordSys.width, height: params.coordSys.height }
          );
          if (!rect) return;
          var item = items[params.dataIndex];
          var key = item ? hierarchyClassKey(item.track.id) : "group";
          var color = hierarchyColor(key);
          var suspect = item && item.interval.category === "suspect";
          return {
            type: "rect",
            shape: rect,
            style: {
              fill: color,
              stroke: suspect ? "#7a2626" : color,
              lineWidth: suspect ? 1 : 0.5,
              lineDash: suspect ? [3, 2] : null,
              opacity: 0.9
            },
            emphasis: { style: { fill: color, stroke: COLORS.ink, lineWidth: 1.2, opacity: 1 } }
          };
        },
        encode: { x: [1, 2], y: 0 },
        data: items,
        clip: true
      }]
    };
    var responsiveOption = {
      baseOption: option,
      media: [{
        query: { maxWidth: 600 },
        option: {
          grid: { left: 112, right: 12 },
          yAxis: { axisLabel: { width: 100, fontSize: 10, lineHeight: 13 } }
        }
      }]
    };
    return { option: responsiveOption, height: height, visible: visible, items: items };
  }

  function updateHierarchyToolbar() {
    var toolbar = $("hierarchy-toggles");
    if (!toolbar) return;
    Array.prototype.forEach.call(toolbar.querySelectorAll("[data-group-id]"), function (btn) {
      var id = btn.getAttribute("data-group-id");
      var collapsed = !!state.hierarchyCollapsed[id];
      btn.classList.toggle("is-collapsed", collapsed);
      btn.setAttribute("aria-expanded", collapsed ? "false" : "true");
      btn.innerHTML = '<span class="arrow">' + (collapsed ? "▶" : "▼") + "</span>" +
        esc(btn.getAttribute("data-label"));
    });
    setText("hierarchy-state", state.hierarchyVisible.length + " of " + state.hierarchyTracks.length +
      " rows visible · " + (Object.keys(state.hierarchyCollapsed).length ? "collapsed groups: " + Object.keys(state.hierarchyCollapsed).length : "all expanded"));
    state.hierarchy = window.XDNA_VIZ_HIERARCHY = {
      total: state.hierarchyTracks.length,
      visible: state.hierarchyVisible.length,
      collapsed: Object.keys(state.hierarchyCollapsed).slice(),
      drawnIntervals: state.hierarchyVisible.reduce(function (acc, t) { return acc + coalesceIntervals(t.intervals, 4).length; }, 0)
    };
  }

  function refreshHierarchy() {
    if (!state.hierarchyChart) return;
    var node = $("chart-hierarchy");
    var built = buildHierarchyOption();
    if (node) node.style.height = built.height + "px";
    state.hierarchyChart.setOption(built.option, true);
    state.hierarchyChart.resize();
    updateHierarchyToolbar();
  }

  function toggleHierarchyGroup(id) {
    if (!id) return;
    if (state.hierarchyCollapsed[id]) delete state.hierarchyCollapsed[id];
    else state.hierarchyCollapsed[id] = true;
    refreshHierarchy();
  }

  function renderHierarchy(data) {
    var p = data.payload;
    state.hierarchyData = data;
    state.hierarchyTracks = p.tracks || [];
    state.hierarchyCollapsed = {};
    var domain = p.x_domain;
    if (!Array.isArray(domain) || domain.length !== 2) {
      domain = [0, 0];
      state.hierarchyTracks.forEach(function (t) {
        t.intervals.forEach(function (iv) {
          domain[0] = Math.min(domain[0], iv.start);
          domain[1] = Math.max(domain[1], iv.end);
        });
      });
    }
    state.hierarchyDomain = domain;
    state.hierarchyFactor = timeUnit(domain[1] - domain[0]).factor;

    setText("hierarchy-title", data.title || "Hierarchical activity");
    var groups = state.hierarchyTracks.filter(function (t) { return t.role === "group"; });
    var rows = state.hierarchyTracks.filter(function (t) { return t.role === "row"; });
    var intervals = state.hierarchyTracks.reduce(function (acc, t) { return acc + t.intervals.length; }, 0);
    var coalesced = state.hierarchyTracks.reduce(function (acc, t) { return acc + coalesceIntervals(t.intervals, 4).length; }, 0);
    var stats = $("hierarchy-stats");
    if (stats) {
      stats.innerHTML =
        statCard(String(groups.length), "Groups", "dispatch + tile rows") +
        statCard(String(rows.length), "Class rows", "dma / vector / stalls") +
        statCard(numCompact(intervals), "Intervals", numCompact(coalesced) + " drawn (≤4 ns gaps merged)") +
        statCard(humanNs(domain[1] - domain[0]), "Span", "x domain, ns → µs");
    }

    var toolbar = $("hierarchy-toggles");
    if (toolbar) {
      var groupsById = {};
      groups.forEach(function (g) { groupsById[g.id] = g; });
      toolbar.innerHTML = groups.map(function (g) {
        var display = g.label;
        if (g.parent && groupsById[g.parent]) display = groupsById[g.parent].label + " › " + g.label;
        return '<button class="tree-toggle" type="button" data-group-id="' + esc(g.id) +
          '" data-label="' + esc(display) + '" aria-expanded="true" style="margin-left:' +
          (g.depth * 18) + 'px"><span class="arrow">▼</span>' + esc(display) + "</button>";
      }).join("");
      toolbar.addEventListener("click", function (event) {
        var btn = event.target && event.target.closest ? event.target.closest("[data-group-id]") : null;
        if (btn) toggleHierarchyGroup(btn.getAttribute("data-group-id"));
      });
    }

    var node = $("chart-hierarchy");
    var built = buildHierarchyOption();
    if (node) node.style.height = built.height + "px";
    state.hierarchyChart = mountECharts("chart-hierarchy", built.option);
    updateHierarchyToolbar();

    var expand = $("hierarchy-expand");
    if (expand) {
      expand.addEventListener("click", function () {
        state.hierarchyCollapsed = {};
        refreshHierarchy();
      });
    }
    var collapse = $("hierarchy-collapse");
    if (collapse) {
      collapse.addEventListener("click", function () {
        groups.forEach(function (g) { state.hierarchyCollapsed[g.id] = true; });
        refreshHierarchy();
      });
    }

    noteBlock("hierarchy-notes", data, [
      "Group rows intentionally carry no bars; only class rows have intervals. · 组行没有区间条。",
      "Tree rows coalesce sub-pixel gaps (≤4 ns) for rendering; exact intervals remain in the latency/activity timeline. · 树视图合并 ≤4ns 的亚像素间隙，精确区间见延迟章节。"
    ]);
  }

  /* ---------------------------------------------------------------- launches */

  X.registerDataset("trace_1core_hierarchy", renderHierarchy);
  X.registerAction("toggleHierarchyGroup", toggleHierarchyGroup);

})(window.XDNA_APP);
