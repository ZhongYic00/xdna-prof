"""``xdna-prof`` (M1): counters via the artlite profiling adapter.

Usage:
  xdna-prof sections
  xdna-prof counters --section window --tiles 32 --sample-every 10 --dry-run
  xdna-prof counters --section window --tiles 32 --sample-every 10 --out p.json -- <cmd>

The adapter is deliberately thin: it sets the documented ``ARTLITE_PROFILE_*``
environment, runs the command and parses the Chromium JSON the runtime writes.
No counter register is touched from this process, so the device safety rules
stay in the runtime (and in ``AGENTS.md``).
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from xdna_prof import schema
from xdna_pti import __version__, metrics

_SCHEMAS = Path(__file__).resolve().parents[1] / "xdna_prof" / "schemas"


def _validate(obj: dict) -> list[str]:
    with (_SCHEMAS / "xdna.prof.v1.json").open("r", encoding="utf-8") as f:
        sch = json.load(f)
    return schema.validate(obj, sch)


def _human(rep: dict) -> None:
    p = rep["plan"]
    print(f"section {p['section']}: {len(p['pairs'])} pair(s), {p['tiles']} tiles, "
          f"every {p['sample_every']} dispatch")
    print(f"overhead: {p['per_sample_us']:.0f} us/sample, {p['per_dispatch_us']:.0f} us/dispatch"
          + (f", {p['total_us']:.0f} us total" if p['total_us'] else "")
          + (f" (read {p['read_us']:.0f} us/read, host tracks {p['host_track_us']:.0f} us)"
             if p.get('host_track_us') else f" (read {p['read_us']:.0f} us/read)"))
    if rep["mode"] == "plan":
        print("mode: plan (dry run; nothing executed)")
    else:
        print(f"run: rc={rep['run']['returncode']} samples={rep['run']['samples']} "
              f"metrics={len(rep['metrics'])} files={len(rep['run']['files'])}")
        host = {h["name"]: h["value"] for h in rep.get("host", [])}
        if host:
            print("host: " + ", ".join(f"{k}={v:g}" for k, v in host.items()))
        d = rep.get("derived", {})
        if d.get("window_count"):
            print(f"window: {d['window_cycles']} cycles over {d['window_count']} window(s), "
                  f"avg {d['avg_cycles_per_window']} cycles/window")
        for k, v in (d.get("level_cycles") or {}).items():
            print(f"level: {k} = {v} cycles-high (whole dispatch, not the window)")
    for w in rep["warnings"]:
        print(f"  [{w['code']}] {w.get('detail','')}")


def _emit(rep: dict, out: str | None, *, no_print: bool) -> int:
    errors = _validate(rep)
    if errors:
        for e in errors:
            print(f"xdna-prof: schema: {e}", file=sys.stderr)
        return 5
    if out == "-":
        print(json.dumps(rep, indent=2, sort_keys=True))
        return 0
    if out:
        Path(out).write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not no_print:
        _human(rep)
    return 0


def _cmd_sections(args: argparse.Namespace) -> int:
    for p in sorted(metrics._SECTION_DIR.glob("*.json")):
        sec = metrics.load_section(p.stem)
        print(f"{sec['name']:<8} {len(sec['pairs'])} pairs  {', '.join(sec['pairs'])}")
        print(f"         {sec.get('description','')}")
    return 0


def _cmd_counters(args: argparse.Namespace) -> int:
    try:
        section = metrics.load_section(args.section)
        host_tracks = not args.no_host_tracks
        plan = metrics.plan(section, tiles=args.tiles, sample_every=args.sample_every,
                            budget_us=args.budget_us, dispatches=args.dispatches,
                            host_tracks=host_tracks, read_us=args.read_us)
    except (FileNotFoundError, ValueError) as exc:
        print(f"xdna-prof: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        rep = metrics.report(section=section, plan_obj=plan, command=None, returncode=None,
                             out_dir="(dry-run)", parsed=[], mode="plan", host_tracks=host_tracks,
                             extra_warnings=[{"code": "I_DRY_RUN", "detail": "no command executed"}])
        return _emit(rep, args.out, no_print=args.no_print)

    command = args.command
    if not command:
        print("xdna-prof: give a command after --", file=sys.stderr)
        return 2
    out_dir = Path(args.profile_dir) if args.profile_dir else Path(tempfile.mkdtemp(prefix="xdna-prof-"))
    try:
        rc, parsed = metrics.run_command(command, out_dir=out_dir, section=section,
                                         sample_every=args.sample_every, timeout_s=args.timeout,
                                         host_tracks=host_tracks, read_us=args.read_us)
    except FileNotFoundError as exc:
        print(f"xdna-prof: {exc}", file=sys.stderr)
        return 6
    except Exception as exc:  # timeout, etc.
        print(f"xdna-prof: command failed: {exc}", file=sys.stderr)
        return 6

    rep = metrics.report(section=section, plan_obj=plan, command=command, returncode=rc,
                         out_dir=out_dir, parsed=parsed, host_tracks=host_tracks)
    code = _emit(rep, args.out, no_print=args.no_print)
    if code:
        return code
    if not parsed:
        return 6
    return 0 if rc == 0 else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="xdna-prof", description="XDNA counters (M1, artlite adapter)")
    p.add_argument("--version", action="version", version=f"xdna-prof {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("sections", help="list built-in counter sections")
    s.set_defaults(func=_cmd_sections)

    c = sub.add_parser("counters", help="collect hardware counters around a command")
    c.add_argument("--section", default="window")
    c.add_argument("--tiles", type=int, default=32, help="tiles the design has (for the budget)")
    c.add_argument("--sample-every", type=int, default=10)
    c.add_argument("--budget-us", type=float, default=None, help="warn when readback exceeds this per dispatch")
    c.add_argument("--dispatches", type=int, default=None, help="estimate the total readback")
    c.add_argument("--dry-run", action="store_true")
    c.add_argument("--profile-dir", default=None)
    c.add_argument("--timeout", type=float, default=None)
    c.add_argument("--read-us", type=float, default=20.0,
                   help="cost per counter read (documented 20 us; measured ~60 us on this host)")
    c.add_argument("--no-host-tracks", action="store_true",
                   help="skip the H-clock/busy host tracks (3.7 ms/query here; counters only)")
    c.add_argument("--out", help="JSON path ('-' for stdout)")
    c.add_argument("--no-print", action="store_true")
    c.add_argument("command", nargs=argparse.REMAINDER,
                   help="command after -- ; example: -- python -m pytest tests/...")
    c.set_defaults(func=_cmd_counters)

    args = p.parse_args(argv)
    if getattr(args, "command", None) and args.command and args.command[0] == "--":
        args.command = args.command[1:]
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
