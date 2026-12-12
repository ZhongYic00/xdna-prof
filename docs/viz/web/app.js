/* XDNA dashboard bootstrap: data table, chrome/status, navigation, render loop.
 * Renderers live in renderers/*.js and register themselves into XDNA_APP.
 */
(function (X) {
  "use strict";

  var state = X.state;
  var VIZ = X.VIZ;
  var BUILD = X.BUILD;
  var EXPECTED_DATASETS = X.EXPECTED_DATASETS;
  var $ = X.$;
  var esc = X.esc;
  var numCompact = X.numCompact;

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
      case "diagnostics": {
        var counts = { info: 0, warn: 0, error: 0 };
        (p.items || []).forEach(function (i) { counts[i.severity || "info"] += 1; });
        return (p.items || []).length + " items · " + counts.warn + " warn · " + counts.error + " error";
      }
      case "table":
        return (p.columns || []).length + " columns · " + (p.rows || []).length + " rows";
      case "bundle_table": {
        var loops = p.loops || [];
        var bundles = loops.reduce(function (a, l) { return a + (l.bundles || []).length; }, 0);
        return loops.length + " loops · " + bundles + " bundles · " + (p.slot_order || []).length + " slots";
      }
      case "bundle_stream": {
        var functions = p.functions || [];
        return functions.length + " functions · " + p.total_bundles + " bundles · " +
          (p.slot_order || []).length + " slots";
      }
      case "lanes": {
        var panels = p.panels || [];
        var bins = panels.length ? (panels[0].x || []).length : 0;
        var nseries = panels.length ? Object.keys(panels[0].series || {}).length : 0;
        return panels.length + " panels · " + bins + " bins · " + nseries + " series";
      }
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
      acc[s.name.replace(/\.viz\.json$/, "").replace(/\.json$/, "")] = s;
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
    if (!X.errors.length) {
      banner.classList.remove("show");
      return;
    }
    list.innerHTML = X.errors.map(function (e) { return "<li>" + esc(e) + "</li>"; }).join("");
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
    X.setText("chip-datasets", datasetCount + "/" + EXPECTED_DATASETS + " datasets");
    if (BUILD.digest) {
      X.setText("chip-fingerprint", "data sha256 " + BUILD.digest.slice(0, 8) + "…");
      X.setText("footer-digest", "Data digest " + BUILD.digest.slice(0, 24) + "…");
    }
    var libs = [];
    if (window.echarts && window.echarts.version) libs.push("ECharts " + window.echarts.version);
    if (window.d3 && window.d3.version) libs.push("d3 " + window.d3.version);
    libs.push("d3-flame-graph 5.0.0");
    X.setText("chip-libs", libs.join(" · "));

    var diag = state.diagnostics;
    var diagText = diag.error ? diag.error + " error" + (diag.error === 1 ? "" : "s")
      : diag.warn ? diag.warn + " warning" + (diag.warn === 1 ? "" : "s")
        : "clean";
    X.setText("chip-diagnostics", "diagnostics: " + diagText);

    var canvases = document.querySelectorAll("canvas").length;
    var svgs = document.querySelectorAll("#chart-flame svg").length;
    var ok = X.errors.length === 0 && datasetCount === EXPECTED_DATASETS;
    setStatus(
      ok ? "ok" : (X.errors.length ? "bad" : "warn"),
      ok ? datasetCount + "/" + EXPECTED_DATASETS + " datasets loaded" : (X.errors.length ? "Charts reported " + X.errors.length + " error(s)" : "Dataset count mismatch"),
      datasetCount + "/" + EXPECTED_DATASETS + " datasets · " + state.chartCount + " charts · " + canvases + " canvas / " + svgs + " flame svg"
    );

    window.XDNA_VIZ_CHARTS = {
      echarts: state.charts.slice(),
      flame: state.flameChart,
      timeline: state.timelineChart,
      hierarchy: state.hierarchyChart,
      lanes: state.lanesChart,
      host: state.hostChart,
      modelHost: state.modelHostChart,
      bandwidth: state.bandwidthChart,
      stream: state.streamChart,
      cfg: state.cfgChart,
      named: state.namedCharts
    };
    window.XDNA_VIZ_ACTIONS = Object.assign({ setActiveDispatch: X.setActiveDispatch }, state.actions);

    window.XDNA_VIZ_STATUS = {
      ok: ok,
      datasets: datasetCount,
      expectedDatasets: EXPECTED_DATASETS,
      charts: state.chartCount,
      canvases: canvases,
      flameSvgs: svgs,
      errors: X.errors.slice(),
      activeDispatch: state.activeDispatch,
      lanesSeries: state.lanesSeries,
      bandwidthSeries: state.bandwidthSeries,
      stream: window.XDNA_VIZ_STREAM || null,
      diagnostics: diag,
      hierarchy: state.hierarchy,
      versions: libs,
      build: { digest: BUILD.digest || null, schema: BUILD.schema || null }
    };
  }

  var RENDER_KEYS = [
    "trace_1core_timeline",
    "trace_1core_hierarchy",
    "trace_1core_host",
    "model_trace_host",
    "trace_1core_diagnostics",
    "model_trace_tiles",
    "model_trace_diagnostics",
    "model_trace_kernels",
    "model_dispatch",
    "trace_1core_flame",
    "gelu_bundles",
    "model_bundles",
    "gelu_stream",
    "model_stream",
    "model_buffers",
    "gelu_traffic",
    "traffic_split_bars",
    "traffic_split",
    "trace_1core_launches",
    "trace_1core_lanes",
    "trace_1core_bandwidth",
    "sol",
    "roofline",
    "trace_1core_activity_timeline",
    "trace_1core_overlap",
    "bubble",
    "pmode",
    "vliw",
    "coverage",
    "readback",
    "trace_1core_histogram"
  ];

  var TAB_CONFIG = [
    {
      id: "overview", label: "Overview",
      sections: ["speed-of-light", "roofline", "bubble", "bars", "histogram"],
      keys: ["sol", "roofline", "bubble", "vliw", "coverage", "trace_1core_histogram"]
    },
    {
      id: "trace", label: "Trace (1-core)",
      sections: ["timeline", "hierarchy", "flame", "latency", "launches"],
      keys: ["trace_1core_timeline", "trace_1core_hierarchy", "trace_1core_flame",
        "trace_1core_activity_timeline", "trace_1core_overlap", "trace_1core_launches",
        "trace_1core_lanes"]
    },
    {
      id: "model-trace", label: "Model trace",
      sections: ["model-trace", "dispatch-panorama", "kernel-calls"],
      keys: ["model_trace_host", "model_trace_tiles", "model_trace_diagnostics", "model_trace_kernels", "model_dispatch"]
    },
    {
      id: "vliw", label: "VLIW",
      sections: ["bundles", "model-bundles", "stream"],
      keys: ["gelu_bundles", "model_bundles", "gelu_stream", "model_stream"]
    },
    {
      id: "streams", label: "Streams",
      sections: ["buffers", "traffic", "bank-conflicts"],
      keys: ["model_buffers", "gelu_traffic"]
    },
    {
      id: "traffic", label: "Traffic",
      sections: ["traffic-split"],
      keys: ["traffic_split_bars", "traffic_split"]
    },
    {
      id: "host-power", label: "Host & power",
      sections: ["host", "bandwidth", "line"],
      keys: ["trace_1core_host", "trace_1core_bandwidth", "pmode", "readback"]
    },
    {
      id: "data", label: "Data",
      sections: ["data"],
      keys: []
    }
  ];

  var tabById = {};
  TAB_CONFIG.forEach(function (tab) { tabById[tab.id] = tab; });
  var renderedKeys = {};
  var activeTab = null;

  function rendered(key) { return !!renderedKeys[key]; }

  function renderOnce(key) {
    if (renderedKeys[key]) return;
    try {
      X.renderKey(key);
      renderedKeys[key] = true;
    } catch (err) {
      X.reportError(key, err);
    }
  }

  function renderTab(tab) {
    if (!tab) return;
    tab.keys.forEach(renderOnce);
  }

  function resizeCharts() {
    state.charts.forEach(function (chart) {
      try { chart.resize(); } catch (err) { X.reportError("resize", err); }
    });
  }

  function tabFromUrl() {
    var hash = String(location.hash || "");
    var m = hash.match(/(?:^#|&)tab=([A-Za-z0-9_-]+)/);
    if (m && tabById[m[1]]) return m[1];
    try {
      var q = new URLSearchParams(location.search).get("tab");
      if (q && tabById[q]) return q;
    } catch (err) { /* file:// fallback below */ }
    var section = hash.replace(/^#/, "");
    if (section) {
      for (var i = 0; i < TAB_CONFIG.length; i += 1) {
        if (TAB_CONFIG[i].sections.indexOf(section) >= 0) return TAB_CONFIG[i].id;
      }
    }
    return null;
  }

  function writeTabUrl(id) {
    try {
      history.replaceState(null, "", "#tab=" + id);
    } catch (err) {
      if (location.hash !== "#tab=" + id) location.hash = "tab=" + id;
    }
  }

  function setupTabs() {
    var holder = $("tab-panels");
    if (!holder) throw new Error("tab-panels container missing");
    TAB_CONFIG.forEach(function (tab) {
      var panel = document.createElement("div");
      panel.className = "tab-panel";
      panel.id = "panel-" + tab.id;
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", "tab-" + tab.id);
      panel.tabIndex = 0;
      panel.hidden = true;
      tab.sections.forEach(function (id) {
        var section = $(id);
        if (section) panel.appendChild(section);
      });
      holder.appendChild(panel);
      tab.panel = panel;
      tab.button = $("tab-" + tab.id);
      if (tab.button) {
        tab.button.addEventListener("click", function () {
          activateTab(tab.id, {});
        });
      }
    });
    var list = $("view-tabs");
    if (list) {
      list.addEventListener("keydown", function (event) {
        var keys = { ArrowLeft: -1, ArrowRight: 1, Home: -99, End: 99 };
        if (!(event.key in keys)) return;
        event.preventDefault();
        var current = TAB_CONFIG.findIndex(function (tab) { return tab.id === activeTab; });
        var next = keys[event.key] === -99 ? 0
          : keys[event.key] === 99 ? TAB_CONFIG.length - 1
            : (current + keys[event.key] + TAB_CONFIG.length) % TAB_CONFIG.length;
        var target = TAB_CONFIG[next];
        activateTab(target.id, {});
        if (target.button) target.button.focus();
      });
    }
    window.addEventListener("hashchange", function () {
      var id = tabFromUrl();
      if (id && id !== activeTab) activateTab(id, { hashUrl: false, keepScroll: true });
    });
  }

  function activateTab(id, opts) {
    opts = opts || {};
    var tab = tabById[id];
    if (!tab) return;
    activeTab = id;
    TAB_CONFIG.forEach(function (t) {
      var on = t.id === id;
      t.panel.hidden = !on;
      t.panel.setAttribute("aria-hidden", on ? "false" : "true");
      if (t.button) {
        t.button.classList.toggle("is-active", on);
        t.button.setAttribute("aria-selected", on ? "true" : "false");
        t.button.tabIndex = on ? 0 : -1;
      }
    });
    renderTab(tab);
    if (state.activeDispatch == null) state.activeDispatch = 0;
    X.setActiveDispatch(state.activeDispatch, { zoom: false });
    requestAnimationFrame(function () {
      resizeCharts();
      setTimeout(resizeCharts, 60);
    });
    if (opts.hashUrl !== false) writeTabUrl(id);
    if (!opts.keepScroll) window.scrollTo(0, 0);
    updateChrome();
  }

  function init() {
    try {
      if (typeof window.echarts === "undefined") throw new Error("ECharts failed to load from vendor/echarts.min.js");
      if (typeof window.d3 === "undefined") throw new Error("d3 failed to load from vendor/d3.min.js");
      if (typeof window.flamegraph === "undefined") throw new Error("d3-flame-graph failed to load from vendor/d3-flamegraph.umd.min.js");

      if (!state.activeDispatch) state.activeDispatch = 0;
      setupTabs();
      renderOnce("trace_1core_diagnostics");
      renderDataTable();

      var initial = tabFromUrl() || "overview";
      activateTab(initial, { hashUrl: false, keepScroll: true });
      updateChrome();
    } catch (err) {
      X.reportError("init", err);
    }
    showErrors();
    updateChrome();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})(window.XDNA_APP);
