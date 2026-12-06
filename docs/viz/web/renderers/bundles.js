/* VLIW bundle viewer: post-RA static bundle table, one row per bundle.
 * Rows = bundles, columns = slots; nop variants are muted.
 */
(function (X) {
  "use strict";

  var state = X.state;
  var $ = X.$;
  var esc = X.esc;
  var isNum = X.isNum;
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
    var trimmed = String(text || "").trim();
    var nop = /^nop/i.test(trimmed);
    return '<span class="insn' + (nop ? " nop" : "") + '" title="' + esc(trimmed) + '">' +
      esc(trimmed) + "</span>";
  }

  function renderTable(data, loopIndex) {
    var payload = data.payload;
    var loops = payload.loops || [];
    var loop = loops[loopIndex] || loops[0];
    if (!loop) throw new Error("bundle_table has no loops");
    var slotOrder = payload.slot_order || [];
    var bundles = loop.bundles || [];
    var maxSlot = 1;
    bundles.forEach(function (b) {
      slotOrder.forEach(function (slot) {
        maxSlot = Math.max(maxSlot, (b.slots || {})[slot] || 0);
      });
    });
    var totalOps = bundles.reduce(function (acc, b) {
      return acc + slotOrder.reduce(function (a, s) { return a + ((b.slots || {})[s] || 0); }, 0);
    }, 0);
    var totalNops = bundles.reduce(function (acc, b) { return acc + (b.nops || 0); }, 0);

    var head = "<tr><th>#</th><th>stage</th>" +
      slotOrder.map(function (slot) { return "<th>" + esc(slotLabel(slot)) + "</th>"; }).join("") +
      "<th>NOPs</th><th>instructions (post-RA asm)</th></tr>";
    var body = bundles.map(function (bundle) {
      var cells = slotOrder.map(function (slot) {
        var ops = (bundle.slots || {})[slot] || 0;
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
    }).join("");

    var node = $("bundle-table");
    if (node) {
      node.innerHTML = "<thead>" + head + "</thead><tbody>" + body + "</tbody>";
    }
    setText("bundle-summary", loop.name + " · II=" + loop.ii + " · " + bundles.length +
      " bundles · " + numCompact(totalOps) + " slot ops · " + numCompact(totalNops) + " NOPs");
    setText("bundles-state", "loop " + (loopIndex + 1) + "/" + loops.length + " · " + loop.name);
    setText("bundles-subtitle", (data.subtitle || "VLIW bundle sequence") + " · " + loop.name + " II=" + loop.ii);

    var legend = $("bundle-slot-legend");
    if (legend) {
      legend.innerHTML = slotOrder.map(function (slot) {
        var style = SLOT_STYLE[slot] || { hex: "#969696" };
        return '<span><i class="swatch" style="background:' + style.hex + '"></i>' + esc(slotLabel(slot)) + "</span>";
      }).join("");
    }
    var tabs = $("bundle-loop-tabs");
    if (tabs) {
      Array.prototype.forEach.call(tabs.querySelectorAll(".bundle-tab"), function (btn, i) {
        var selected = i === loopIndex;
        btn.classList.toggle("is-active", selected);
        btn.setAttribute("aria-pressed", selected ? "true" : "false");
      });
    }
    window.XDNA_VIZ_BUNDLES = {
      loop: loop.name,
      loopIndex: loopIndex,
      ii: loop.ii,
      bundles: bundles.length,
      slotOrder: slotOrder,
      totalOps: totalOps
    };
  }

  function renderBundles(data) {
    var payload = data.payload;
    applyHead("bundles", data);
    var loops = payload.loops || [];
    var tabs = $("bundle-loop-tabs");
    if (tabs) {
      tabs.innerHTML = loops.map(function (loop, i) {
        return '<button class="lanes-tab bundle-tab" type="button" data-loop-index="' + i +
          '" aria-pressed="false">' + esc(loop.name) + " · II=" + esc(loop.ii) + "</button>";
      }).join("");
      tabs.addEventListener("click", function (event) {
        var btn = event.target && event.target.closest ? event.target.closest(".bundle-tab") : null;
        if (btn) renderTable(data, Number(btn.getAttribute("data-loop-index")));
      });
    }
    renderTable(data, 0);
    noteBlock("bundles-notes", data, [
      "Static post-RA asm, not a runtime PC trace. NOP fillers (nopa/nopb/nops/nopx/nopv…) are muted. · 静态 post-RA 汇编，不是运行时 PC 轨迹；nop 填充以灰色显示。"
    ]);
  }

  X.register("bundle_table", renderBundles);
})(window.XDNA_APP);
