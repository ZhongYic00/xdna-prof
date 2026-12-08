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
    var flameCounted = false;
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
      if (state.flameChart && typeof state.flameChart.destroy === "function") {
        try { state.flameChart.destroy(); } catch (e) { /* ignore */ }
      }
      host.innerHTML = "";
      state.flameChart = fg()
        .width(width)
        .cellHeight(48)
        .transitionDuration(0)
        .sort(false)
        .minFrameSize(1)
        .setColorMapper(colorFor)
        .tooltip(makeTooltip())
        .onClick(showDetails);
      window.d3.select(host).datum(data.payload.root).call(state.flameChart);
      if (!flameCounted) { X.countChart(); flameCounted = true; }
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
        if (state.flameChart && typeof state.flameChart.resetZoom === "function") state.flameChart.resetZoom();
      });
    }
    noteBlock("flame-notes", data, [
      "Width is time (ns), not CPU-style stack depth; click a frame to zoom into it."
    ]);
  }

  /* -------------------------------------------------------------------- bars */

  X.register("flame", renderFlame);

})(window.XDNA_APP);
