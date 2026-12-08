"""Static analysis on top of a ``xdna.sched/v1`` report.


Computes the three things ncu makes you sample for, but from the schedule itself:

* ``vliw``  -- per-slot / per-port op mix, bundle fill, nop density
* ``bubble`` -- ramp, II-vs-bound gap, spill tax, and (if measured) unaccounted
* ``sol``   -- slot / MAC / DDR utilisation against machine ceilings
* ``roofline`` -- arithmetic intensity vs the two ceilings

Everything is a pure function of the report plus explicit shape inputs
(``bytes`` / ``macs``).  Missing inputs yield nulls and a warning, never a guess.
"""

from __future__ import annotations

import hashlib
import json

from . import machine as machine_mod

_SCHEMA = "xdna.analysis/v1"


def _top_level(loops: list[dict]) -> list[dict]:
    # measure_ii numbers depth from 1; depth 0 is accepted for synthetic reports.
    return [l for l in loops if int(l.get("depth", 0)) <= 1]


def _iters(loop: dict) -> int:
    return int(loop.get("effective_iters") or loop.get("trip_count") or 0)


def _weighted(loops: list[dict], value_key: str, weight_key: str) -> float:
    num = sum(float(l.get(value_key) or 0) * int(l.get(weight_key) or 0) for l in loops)
    den = sum(int(l.get(weight_key) or 0) for l in loops)
    return num / den if den else 0.0


def analyze(
    sched: dict,
    *,
    bytes_moved: int | None = None,
    ops: int | None = None,
    macs: int | None = None,
    measured_cycles: int | None = None,
    calls: int = 1,
    dtype: str = "int8",
    machine: dict | None = None,
    sched_path: str | None = None,
) -> dict:
    machine = machine or machine_mod.load()
    all_top = _top_level(sched.get("loops", []))
    top = [l for l in all_top if l.get("cycles") is not None]
    skipped = len(all_top) - len(top)
    if calls < 1:
        raise ValueError("calls must be >= 1")
    ideal_per_call = sum(int(l.get("cycles") or 0) for l in top)
    ideal = ideal_per_call * calls
    cycles = int(measured_cycles) if measured_cycles is not None else ideal
    basis = "measured" if measured_cycles is not None else "ideal"

    # --- VLIW ---------------------------------------------------------------
    slots: dict[str, int] = {s: 0 for s in machine["slots"]}
    ports: dict[str, int] = {p: 0 for p in machine["ports"]}
    for loop in top:
        iters = (_iters(loop) or 1) * calls
        for k, v in (loop.get("slots") or {}).items():
            slots[k] = slots.get(k, 0) + int(v) * iters
        for k, v in (loop.get("ports") or {}).items():
            ports[k] = ports.get(k, 0) + int(v) * iters
    total_ops = sum(slots.values())
    if ops is None:
        ops = total_ops
    slot_util = {k: (round(v / cycles, 4) if cycles else 0.0) for k, v in slots.items()}
    busiest_slot = max(slot_util, key=slot_util.get) if slot_util else None
    vliw = {
        "slots": {"ops": slots, "util": slot_util, "busiest": busiest_slot},
        "ports": ports,
        "bundle_fill": round(_weighted(top, "bundle_fill", "body_bundles"), 4),
        "nop_density": round(_weighted(top, "nop_density", "body_bundles"), 4),
    }

    # --- bubble -------------------------------------------------------------
    # Ramp = the pipeline's fill and drain.  The prologue is reported in cycles and the
    # epilogue in bundles; one bundle occupies one issue cycle on this ISA, so the two add,
    # but the value is an indicator: a partially filled epilogue bundle is counted whole.
    ramp_bundles = sum(int(l.get("prologue_cycles") or 0) + int(l.get("epilogue_bundles") or 0)
                       for l in top)
    ramp = round(ramp_bundles / ideal_per_call, 4) if ideal_per_call else 0.0

    gap_cycles = 0
    spill_ops = 0
    issue_slots = 0
    for loop in top:
        ii, bound, iters = loop.get("ii"), int(loop.get("bound") or 0), _iters(loop)
        if ii:
            if bound and ii > bound:
                gap_cycles += (ii - bound) * iters
            issue_slots += ii * iters
        spill_ops += int(loop.get("spills") or 0) + int(loop.get("reloads") or 0)
    schedule_gap = round(gap_cycles / ideal_per_call, 4) if ideal_per_call else 0.0
    spill_tax = round(spill_ops / issue_slots, 4) if issue_slots else 0.0
    unaccounted = int(measured_cycles) - ideal if measured_cycles is not None else None

    bubble = {
        "ideal_cycles": ideal,
        "ideal_per_call": ideal_per_call,
        "calls": calls,
        "measured_cycles": int(measured_cycles) if measured_cycles is not None else None,
        "cycles_basis": basis,
        "ramp": ramp,
        "schedule_gap": schedule_gap,
        "spill_tax": spill_tax,
        "unaccounted": unaccounted,
    }

    # --- SOL ----------------------------------------------------------------
    slot_sol = round(max(slot_util.values()), 4) if slot_util else None
    peak_mac = machine_mod.peak_mac_per_cycle(machine, dtype)
    mac_sol = round(macs / (cycles * peak_mac), 4) if (macs and cycles) else None
    ddr_bpc = machine_mod.bytes_per_cycle(machine, "ddr_read")
    ddr_sol = round(bytes_moved / (cycles * ddr_bpc), 4) if (bytes_moved and cycles) else None

    issue_width = len(machine["slots"])
    issue_sol = round(total_ops / (cycles * issue_width), 4) if cycles else None
    ratios = {k: v for k, v in (("slot", slot_sol), ("mac", mac_sol), ("ddr", ddr_sol)) if v is not None}
    bound = max(ratios, key=ratios.get) if ratios else None
    latency_bound = bool(ratios) and max(ratios.values()) < 0.6
    sol = {"slot": slot_sol, "compute": slot_sol, "issue": issue_sol,
           "latency_bound": latency_bound,
           "mac": mac_sol, "ddr": ddr_sol, "ops_per_cycle": round(total_ops / cycles, 4) if cycles else None,
           "bound": bound}

    # --- roofline -----------------------------------------------------------
    roofline = None
    roof_ops = macs if macs else ops
    if roof_ops and bytes_moved and cycles:
        intensity = roof_ops / bytes_moved
        achieved = roof_ops / cycles
        compute_ceiling = peak_mac if macs else float(issue_width)
        roof = min(compute_ceiling, ddr_bpc * intensity)
        roofline = {
            "ops_per_byte": round(intensity, 4),
            "ops_per_cycle": round(achieved, 4),
            "roof": round(roof, 4),
            "compute_ceiling": round(compute_ceiling, 4),
            "distance": round(roof / achieved, 4) if achieved else None,
        }

    # --- inputs / warnings --------------------------------------------------
    inputs = {
        "bytes": bytes_moved,
        "ops": ops,
        "macs": macs,
        "measured_cycles": measured_cycles,
        "calls": calls,
        "dtype": dtype,
        "cycles_basis": basis,
        "declared": [k for k, v in (("bytes", bytes_moved), ("ops", ops),
                                    ("macs", macs), ("measured_cycles", measured_cycles)) if v is not None],
    }
    warnings = []
    if not macs and not bytes_moved:
        warnings.append({"code": "W_NO_SHAPE",
                         "detail": "no --macs/--bytes: SOL/roofline left null on purpose"})
    elif macs and not bytes_moved:
        warnings.append({"code": "W_NO_BYTES", "detail": "roofline needs --bytes; mac SOL only"})
    if measured_cycles is None:
        warnings.append({"code": "W_STATIC_ONLY",
                         "detail": "ideal cycles: bubble is a prediction, not an observation"})
    if spill_ops:
        warnings.append({"code": "W_SPILL", "detail": f"{spill_ops} spill/reload instruction(s)"})
    if skipped:
        warnings.append({"code": "W_PARTIAL_IDEAL",
                         "detail": f"{skipped} top-level loop(s) without a cycle estimate are excluded"})

    source = {
        "sched_path": sched_path,
        "sha256": hashlib.sha256(
            json.dumps(sched, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
    }

    return {
        "schema": _SCHEMA,
        "source": source,
        "vliw": vliw,
        "bubble": bubble,
        "sol": sol,
        "roofline": roofline,
        "inputs": inputs,
        "warnings": warnings,
    }
