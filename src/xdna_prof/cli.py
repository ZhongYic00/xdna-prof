"""CLI for the M0 static tools: ``xdna-sched``.

Subcommands:
  schedule   one kernel source -> xdna.sched/v1 JSON
  analyze    sched JSON + shape inputs -> xdna.analysis/v1 JSON
  txn        two build dirs -> content-hash diff
  asm        one .s file -> approximate slot/port mix
  machine    the pinned machine constants

Exit codes: 0 ok, 2 usage, 3 artlite/Peano missing, 4 compile failed,
5 schema violation, 6 bad input.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, analysis, asm, buffers, machine, sched, schema, traffic, txn

_SCHEMAS = Path(__file__).with_name("schemas")


def _schema(name: str) -> dict:
    with (_SCHEMAS / name).open("r", encoding="utf-8") as f:
        return json.load(f)


def _validate(obj: dict, name: str) -> list[str]:
    return schema.validate(obj, _schema(name))


def _emit(obj: dict, path: str | None, human, *, no_print: bool) -> None:
    if path == "-":
        print(json.dumps(obj, indent=2, sort_keys=True))
        return
    if path:
        Path(path).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not no_print:
        human(obj)


def _print_sched(rep: dict) -> None:
    env = rep["env"]
    print(f"source: {env['source']['path']}")
    print(f"toolchain: llvm-aie={env['toolchain']['llvm_aie']} mlir-aie={env['toolchain']['mlir_aie']} "
          f"artlite={env['toolchain']['artlite_commit']}")
    print(f"machine: {env['machine']['name']} @ {env['machine']['clock_hz']/1e9:.2f} GHz")
    print()
    print(f"{'function':<28} {'loop':<10} {'sched':<7} {'II':>4} {'NS':>3} {'bound':>5} "
          f"{'cycles':>6} {'fill':>5} {'spill':>5}  line")
    for l in rep["loops"]:
        ii = "-" if l["ii"] is None else str(l["ii"])
        ns = "-" if l["ns"] is None else str(l["ns"])
        cyc = "-" if l["cycles"] is None else str(l["cycles"])
        print(f"{l['function']:<28} {l['header']:<10} {l['sched']:<7} {ii:>4} {ns:>3} "
              f"{l['bound']:>5} {cyc:>6} {l['bundle_fill']:>5.2f} "
              f"{l['spills']+l['reloads']:>5}  {l['line']}")
    print()
    for fn in rep["functions"]:
        print(f"  {fn['name']}: code {fn['code_bytes']} B, stack {fn['stack_bytes']} B")
    if rep["warnings"]:
        print()
        for w in rep["warnings"]:
            print(f"  [{w['code']}] {w.get('detail','')}")


def _print_analysis(rep: dict) -> None:
    b = rep["bubble"]
    print(f"cycles: ideal={b['ideal_cycles']} measured={b['measured_cycles']} ({b['cycles_basis']})")
    sl = rep["vliw"]["slots"]
    util = ", ".join(f"{k} {v:.0%}" for k, v in sorted(sl["util"].items()) if v)
    print(f"VLIW: busiest={sl['busiest']} [{util}]  fill={rep['vliw']['bundle_fill']:.2f} "
          f"nops={rep['vliw']['nop_density']:.0%}")
    print(f"bubble: ramp={b['ramp']:.1%} schedule_gap={b['schedule_gap']:.1%} "
          f"spill_tax={b['spill_tax']:.1%} unaccounted={b['unaccounted']}")
    s = rep["sol"]
    print(f"SOL: slot={s['slot']} mac={s['mac']} ddr={s['ddr']} bound={s['bound']}")
    r = rep["roofline"]
    if r:
        print(f"roofline: {r['ops_per_byte']} ops/byte -> {r['ops_per_cycle']} ops/cyc "
              f"(roof {r['roof']}, {r['distance']}x)")
    for w in rep["warnings"]:
        print(f"  [{w['code']}] {w.get('detail','')}")


def _cmd_schedule(args: argparse.Namespace) -> int:
    try:
        rep = sched.schedule(args.source, trip_count=args.trip_count,
                             include_bundles=args.bundles)
    except ImportError:
        print("xdna-sched: artlite (measure_ii) not importable; run with the artlite venv", file=sys.stderr)
        return 3
    except RuntimeError as exc:
        print(f"xdna-sched: {exc}", file=sys.stderr)
        return 4
    errors = _validate(rep, "xdna.sched.v1.json")
    if errors and not args.no_validate:
        for e in errors:
            print(f"xdna-sched: schema: {e}", file=sys.stderr)
        return 5
    _emit(rep, args.json, _print_sched, no_print=args.no_print)
    return 0


def _cmd_buffers(args: argparse.Namespace) -> int:
    rep = buffers.analyze(args.mlir, bandwidth_gbps=args.bandwidth)
    errors = _validate(rep, "xdna.buffers.v1.json")
    if errors and not args.no_validate:
        for e in errors:
            print(f"xdna-sched: schema: {e}", file=sys.stderr)
        return 5
    _emit(rep, args.json, _print_buffers, no_print=args.no_print)
    return 0


def _print_buffers(rep: dict) -> None:
    src = rep["source"]
    ll = rep["little_law"]
    print(f"{src['fifos']} object FIFO(s) over {src['tiles']} tile(s); "
          f"in flight {rep['total_in_flight_bytes'] / 1024:.1f} KiB")
    for col in ll["per_column"][:8]:
        print(f"  column {col['column']}: {col['streams']} fifos, {col['in_flight_bytes'] / 1024:.1f} KiB "
              f"-> covers {col['coverable_latency_us']:.2f} us at {col['bandwidth_share_gbps']:.1f} GB/s")
    for need in ll["needed"]:
        print(f"  needs {need['bytes_needed_per_column']:.0f} B/column to cover "
              f"{need['latency_us']:.1f} us")
    for w in rep["warnings"]:
        print(f"  [{w['code']}] {w['detail']}")


def _cmd_traffic(args: argparse.Namespace) -> int:
    rep = traffic.analyze(args.mlir, args.counters, necessary_bytes=args.necessary,
                          dispatches=args.dispatches, bds_per_dispatch=args.bds_per_dispatch,
                          object_bytes=args.object_bytes)
    errors = _validate(rep, "xdna.traffic.v1.json")
    if errors and not args.no_validate:
        for e in errors:
            print(f"xdna-sched: schema: {e}", file=sys.stderr)
        return 5
    _emit(rep, args.json, _print_traffic, no_print=args.no_print)
    return 0


def _print_traffic(rep: dict) -> None:
    src = rep["source"]
    print(f"{src['design_bds']} descriptor(s) in the design, {src['shim_fifos']} shim FIFO(s)")
    for c in rep["channels"]:
        print(f"  {c['channel']}: {c['bds']} BD(s) x {c['object_bytes']} B = {c['bytes']} B "
              f"({c['object_source']})")
    print(f"moved {rep['total_moved_bytes']} B, design {rep.get('design_bytes_per_dispatch')} B"
          + (f", amplification {rep['amplification']:.3f}" if rep.get("amplification") else ""))
    for w in rep["warnings"]:
        print(f"  [{w['code']}] {w['detail']}")


def _cmd_analyze(args: argparse.Namespace) -> int:
    try:
        if args.sched == "-":
            rep = json.load(sys.stdin)
            path = "<stdin>"
        else:
            path = args.sched
            with open(path, "r", encoding="utf-8") as f:
                rep = json.load(f)
    except Exception as exc:
        print(f"xdna-sched analyze: {exc}", file=sys.stderr)
        return 6
    try:
        out = analysis.analyze(rep,
                               bytes_moved=args.bytes, ops=args.ops, macs=args.macs,
                               measured_cycles=args.measured_cycles, calls=args.calls,
                               dtype=args.dtype,
                               sched_path=path)
    except ValueError as exc:
        print(f"xdna-sched analyze: {exc}", file=sys.stderr)
        return 2
    errors = _validate(out, "xdna.analysis.v1.json")
    if errors and not args.no_validate:
        for e in errors:
            print(f"xdna-sched analyze: schema: {e}", file=sys.stderr)
        return 5
    _emit(out, args.json, _print_analysis, no_print=args.no_print)
    return 0


def _cmd_txn(args: argparse.Namespace) -> int:
    try:
        out = txn.diff(args.a, args.b, include_elf=args.include_elf, text_diff=args.diff)
    except Exception as exc:
        print(f"xdna-sched txn: {exc}", file=sys.stderr)
        return 6

    def human(rep: dict) -> None:
        print(f"a: {rep['a']}")
        print(f"b: {rep['b']}")
        print(f"equal: {rep['equal']}  changed={rep['counts']['changed']} "
              f"only_a={len(rep['only_a'])} only_b={len(rep['only_b'])}")
        for k in ("only_a", "only_b", "changed"):
            for rel in rep[k]:
                print(f"  {k}: {rel}")
        for rel, d in rep.get("diffs", {}).items():
            print(f"\n--- {rel}\n{d}")

    _emit(out, args.json, human, no_print=args.no_print)
    return 0 if out["equal"] or args.json else 1


def _cmd_asm(args: argparse.Namespace) -> int:
    try:
        text = Path(args.source).read_text(encoding="utf-8", errors="replace")
        out = asm.stats(text)
    except ImportError:
        print("xdna-sched asm: artlite (measure_ii) not importable", file=sys.stderr)
        return 3
    except Exception as exc:
        print(f"xdna-sched asm: {exc}", file=sys.stderr)
        return 6

    def human(rep: dict) -> None:
        print(f"{rep['instructions']} instructions, {rep['nops']} nops ({rep['nop_density']:.0%})")
        print("slots: " + " ".join(f"{k}={v}" for k, v in rep["slots"].items()))
        print("ports: " + " ".join(f"{k}={v}" for k, v in rep["ports"].items() if v))

    _emit(out, args.json, human, no_print=args.no_print)
    return 0


def _cmd_machine(args: argparse.Namespace) -> int:
    data = machine.load()
    if args.json:
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        print(f"{data['name']}: {data['clock_hz']/1e9:.2f} GHz, "
              f"int8 {data['mac_per_cycle_per_core']['int8']} MAC/cyc/core")
        print("bytes/cycle: " + ", ".join(f"{k}={v}" for k, v in data["bytes_per_cycle"].items()))
        print("measured: " + ", ".join(data.get("measured", [])))
        print("spec: " + ", ".join(data.get("spec", [])))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="xdna-sched", description="XDNA static schedule/VLIW/bubble analysis (M0)")
    p.add_argument("--version", action="version", version=f"xdna-sched {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("schedule", help="measure one kernel source")
    s.add_argument("source")
    s.add_argument("--trip-count", type=int, default=32)
    s.add_argument("--bundles", action="store_true", help="include per-bundle VLIW rows")
    s.add_argument("--json", help="write JSON here ('-' for stdout)")
    s.add_argument("--no-print", action="store_true")
    s.add_argument("--no-validate", action="store_true")
    s.set_defaults(func=_cmd_schedule)

    b = sub.add_parser("buffers", help="in-flight depth / Little's law from a placed design MLIR")
    b.add_argument("mlir")
    b.add_argument("--bandwidth", type=float, help="GB/s to apply Little's law at")
    b.add_argument("--json")
    b.add_argument("--no-print", action="store_true")
    b.add_argument("--no-validate", action="store_true")
    b.set_defaults(func=_cmd_buffers)

    tr = sub.add_parser("traffic", help="shim bytes moved vs the design's descriptors (amplification)")
    tr.add_argument("mlir")
    tr.add_argument("counters", help="the shim counters JSON written by `xdna-prof counters --section traffic`")
    tr.add_argument("--dispatches", type=int, help="dispatches the counters cover (for per-dispatch bytes)")
    tr.add_argument("--necessary", type=int, help="algorithmically necessary bytes, to report amplification against")
    tr.add_argument("--bds-per-dispatch", type=int,
                    help="measured steady-state BD count per dispatch (counters, --sample-every 1)")
    tr.add_argument("--object-bytes", type=int, help="bytes one BD moves (default: the largest in the design)")
    tr.add_argument("--json")
    tr.add_argument("--no-print", action="store_true")
    tr.add_argument("--no-validate", action="store_true")
    tr.set_defaults(func=_cmd_traffic)

    a = sub.add_parser("analyze", help="VLIW/bubble/SOL from a sched JSON")
    a.add_argument("sched", help="xdna.sched/v1 JSON ('-' for stdin)")
    a.add_argument("--bytes", type=int)
    a.add_argument("--ops", type=int)
    a.add_argument("--macs", type=int)
    a.add_argument("--measured-cycles", type=int)
    a.add_argument("--calls", type=int, default=1, help="kernel calls per measured window set (default 1)")
    a.add_argument("--dtype", choices=("int8", "bf16"), default="int8")
    a.add_argument("--json", help="write JSON here ('-' for stdout)")
    a.add_argument("--no-print", action="store_true")
    a.add_argument("--no-validate", action="store_true")
    a.set_defaults(func=_cmd_analyze)

    t = sub.add_parser("txn", help="content-hash diff of two build dirs")
    t.add_argument("a")
    t.add_argument("b")
    t.add_argument("--include-elf", action="store_true")
    t.add_argument("--diff", action="store_true", help="also emit unified text diffs")
    t.add_argument("--json")
    t.add_argument("--no-print", action="store_true")
    t.set_defaults(func=_cmd_txn)

    m = sub.add_parser("asm", help="approximate slot/port mix of a .s file")
    m.add_argument("source")
    m.add_argument("--json")
    m.add_argument("--no-print", action="store_true")
    m.set_defaults(func=_cmd_asm)

    mc = sub.add_parser("machine", help="print pinned machine constants")
    mc.add_argument("--json", action="store_true")
    mc.set_defaults(func=_cmd_machine)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
