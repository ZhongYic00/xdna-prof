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
    var tileNotes = $("model-trace-tiles-notes");
    if (tileNotes) {
      tileNotes.innerHTML = "<strong>Export notes:</strong><ul>" +
        "<li>A window is one <code>_tile</code> kernel call (~1k cycles), not a synthetic duration.</li>" +
        "<li>With <code>ARTLITE_PROFILE_COUNT_WINDOWS=1</code> the dispatch split is exact (<code>dispatch_source=meta_windows_total</code>); without it the split is approximate and the report warns <code>W_DISPATCH_GUESS</code>.</li>" +
        "<li>2 tiles × 28,578 windows = 57,156 windows; clean 28,577 per tile after suspect-pair exclusion.</li>" +
        "</ul>";
    }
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
  function renderKernels(data) {
    var p = data.payload;
    var columns = p.columns || [];
    var rows = p.rows || [];
    applyHead("kernel", data);
    var head = $("kernel-table-head");
    var body = $("kernel-table-body");
    if (!head || !body) throw new Error("kernel table containers missing");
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
    var stats = $("kernel-stats");
    if (stats) {
      stats.innerHTML =
        statCard(num(p.windows_total, 0), "Total windows", "4 dispatches") +
        statCard(num(p.dispatches, 0), "Dispatches", "d2–d5") +
        statCard(num(p.median_window_cycles, 0) + " cycles", "Median window", "per-dispatch medians") +
        statCard("2", "Tiles", "4,0 and 4,1");
    }
    setText("kernel-state", num(p.windows_total, 0) + " windows · " + num(p.dispatches, 0) + " dispatches");
    setText("kernel-subtitle", "win=tile · exact dispatch split · " + num(p.windows_total, 0) + " windows");
    var notes = $("kernel-notes");
    if (notes) {
      notes.innerHTML = "<strong>Export notes:</strong><ul>" +
        "<li>With <code>ARTLITE_PROFILE_COUNT_WINDOWS=1</code> each row is a real dispatch (<code>dispatch_source=meta_windows_total</code>).</li>" +
        "<li>Without that switch the split is approximate and the report warns <code>W_DISPATCH_GUESS</code>.</li>" +
        "<li>A window is one <code>_tile</code> kernel call (~1k cycles); the row groups windows per dispatch.</li>" +
        "<li>Separate trace run from the 57,156-window tile table: this report has 25,224 windows over 4 dispatches.</li>" +
        "</ul>";
    }
  }

  function renderDispatchPanorama(data) {
    var p = data.payload;
    var columns = p.columns || [];
    var rows = p.rows || [];
    var summary = p.summary || {};
    applyHead("dispatch-panorama", data);
    var head = $("dispatch-panorama-table-head");
    var body = $("dispatch-panorama-table-body");
    if (!head || !body) throw new Error("dispatch panorama table containers missing");
    head.innerHTML = "<tr>" + columns.map(function (col) {
      var unit = col.unit === "us" ? "µs" : (col.unit === "%" ? "" : col.unit);
      return "<th>" + esc(String(col.label).toUpperCase()) +
        (unit ? ' <span style="font-weight:400;color:#94a3b8">(' + esc(unit) + ")</span>" : "") + "</th>";
    }).join("") + "</tr>";
    body.innerHTML = rows.map(function (row) {
      return '<tr class="model-tile-row">' + columns.map(function (col) {
        var numeric = col.type === "int" || col.type === "float";
        var text = formatTableCell(row[col.key], col);
        if (col.key === "dispatch" && row.warmup) text += ' <span class="warmup-badge">warmup</span>';
        return "<td" + (numeric ? ' class="num"' : "") + ">" + text + "</td>";
      }).join("") + "</tr>";
    }).join("");
    var stats = $("dispatch-panorama-stats");
    if (stats) {
      stats.innerHTML =
        statCard(num(summary.median_wall_us / 1000, 2) + " ms", "Median wall", "per dispatch") +
        statCard(num(summary.median_tax_us, 0) + " µs", "Median host tax", "same run") +
        statCard(percent(summary.median_tax_us / summary.median_wall_us, 1), "Tax % of wall", "median") +
        statCard(num(summary.median_windows, 0), "Median windows", "per dispatch");
    }
    setText("dispatch-panorama-state", num(summary.dispatches, 0) + " dispatches · median wall " +
      num(summary.median_wall_us / 1000, 2) + " ms");
    setText("dispatch-panorama-subtitle", "0.6B decode · exact dispatch split · windows per dispatch");
    var notes = $("dispatch-panorama-notes");
    if (notes) {
      notes.innerHTML = "<strong>Export notes:</strong><ul>" +
        "<li>Wall and tax come from the trace report's own <code>host</code> spans; windows are from the same run.</li>" +
        "<li>Warmup rows are marked in the dispatch column when present.</li>" +
        "<li>Exact dispatch split (<code>ARTLITE_PROFILE_COUNT_WINDOWS=1</code>, <code>dispatch_source=meta_windows_total</code>).</li>" +
        "</ul>";
    }
  }

  X.registerDataset("gelu_traffic", renderTraffic);
  X.registerDataset("model_trace_kernels", renderKernels);
  function renderTrafficSplit(data) {
    var p = data.payload;
    var columns = p.columns || [];
    var rows = p.rows || [];
    var summary = p.summary || {};
    setText("traffic-split-title", "Per-stream split");
    setText("traffic-split-subtitle", "measured / calibrated source per stream");
    var head = $("traffic-split-table-head");
    var body = $("traffic-split-table-body");
    if (!head || !body) throw new Error("traffic split table containers missing");
    head.innerHTML = "<tr>" + columns.map(function (col) {
      var unit = col.unit === "us" ? "µs" : col.unit;
      return "<th>" + esc(String(col.label).toUpperCase()) +
        (unit ? ' <span style="font-weight:400;color:#94a3b8">(' + esc(unit) + ")</span>" : "") + "</th>";
    }).join("") + "</tr>";
    body.innerHTML = rows.map(function (row) {
      return '<tr class="model-tile-row">' + columns.map(function (col) {
        var numeric = col.type === "int" || col.type === "float";
        var text = col.key === "amplification" && row[col.key] != null
          ? num(row[col.key], 4) + "×"
          : formatTableCell(row[col.key], col);
        return "<td" + (numeric ? ' class="num"' : "") + ">" + text + "</td>";
      }).join("") + "</tr>";
    }).join("");
    var stats = $("traffic-split-stats");
    if (stats) {
      // (derived from the raw stream rows the export carries: a re-measure updates the cards)
      var raw = p.streams || rows;
      var a = raw.filter(function (r) { return r.stream === "A"; })[0] || {};
      var d = raw.filter(function (r) { return r.stream === "D"; })[0] || {};
      var byteLess = raw.filter(function (r) { return r.bytes_median == null; }).length;
      stats.innerHTML =
        statCard(a.amplification != null ? num(a.amplification, 4) + "×" : "—", "A amplification",
                 a.bytes_median != null
                   ? num(a.bytes_median / 1e6, 1) + " MB moved / " + num((a.necessary || 0) / 1e6, 1) + " MB necessary"
                   : "no byte figure") +
        statCard(d.bytes_median != null ? num(d.bytes_median, 0) + " B" : "—", "D per token",
                 d.bytes_median != null ? "KV cache: objects × object size" : "no byte figure") +
        statCard(byteLess + " / " + raw.length, "Byte-less streams",
                 raw.filter(function (r) { return r.bytes_median == null; })
                   .map(function (r) { return r.stream; }).join(", ") || "none") +
        statCard(num(summary.measured_bytes, 0) + " B", "Measured bytes", "S2MM object counters");
    }
    var notes = $("traffic-split-notes");
    if (notes) {
      notes.innerHTML = "<strong>Export notes:</strong><ul>" +
        "<li>MM2S (DDR→array) counts descriptor <i>tasks</i>; S2MM (array→DDR) counts <i>objects</i>, so only S2MM rows are byte-accurate from the counter itself.</li>" +
        "<li>A's bytes come from the memtile counters (per-object ring), not from the shim counter.</li>" +
        "<li>X has no byte figure: a controlled run shows the MM2S counter does not scale with data (same 1,144 events at a 63-token prompt and at 512-token KV depth), and the memtile cannot split A from X because its two S2MM channels report one mirrored count.</li>" +
        "<li>0.6B numbers; Qwen3.5-9B measures A = 4,597,608,960 B → 1.0001×.</li>" +
        "</ul>";
    }
  }

  X.registerDataset("model_dispatch", renderDispatchPanorama);
  X.registerDataset("traffic_split", renderTrafficSplit);
  X.registerDataset("model_trace_tiles", renderModelTiles);

})(window.XDNA_APP);
