"""Approximate slot/port statistics from an AIE ``.s`` file.

``xdna-sched schedule`` already gets exact per-loop bundle data from
``measure_ii``.  This is the convenience path for a standalone assembly file:
one line may hold several instructions (``a ; b ; c``) and bundle boundaries
are not always explicit, so bundle-level numbers are marked approximate.
"""

from __future__ import annotations

import re
from collections import Counter

from . import machine as machine_mod


def stats(text: str, *, machine: dict | None = None) -> dict:
    from artlite.measure_ii import ports_of, slot_of

    machine = machine or machine_mod.load()
    slot_ops = Counter()
    port_ops = Counter()
    lines = 0
    nops = 0
    instrs = 0
    for raw in text.splitlines():
        line = raw.split("//", 1)[0].strip()
        if not line or line.startswith((".", "#")):
            continue
        lines += 1
        for piece in line.split(";"):
            ins = piece.strip()
            if not ins:
                continue
            mnemonic = ins.split()[0].lower()
            instrs += 1
            if mnemonic.startswith("nop"):
                nops += 1
                continue
            slot = slot_of(ins)
            if slot:
                slot_ops[slot] += 1
            for port, n in ports_of(ins):
                port_ops[port] += n

    out_slots = {s: int(slot_ops.get(s, 0)) for s in machine["slots"]}
    out_ports = {p: int(port_ops.get(p, 0)) for p in machine["ports"]}
    return {
        "schema": "xdna.asm/v1",
        "lines": lines,
        "instructions": instrs,
        "nops": nops,
        "nop_density": round(nops / instrs, 4) if instrs else 0.0,
        "slots": out_slots,
        "ports": out_ports,
        "bundle_boundary": "approximate",
        "warnings": [{"code": "W_BUNDLE_APPROX",
                      "detail": "bundle boundaries are not explicit in .s; use `schedule` for exact per-loop data"}],
    }


_LOOP_LABEL = re.compile(r"^(\.LBB\d+_\d+):\s*(?://\s*(.*))?$")
_BB = re.compile(r"^//\s*%bb\.(\d+):\s*(?://\s*(.*))?$")
_LOOP_HINT = re.compile(r"(?:This Inner Loop Header|Loop Header|%for\.|%while\.|for\.body|while\.body)", re.I)


def bundle_stream(text: str, *, machine: dict | None = None) -> dict:
    """The ``.s`` as a *program-ordered* bundle stream: functions, labels, loops.

    Each bundle line of the assembly (aie2p prints the five slots of one bundle on
    one line, ``;``-separated) becomes one record with its slot occupancy and the
    instructions it issues. Labels keep their block comments so loop headers can be
    told apart; a loop is the range from its header label to the next label.
    """
    from artlite.measure_ii import ports_of, slot_of

    machine = machine or machine_mod.load()
    funcs: list[dict] = []
    cur: dict | None = None
    labels: list[dict] = []
    last_label: str | None = None
    pending_loop = False
    for raw in text.splitlines():
        stripped = raw.strip()
        code = raw.split("//", 1)[0].strip()
        # The "=>This Inner Loop Header" hint sits on its own comment line, right
        # after the label: remember it for the label that preceded it.
        if stripped.startswith("//") and ("Loop Header" in stripped or "Loop Header" in stripped):
            if labels and not labels[-1].get("_hinted"):
                labels[-1]["loop"] = True
                labels[-1]["_hinted"] = True
            continue
        if stripped.startswith("//"):
            # ``// %bb.N:  // %for.body``: a basic-block marker (unrolled code has
            # these but no labels); keep it as a block boundary.
            mb = _BB.match(stripped)
            if mb and cur is not None:
                labels.append({"label": f"bb{mb.group(1)}", "comment": (mb.group(2) or ""),
                               "bundle": len(cur["bundles"]),
                               "loop": bool(_LOOP_HINT.search(mb.group(2) or ""))})
            continue
        if stripped.startswith(".section") and ".text." in stripped:
            name = stripped.split(".text.", 1)[1].split(",")[0].strip()
            cur = {"name": name, "bundles": [], "labels": []}
            funcs.append(cur)
            labels = cur["labels"]
            last_label = None
            continue
        if stripped.startswith(".section") and cur is not None:
            cur = None
            continue
        if cur is None:
            continue
        if code.endswith(":") and " " not in code and not code.startswith("."):
            # a function's own label line (``name: // @name``): not an instruction
            continue
        m = _LOOP_LABEL.match(stripped)
        if m:
            name, comment = m.group(1), (m.group(2) or "")
            labels.append({"label": name, "comment": comment,
                           "bundle": len(cur["bundles"]),
                           "loop": bool(_LOOP_HINT.search(comment))})
            last_label = name
            continue
        if not code or code.startswith("."):
            continue
        slots: dict[str, int] = {s: 0 for s in machine["slots"]}
        ports: dict[str, int] = {p: 0 for p in machine["ports"]}
        instrs: list[str] = []
        for piece in code.split(";"):
            ins = piece.strip()
            if not ins:
                continue
            mn = ins.split()[0].lower()
            if mn.startswith("nop"):
                instrs.append(ins)
                continue
            slot = slot_of(ins)
            if slot in slots:
                slots[slot] += 1
            for port, n in ports_of(ins):
                if port in ports:
                    ports[port] += n
            instrs.append(ins)
        cur["bundles"].append({"index": len(cur["bundles"]), "slots": slots,
                               "ports": ports, "instructions": instrs})
    loops = []
    for f in funcs:
        for lab in f["labels"]:
            if not lab["loop"]:
                continue
            end = next((x["bundle"] for x in f["labels"] if x["bundle"] > lab["bundle"]),
                       len(f["bundles"]))
            if end <= lab["bundle"]:
                end = len(f["bundles"])
            loops.append({"function": f["name"], "label": lab["label"],
                          "start": lab["bundle"], "end": end,
                          "bundles": end - lab["bundle"]})
    for f in funcs:
        f["cfg"] = _cfg_of(f)
    return {"schema": "xdna.asm.stream/v1", "functions": funcs, "loops": loops}


_BRANCH = re.compile(r"^(j|jl|jz|jnz|je|jne|jg|jge|jlt|jle|jb|jbe|ja|jae|jump|br|call)\b", re.I)
_COND = re.compile(r"^(jl|jz|jnz|je|jne|jg|jge|jlt|jle|jb|jbe|ja|jae)\b", re.I)


def _branch_of(instrs: list[str]) -> dict | None:
    """The control transfer a bundle performs, if any (``ret`` included)."""
    for ins in reversed(instrs):
        mn = ins.split()[0].lower()
        if mn.startswith("nop"):
            continue
        if mn.startswith("ret"):
            return {"kind": "ret"}
        m = _BRANCH.match(ins)
        if m:
            target = None
            for tok in ins.replace(",", " ").split()[1:]:
                if tok.startswith(".L") or tok.startswith("."):
                    target = tok
                    break
            return {"kind": "cond" if _COND.match(ins) else "jump", "target": target}
        return None
    return None


def _cfg_of(func: dict) -> dict:
    """Blocks and edges a reader can actually use for an aie2p function.

    aie2p loops are counted by hardware (``lc``/``ls``/``le``, ``.L_LEnd<n>``):
    there is *no* branch back to the header, so a branch-based CFG would show
    every loop as straight-line code.  The blocks here are the labelled regions
    plus an implicit entry, the edges are the fall-through order, and a loop
    header gets a ``loop`` edge from its last block, annotated with the loop's
    iteration count when the schedule report knows it.
    """
    labels = func["labels"]
    n = len(func["bundles"])
    starts = [0] + [lab["bundle"] for lab in labels if lab["bundle"] > 0]
    seen = set()
    starts = [x for x in starts if not (x in seen or seen.add(x))]
    blocks = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else n
        lab = next((x for x in labels if x["bundle"] == start), None)
        term = None
        for b in reversed(func["bundles"][start:end]):
            if b.get("branch"):
                term = b["branch"]
                break
        blocks.append({"id": lab["label"] if lab else f"entry_{func['name'][:12]}",
                       "label": lab["label"] if lab else "(entry)",
                       "comment": lab.get("comment", "") if lab else "",
                       "start": start, "end": end, "bundles": end - start,
                       "loop": bool(lab and lab.get("loop")), "terminator": term})
    edges = []
    for i, b in enumerate(blocks):
        nxt = blocks[i + 1]["id"] if i + 1 < len(blocks) else None
        term = b["terminator"]
        if term and term.get("kind") == "ret":
            edges.append({"from": b["id"], "to": None, "kind": "return"})
        elif term and term.get("kind") in ("jump", "cond") and term.get("target"):
            edges.append({"from": b["id"], "to": term["target"], "kind": "taken"})
            if term["kind"] == "cond" and nxt:
                edges.append({"from": b["id"], "to": nxt, "kind": "fallthrough"})
        elif nxt:
            edges.append({"from": b["id"], "to": nxt, "kind": "fallthrough"})
    for b in blocks:
        if b["loop"]:
            edges.append({"from": b["id"], "to": b["id"], "kind": "loop"})
    return {"blocks": blocks, "edges": edges}

