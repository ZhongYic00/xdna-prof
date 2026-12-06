"""Static schedule extraction (M0).

Wraps artlite's ``measure_ii`` (the project's source of truth for II/NS/ZOL and
per-loop assembly) and emits a deterministic ``xdna.sched/v1`` JSON.

No device is touched; the only external dependency is Peano/llvm-aie through
artlite.  Compilation is cached by artlite itself.
"""

from __future__ import annotations

import hashlib
import importlib.metadata as md
import json
import subprocess
from collections import Counter
from pathlib import Path

from . import __version__, machine as machine_mod

_REPORT_SCHEMA = "xdna.sched/v1"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _version(name: str) -> str | None:
    try:
        return md.version(name)
    except Exception:
        return None


def _artlite_commit() -> str | None:
    root = Path.home() / "Github" / "artlite"
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
            check=True, capture_output=True, text=True,
        )
        return out.stdout.strip() or None
    except Exception:
        return None


def _machine_digest(machine: dict) -> str:
    blob = json.dumps(machine, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


def _asm_stats(asm_body: list[list[str]]) -> dict:
    """Per-loop slot/port mix from the loop's own bundles."""
    from artlite.measure_ii import SLOTS, count_slots

    counts = count_slots(asm_body)
    bundles = int(counts.bundles or 0)
    slots = {s: int(sum(counts.ops.get(s, Counter()).values())) for s in SLOTS}
    ports = {p: int(sum(counts.port_ops.get(p, Counter()).values()))
             for p in machine_mod.load()["ports"]}
    total_ops = sum(slots.values())
    nops = sum(1 for bundle in asm_body for ins in bundle if ins.strip().lower().startswith("nop"))
    total_ins = sum(len(bundle) for bundle in asm_body)
    return {
        "slots": slots,
        "ports": ports,
        "bundles": bundles,
        "bundle_fill": round(total_ops / bundles, 4) if bundles else 0.0,
        "nop_density": round(nops / total_ins, 4) if total_ins else 0.0,
        "bound": int(counts.bound or 0),
        "binding": list(counts.binding or []),
        "pressure": dict(counts.pressure or {}),
    }


def _bundle_rows(asm_body: list[list[str]], ii: int | None) -> list[dict]:
    """One row per VLIW bundle: slot/port occupancy and instruction text."""
    from artlite.measure_ii import SLOTS, count_slots

    rows = []
    for i, bundle in enumerate(asm_body):
        c = count_slots([bundle])
        rows.append({
            "index": i,
            "stage": (i % ii) if ii else None,
            "slots": {s: int(sum(c.ops.get(s, Counter()).values())) for s in SLOTS},
            "ports": {p: int(sum(c.port_ops.get(p, Counter()).values()))
                      for p in machine_mod.load()["ports"]},
            "instructions": [ins.strip() for ins in bundle if ins.strip()],
            "nops": sum(1 for ins in bundle if ins.strip().lower().startswith("nop")),
        })
    return rows


def schedule(source: str | Path, *, trip_count: int = 32, clang_cmd: list[str] | None = None,
             include_bundles: bool = False) -> dict:
    """Measure one kernel source and return the ``xdna.sched/v1`` report."""
    from artlite.measure_ii import measure  # imported lazily: no artlite, no tool

    path = Path(source).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)

    report = measure(path, trip_count=trip_count, clang_cmd=clang_cmd, verbose=False)
    if report.returncode != 0:
        raise RuntimeError(f"clang failed (rc={report.returncode}): {report.diagnostics[:800]}")

    machine = machine_mod.load()
    lim = machine_mod.limits(machine)

    # Per-function code size from the layout (whole object, one function's blocks).
    function_code: dict[str, int] = {}
    function_blocks: dict[str, int] = {}
    for fname, blocks in (report.layout or {}).items():
        function_code[fname] = int(sum(b.bytes for b in blocks))
        function_blocks[fname] = int(sum(b.bundles for b in blocks))

    functions = []
    for idx, fname in enumerate(report.functions):
        functions.append({
            "name": fname,
            "index": idx,
            "stack_bytes": int((report.stack_bytes or {}).get(fname, 0)),
            "code_bytes": int(function_code.get(fname, 0)),
            "bundles": int(function_blocks.get(fname, 0)),
        })

    loops = []
    for loop in report.loops:
        stats = _asm_stats(loop.asm_body or [])
        ii = int(loop.ii) if loop.ii is not None else None
        ns = int(loop.ns) if loop.ns is not None else None
        cyc = loop.estimated_cycles()
        loops.append({
            "function": loop.function,
            "header": loop.header,
            "depth": int(loop.depth or 0),
            "parent": loop.parent,
            "line": loop.kernel_line,
            "sched": loop.sched if loop.sched in ("post-RA", "pre-RA", "none") else "none",
            "ii": ii,
            "ns": ns,
            "zol": bool(loop.zol),
            "hw_iters": int(loop.hw_iters or 0),
            "trip_count": int(loop.trip_count or 0),
            "effective_iters": int(loop.effective_iters() or 0),
            "early_exit": bool(loop.early_exit),
            "cycles": int(round(cyc)) if cyc is not None else None,
            "body_bundles": int(loop.body_bundles or 0),
            "body_bytes": int(loop.body_bytes or 0),
            "prologue_bundles": int(loop.prologue_bundles or 0),
            "epilogue_bundles": int(loop.epilogue_bundles or 0),
            "prologue_cycles": int(loop.prologue_cycles or 0),
            "spills": int(loop.loop_spills or 0),
            "reloads": int(loop.loop_reloads or 0),
            "spill_bytes": int(loop.spill_bytes or 0),
            "reload_bytes": int(loop.reload_bytes or 0),
            "calls": list(loop.loop_calls or []),
            **stats,
        })
        if include_bundles:
            loops[-1]["bundles"] = _bundle_rows(loop.asm_body or [], ii)

    warnings: list[dict] = []
    if not loops:
        warnings.append({"code": "W_NO_LOOPS", "detail": "no loops in the final code"})
    for msg in list(report.issues or []):
        warnings.append({"code": "W_ISSUE", "detail": str(msg)})
    if report.missing_bank_annotations:
        warnings.append({"code": "W_MISSING_BANK",
                         "detail": f"{report.missing_bank_annotations} load(s) without __aie_dm_resource_*"})
    for note in list(report.pass_failed_warnings or []):
        warnings.append({"code": "W_PRAGMA_DROPPED", "detail": str(note)})
    no_cycles = [l for l in loops if l["cycles"] is None]
    if no_cycles:
        warnings.append({"code": "W_NO_CYCLES",
                         "detail": f"{len(no_cycles)} loop(s) have no cycle estimate (multi-block); bubble sums skip them"})
    for loop in loops:
        if loop["spills"] or loop["reloads"]:
            warnings.append({"code": "W_SPILL",
                             "detail": f"{loop['function']} {loop['header']}: "
                                       f"{loop['spills']} spill(s), {loop['reloads']} reload(s)"})
    for fn in functions:
        if fn["stack_bytes"] > lim["stack_bytes"]:
            warnings.append({"code": "W_STACK", "detail": f"{fn['name']}: {fn['stack_bytes']} B > {lim['stack_bytes']} B"})
        if not fn["code_bytes"]:
            warnings.append({"code": "W_NO_CODE", "detail": f"{fn['name']}: no code bytes (layout missing?)"})

    deduped = []
    seen = set()
    for w in warnings:
        key = (w["code"], w.get("detail", ""))
        if key not in seen:
            seen.add(key)
            deduped.append(w)

    return {
        "schema": _REPORT_SCHEMA,
        "env": {
            "tool": f"xdna-sched/{__version__}",
            "machine": {
                "schema": machine["schema"],
                "name": machine.get("name"),
                "clock_hz": machine["clock_hz"],
                "sha256": _machine_digest(machine),
            },
            "toolchain": {
                "llvm_aie": _version("llvm_aie"),
                "mlir_aie": _version("mlir_aie"),
                "artlite_commit": _artlite_commit(),
            },
            "source": {"path": str(path), "sha256": _sha256(path)},
        },
        "functions": functions,
        "loops": loops,
        "warnings": deduped,
    }
