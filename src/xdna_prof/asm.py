"""Approximate slot/port statistics from an AIE ``.s`` file.

``xdna-sched schedule`` already gets exact per-loop bundle data from
``measure_ii``.  This is the convenience path for a standalone assembly file:
one line may hold several instructions (``a ; b ; c``) and bundle boundaries
are not always explicit, so bundle-level numbers are marked approximate.
"""

from __future__ import annotations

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
