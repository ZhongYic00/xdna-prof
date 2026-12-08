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
        if stripped.startswith("//") and ("Loop Header" in stripped or "Loop" in stripped and "Header" in stripped):
            if labels and not labels[-1].get("_hinted"):
                labels[-1]["loop"] = True
                labels[-1]["_hinted"] = True
            continue
        if stripped.startswith("//"):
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
    return {"schema": "xdna.asm.stream/v1", "functions": funcs, "loops": loops}
