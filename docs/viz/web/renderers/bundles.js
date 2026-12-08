/* VLIW bundle viewer: post-RA static bundle table, one selected loop at a time.
 * Shared by gelu_bundles (2 loops) and model_bundles (8 loops).
 */
(function (X) {
  "use strict";

  var $ = X.$;
  var esc = X.esc;
  var numCompact = X.numCompact;
  var setText = X.setText;
  var applyHead = X.applyHead;
  var noteBlock = X.noteBlock;

  var SLOT_STYLE = {
    lda: { hex: "#3470c8", rgb: "52,112,200" },
    ldb: { hex: "#3c965a", rgb: "60,150,90" },
    st: { hex: "#e68c28", rgb: "230,140,40" },
    vec: { hex: "#c84646", rgb: "200,70,70" },
    mv: { hex: "#825ab4", rgb: "130,90,180" },
    alu: { hex: "#969696", rgb: "150,150,150" },
    lng: { hex: "#0f766e", rgb: "15,118,110" }
  };

  function slotLabel(key) {
    return String(key).toUpperCase();
  }

  function instructionHtml(text) {
    var trimmed = String(text || "").trim().replace(/\t/g, "  ");
    var nop = /^nop/i.test(trimmed);
    return '<span class="insn' + (nop ? " nop" : "") + '" title="' + esc(trimmed) + '">' +
      esc(trimmed) + "</span>";
  }

  function slotOps(bundle, slot, index) {
    if (!bundle || !bundle.slots) return 0;
    if (Array.isArray(bundle.slots)) return bundle.slots[index] || 0;
    return bundle.slots[slot] || 0;
  }

  function bundleTableHtml(bundles, slotOrder) {
    var maxSlot = 1;
    bundles.forEach(function (b) {
      slotOrder.forEach(function (slot) {
        maxSlot = Math.max(maxSlot, (b.slots || {})[slot] || 0);
      });
      if (Array.isArray(b.slots)) {
        b.slots.forEach(function (v) { maxSlot = Math.max(maxSlot, v || 0); });
      }
    });
    var head = "<thead><tr><th>#</th><th>stage</th>" +
      slotOrder.map(function (slot) { return "<th>" + esc(slotLabel(slot)) + "</th>"; }).join("") +
      "<th>NOPs</th><th>instructions (post-RA asm)</th></tr></thead>";
    var body = "<tbody>" + bundles.map(function (bundle) {
      var cells = slotOrder.map(function (slot, slotIndex) {
        var ops = slotOps(bundle, slot, slotIndex);
        var style = SLOT_STYLE[slot] || { hex: "#969696", rgb: "150,150,150" };
        var alpha = ops > 0 ? 0.55 + 0.35 * Math.min(1, ops / maxSlot) : 0;
        return '<td class="slot-cell' + (ops > 0 ? " is-on" : "") + '"' +
          ' title="' + esc(slot) + ": " + esc(ops) + ' ops"' +
          ' style="' + (ops > 0 ? "background:rgba(" + style.rgb + "," + alpha.toFixed(2) + ");color:#fff" : "") + '">' +
          (ops > 0 ? esc(ops) : '<span class="zero">·</span>') + "</td>";
      }).join("");
      return '<tr class="bundle-row">' +
        '<td class="bundle-index">' + esc(bundle.index) + "</td>" +
        '<td><span class="stage-chip">' + esc(bundle.stage == null ? "—" : bundle.stage) + "</span></td>" +
        cells +
        '<td class="bundle-nops">' + esc(bundle.nops == null ? "—" : bundle.nops) + "</td>" +
        '<td class="bundle-insns"><div class="insn-list">' +
        (bundle.instructions || []).map(instructionHtml).join("") + "</div></td></tr>";
    }).join("") + "</tbody>";
    return head + body;
  }

  function makeBundleRenderer(cfg) {
    var dataRef = null;
    var loops = [];
    var current = 0;

    function renderLoop(loopIndex) {
      if (!dataRef) return;
      var payload = dataRef.payload;
      var loop = loops[loopIndex] || loops[0];
      if (!loop) throw new Error("bundle_table has no loops");
      current = loopIndex;
      var slotOrder = payload.slot_order || [];
      var bundles = loop.bundles || [];
      var totalOps = bundles.reduce(function (acc, b) {
        return acc + slotOrder.reduce(function (a, s) { return a + ((b.slots || {})[s] || 0); }, 0);
      }, 0);
      var totalNops = bundles.reduce(function (acc, b) { return acc + (b.nops || 0); }, 0);

      var node = $(cfg.tableId);
      if (node) node.innerHTML = bundleTableHtml(bundles, slotOrder);
      setText(cfg.summaryId, loop.name + " · II=" + loop.ii + " · " + bundles.length +
        " " + (bundles.length === 1 ? "bundle" : "bundles") + " · " +
        numCompact(totalOps) + " slot ops · " + numCompact(totalNops) + " NOPs");
      setText(cfg.stateId, "loop " + (loopIndex + 1) + "/" + loops.length + " · " + loop.name +
        " · II=" + loop.ii);
      setText(cfg.subtitleId, (dataRef.subtitle || "VLIW bundle sequence") + " · " +
        loop.name + " II=" + loop.ii);

      var legend = $(cfg.legendId);
      if (legend) {
        legend.innerHTML = slotOrder.map(function (slot) {
          var style = SLOT_STYLE[slot] || { hex: "#969696" };
          return '<span><i class="swatch" style="background:' + style.hex + '"></i>' + esc(slotLabel(slot)) + "</span>";
        }).join("");
      }
      var tabs = $(cfg.tabsId);
      if (tabs) {
        Array.prototype.forEach.call(tabs.querySelectorAll(".bundle-tab"), function (btn, i) {
          var selected = i === loopIndex;
          btn.classList.toggle("is-active", selected);
          btn.setAttribute("aria-pressed", selected ? "true" : "false");
        });
      }
      window[cfg.exposeKey] = {
        loop: loop.name,
        loopIndex: loopIndex,
        loops: loops.length,
        ii: loop.ii,
        bundles: bundles.length,
        slotOrder: slotOrder,
        totalOps: totalOps,
        totalNops: totalNops
      };
    }

    return function renderBundles(data) {
      dataRef = data;
      loops = (data.payload && data.payload.loops) || [];
      applyHead(cfg.prefix, data);
      var tabs = $(cfg.tabsId);
      if (tabs) {
        tabs.innerHTML = loops.map(function (loop, i) {
          var count = (loop.bundles || []).length;
          return '<button class="lanes-tab bundle-tab" type="button" data-loop-index="' + i +
            '" title="' + esc(loop.function || "") + '" aria-pressed="false">' +
            '<span class="bundle-tab-name">' + esc(loop.name) + "</span>" +
            '<span class="bundle-tab-meta">II=' + esc(loop.ii) + " · " + count + " bundle" + (count === 1 ? "" : "s") + "</span></button>";
        }).join("");
        tabs.addEventListener("click", function (event) {
          var btn = event.target && event.target.closest ? event.target.closest(".bundle-tab") : null;
          if (btn) renderLoop(Number(btn.getAttribute("data-loop-index")));
        });
      }
      renderLoop(0);
      noteBlock(cfg.notesId, data, [
        "Static post-RA asm, not a runtime PC trace. NOP fillers (nopa/nopb/nops/nopx/nopv…) are muted. · 静态 post-RA 汇编，不是运行时 PC 轨迹；nop 填充以灰色显示。"
      ]);
    };
  }

  var gelu = makeBundleRenderer({
    prefix: "bundles",
    tabsId: "bundle-loop-tabs",
    tableId: "bundle-table",
    summaryId: "bundle-summary",
    stateId: "bundles-state",
    subtitleId: "bundles-subtitle",
    legendId: "bundle-slot-legend",
    notesId: "bundles-notes",
    exposeKey: "XDNA_VIZ_BUNDLES"
  });
  var model = makeBundleRenderer({
    prefix: "model-bundles",
    tabsId: "model-bundle-loop-tabs",
    tableId: "model-bundle-table",
    summaryId: "model-bundle-summary",
    stateId: "model-bundles-state",
    subtitleId: "model-bundles-subtitle",
    legendId: "model-bundle-slot-legend",
    notesId: "model-bundles-notes",
    exposeKey: "XDNA_VIZ_MODEL_BUNDLES"
  });

  X.bundleTableHtml = bundleTableHtml;
  X.bundleSlotOps = slotOps;
  X.bundleInstructionHtml = instructionHtml;
  X.bundleSlotStyles = SLOT_STYLE;

  X.register("bundle_table", gelu);
  X.registerDataset("gelu_bundles", gelu);
  X.registerDataset("model_bundles", model);
})(window.XDNA_APP);
