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
  function fillDiagnostics(items, cfg) {
    var counts = { info: 0, warn: 0, error: 0 };
    items.forEach(function (item) {
      var sev = item.severity || "info";
      if (!(sev in counts)) sev = "info";
      counts[sev] += 1;
    });
    var badges = $(cfg.badgesId);
    if (badges) {
      var parts = [];
      if (counts.error) parts.push('<span class="diag-badge error">✕ ' + counts.error + " error" + (counts.error === 1 ? "" : "s") + "</span>");
      if (counts.warn) parts.push('<span class="diag-badge warn">⚠ ' + counts.warn + " warning" + (counts.warn === 1 ? "" : "s") + "</span>");
      if (counts.info) parts.push('<span class="diag-badge info">i ' + counts.info + " info</span>");
      if (!counts.error && !counts.warn) parts.push('<span class="diag-badge ok">✓ no warnings</span>');
      badges.innerHTML = parts.join("");
    }
    var list = $(cfg.listId);
    if (list) {
      list.innerHTML = items.map(function (item) {
        return '<li class="diag-item ' + esc(item.severity) + '">' +
          '<span class="sev">' + esc(item.severity.toUpperCase()) + "</span>" +
          '<div><div class="code">' + esc(item.code) + "</div>" +
          '<p class="detail">' + esc(item.detail) + "</p></div></li>";
      }).join("");
    }
    return counts;
  }

  function renderDiagnostics(data) {
    var items = (data.payload && data.payload.items) || [];
    var counts = fillDiagnostics(items, { badgesId: "diag-badges", listId: "diag-list" });
    state.diagnostics = counts;
    window.XDNA_VIZ_DIAGNOSTICS = counts;

    var box = $("diagnostics");
    if (box) box.hidden = items.length === 0;

    var chip = counts.error ? counts.error + " error" + (counts.error === 1 ? "" : "s")
      : counts.warn ? counts.warn + " warning" + (counts.warn === 1 ? "" : "s")
        : "clean";
    setText("chip-diagnostics", "diagnostics: " + chip);

    var list = $("diag-list");
    var toggle = $("diag-toggle");
    if (toggle && list) {
      list.hidden = false;
      toggle.setAttribute("aria-expanded", "true");
      toggle.innerHTML = 'Hide details <span>收起</span>';
      toggle.onclick = function () {
        var wasOpen = !list.hidden;
        list.hidden = wasOpen;
        toggle.setAttribute("aria-expanded", wasOpen ? "false" : "true");
        toggle.innerHTML = wasOpen ? 'Show details <span>展开</span>' : 'Hide details <span>收起</span>';
      };
    }
  }

  function renderModelDiagnostics(data) {
    var items = (data.payload && data.payload.items) || [];
    var counts = fillDiagnostics(items, {
      badgesId: "model-trace-diag-badges",
      listId: "model-trace-diag-list"
    });
    window.XDNA_VIZ_MODEL_DIAGNOSTICS = { counts: counts, items: items.length };
    setText("model-trace-diag-summary", items.length + " item(s) · " + counts.warn + " warning · " + counts.info + " info");
    noteBlock("model-trace-diag-notes", data, []);
  }

  /* --------------------------------------------------------------- hierarchy */

  X.registerDataset("trace_1core_diagnostics", renderDiagnostics);
  X.registerDataset("model_trace_diagnostics", renderModelDiagnostics);

})(window.XDNA_APP);
