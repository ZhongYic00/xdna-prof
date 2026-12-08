/* XDNA viz core: shared state, utilities, registry and dispatch bus.
 * Loaded after data.js and before renderers/app.js. Classic script, file:// safe.
 */
(function (global) {
  "use strict";

  var VIZ = window.XDNA_VIZ || {};
  var BUILD = window.XDNA_VIZ_BUILD || {};
  var EXPECTED_DATASETS = 25;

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

  var errors = [];

  var state = {
    charts: [],
    chartCount: 0,
    namedCharts: {},
    flameChart: null,
    timelineChart: null,
    timelineDomain: null,
    timelineFactor: 1e3,
    timelineDispatch: {},
    hierarchyChart: null,
    hierarchyTracks: [],
    hierarchyVisible: [],
    hierarchyCollapsed: {},
    hierarchyDomain: null,
    hierarchyFactor: 1e3,
    hierarchyData: null,
    hierarchy: null,
    lanesChart: null,
    lanesData: null,
    lanesPanels: [],
    lanesSeries: 0,
    hostChart: null,
    hostDomain: null,
    hostDispatch: {},
    hostFactor: 1,
    bandwidthChart: null,
    streamChart: null,
    modelHostChart: null,
    cfgChart: null,
    bandwidthData: null,
    bandwidthPanels: [],
    bandwidthSeries: 0,
    activeDispatch: null,
    launchRows: [],
    diagnostics: { info: 0, warn: 0, error: 0 },
    activeHooks: [],
    actions: {},
    byKind: {},
    byDataset: {}
  };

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

  function percent(value, digits) {
    return isNum(value) ? num(value * 100, digits == null ? 1 : digits) + "%" : "—";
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

  /* ------------------------------------------------------------- registry */

  function register(kind, fn) {
    if (typeof fn !== "function") throw new Error("renderer for kind " + kind + " is not a function");
    state.byKind[kind] = fn;
  }

  function registerDataset(key, fn) {
    if (typeof fn !== "function") throw new Error("renderer for dataset " + key + " is not a function");
    state.byDataset[key] = fn;
  }

  function registerAction(name, fn) {
    state.actions[name] = fn;
  }

  function renderKey(key) {
    var data = VIZ[key];
    if (!data) throw new Error("missing dataset " + key + " (run build.py)");
    var fn = state.byDataset[key] || state.byKind[data.kind];
    if (!fn) throw new Error("no renderer registered for kind " + data.kind + " (dataset " + key + ")");
    fn(data, { key: key });
  }

  /* --------------------------------------------------------- chart helpers */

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

  function countChart() {
    state.chartCount += 1;
  }

  function mountECharts(target, option, name) {
    var node = typeof target === "string" ? $(target) : target;
    if (!node) throw new Error("chart container not found: " + target);
    var chart = window.echarts.init(node, null, { renderer: "canvas" });
    chart.setOption(option);
    observeResize(node, function () { chart.resize(); });
    state.charts.push(chart);
    countChart();
    if (name) state.namedCharts[name] = chart;
    return chart;
  }

  /* ------------------------------------------------------- dispatch bus */

  function setActiveDispatch(value, options) {
    var dispatch = Number(value);
    if (!isFinite(dispatch)) return;
    state.activeDispatch = dispatch;
    window.XDNA_VIZ_ACTIVE_DISPATCH = dispatch;

    state.launchRows.forEach(function (row) {
      var selected = Number(row.getAttribute("data-dispatch")) === dispatch;
      row.classList.toggle("is-selected", selected);
      row.setAttribute("aria-selected", selected ? "true" : "false");
    });
    Array.prototype.forEach.call(document.querySelectorAll(".dispatch-tab"), function (btn) {
      var selected = Number(btn.getAttribute("data-dispatch")) === dispatch;
      btn.classList.toggle("is-active", selected);
      btn.setAttribute("aria-pressed", selected ? "true" : "false");
    });

    var launchState = $("launch-state");
    if (launchState) launchState.textContent = "Active dispatch " + dispatch;

    state.activeHooks.forEach(function (fn) {
      try {
        fn(dispatch, options || {});
      } catch (err) {
        reportError("active-dispatch", err);
      }
    });

    if (window.XDNA_VIZ_STATUS) window.XDNA_VIZ_STATUS.activeDispatch = dispatch;
  }

  function onActiveDispatch(fn) {
    if (typeof fn === "function") state.activeHooks.push(fn);
  }

  var APP = {
    VIZ: VIZ,
    BUILD: BUILD,
    EXPECTED_DATASETS: EXPECTED_DATASETS,
    COLORS: COLORS,
    FALLBACK_SERIES: FALLBACK_SERIES,
    state: state,
    errors: errors,
    $: $,
    esc: esc,
    isNum: isNum,
    num: num,
    numCompact: numCompact,
    axisNum: axisNum,
    humanNs: humanNs,
    nsBoth: nsBoth,
    valueWithNs: valueWithNs,
    cycles: cycles,
    median: median,
    timeUnit: timeUnit,
    percent: percent,
    setText: setText,
    statCard: statCard,
    noteBlock: noteBlock,
    reportError: reportError,
    renderSafe: renderSafe,
    requireDataset: requireDataset,
    seriesColor: seriesColor,
    applyHead: applyHead,
    register: register,
    registerDataset: registerDataset,
    registerAction: registerAction,
    renderKey: renderKey,
    observeResize: observeResize,
    countChart: countChart,
    mountECharts: mountECharts,
    setActiveDispatch: setActiveDispatch,
    onActiveDispatch: onActiveDispatch
  };

  global.XDNA_APP = APP;
})(window);
