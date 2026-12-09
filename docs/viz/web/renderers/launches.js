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
  function formatTableCell(value, col) {
    if (value == null) return "—";
    if (!isNum(value)) return esc(value);
    var unit = col.unit === "us" ? "µs" : col.unit;
    if (col.unit === "%") return num(value, 2) + "%";
    if (col.unit === "us") return num(value, 3) + " " + unit;
    if (col.type === "int") return num(value, 0) + (unit ? " " + unit : "");
    return numCompact(value) + (unit ? " " + unit : "");
  }

  function renderLaunches(data) {
    var p = data.payload;
    var columns = p.columns || [];
    var rows = p.rows || [];
    applyHead("launches", data);
    var head = $("launch-head");
    var body = $("launch-body");
    if (!head || !body) throw new Error("launch table containers missing");
    head.innerHTML = "<tr>" + columns.map(function (col) {
      var unit = col.unit === "us" ? "µs" : col.unit;
      return "<th>" + esc(String(col.label).toUpperCase()) + (unit ? ' <span style="font-weight:400;color:#94a3b8">(' + esc(unit) + ")</span>" : "") + "</th>";
    }).join("") + "</tr>";
    body.innerHTML = rows.map(function (row) {
      return '<tr class="launch-row" data-dispatch="' + esc(row.dispatch) +
        '" tabindex="0" role="button" aria-selected="false">' +
        columns.map(function (col) {
          var numeric = col.type === "int" || col.type === "float";
          return '<td' + (numeric ? ' class="num"' : "") + ">" + formatTableCell(row[col.key], col) + "</td>";
        }).join("") + "</tr>";
    }).join("");
    state.launchRows = Array.prototype.slice.call(body.querySelectorAll(".launch-row"));

    function activate(row) {
      if (!row) return;
      setActiveDispatch(Number(row.getAttribute("data-dispatch")));
    }
    body.addEventListener("click", function (event) {
      activate(event.target && event.target.closest ? event.target.closest(".launch-row") : null);
    });
    body.addEventListener("keydown", function (event) {
      if (event.key !== "Enter" && event.key !== " ") return;
      var row = event.target && event.target.closest ? event.target.closest(".launch-row") : null;
      if (!row) return;
      event.preventDefault();
      activate(row);
    });

    var first = rows[0] || {};
    var stats = $("launch-stats");
    if (stats) {
      stats.innerHTML =
        statCard(String(rows.length), "Dispatches", "launch rows") +
        statCard(num(first.span_us, 3) + " µs", "Span", "first dispatch") +
        statCard(String(first.windows == null ? "—" : first.windows), "Windows", "kernel windows") +
        statCard(numCompact(first.median_clean), "Median clean", "cycles");
    }
    setText("launches-subtitle", (data.subtitle || "dispatch table") + " · click a row to sync");
    noteBlock("launches-notes", data, [
      "Clicking a row selects the dispatch for the timeline zoom and the metric-lanes panel. "
    ]);
  }

  /* ------------------------------------------------------------------- lanes */

  var LANE_SERIES = [
    { key: "windows", name: "windows", color: COLORS.blue, fill: "rgba(52,112,200,.12)" },
    { key: "dma", name: "DMA", color: COLORS.green, fill: "rgba(60,150,90,.10)" },
    { key: "vector", name: "vector", color: COLORS.amber, fill: "rgba(230,140,40,.10)" },
    { key: "mem_stall", name: "mem stall", color: COLORS.red, fill: "rgba(200,70,70,.10)" },
    { key: "lock_stall", name: "lock stall", color: COLORS.purple, fill: "rgba(130,90,180,.10)" }
  ];

  function renderModelTiles(data) {
    var p = data.payload;
    var columns = p.columns || [];
    var rows = p.rows || [];
    applyHead("model-trace-tiles", data);
    var head = $("model-trace-table-head");
    var body = $("model-trace-table-body");
    if (!head || !body) throw new Error("model trace table containers missing");
    head.innerHTML = "<tr>" + columns.map(function (col) {
      var unit = col.unit === "us" ? "µs" : col.unit;
      return "<th>" + esc(String(col.label).toUpperCase()) +
        (unit ? ' <span style="font-weight:400;color:#94a3b8">(' + esc(unit) + ")</span>" : "") + "</th>";
    }).join("") + "</tr>";
    body.innerHTML = rows.map(function (row) {
      return '<tr class="model-tile-row">' + columns.map(function (col) {
        var numeric = col.type === "int" || col.type === "float";
        return "<td" + (numeric ? ' class="num"' : "") + ">" + formatTableCell(row[col.key], col) + "</td>";
      }).join("") + "</tr>";
    }).join("");
    setText("model-trace-tiles-subtitle", (data.subtitle || "trace tiles") + " · event-window slice");
    noteBlock("model-trace-tiles-notes", data, [
      "2 tiles × 28,578 windows = 57,156 windows; clean 28,577 per tile after suspect-pair exclusion."
    ]);
  }

  function renderTraffic(data) {
    var p = data.payload;
    var columns = p.columns || [];
    var rows = p.rows || [];
    applyHead("traffic", data);
    var head = $("traffic-table-head");
    var body = $("traffic-table-body");
    if (!head || !body) throw new Error("traffic table containers missing");
    head.innerHTML = "<tr>" + columns.map(function (col) {
      var unit = col.unit === "us" ? "µs" : col.unit;
      return "<th>" + esc(String(col.label).toUpperCase()) +
        (unit ? ' <span style="font-weight:400;color:#94a3b8">(' + esc(unit) + ")</span>" : "") + "</th>";
    }).join("") + "</tr>";
    body.innerHTML = rows.map(function (row) {
      return '<tr class="model-tile-row">' + columns.map(function (col) {
        var numeric = col.type === "int" || col.type === "float";
        return "<td" + (numeric ? ' class="num"' : "") + ">" + formatTableCell(row[col.key], col) + "</td>";
      }).join("") + "</tr>";
    }).join("");
    var stats = $("traffic-stats");
    if (stats) {
      stats.innerHTML =
        statCard(num(p.amplification, 2) + "×", "Amplification", "bytes moved ÷ bytes asked") +
        statCard(num(p.total_moved_bytes, 0) + " B", "Moved", "across the shim") +
        statCard(num(p.design_bytes_per_dispatch, 0) + " B", "Design asked", "per dispatch") +
        statCard("2", "Channels", "S2MM_0 + MM2S_0");
    }
    setText("traffic-subtitle", "2 channels · 131,072 bytes moved · amplification 1.00×");
    noteBlock("traffic-notes", data, [
      "Amplification = bytes moved ÷ bytes the design asked for; 1.0 means every byte that crossed the shim was needed.",
      "Measured on the GELU fixture."
    ]);
  }

  X.registerDataset("trace_1core_launches", renderLaunches);
  X.registerDataset("gelu_traffic", renderTraffic);
  X.registerDataset("model_trace_tiles", renderModelTiles);

})(window.XDNA_APP);
