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

from xdna_prof import schema, traffic
from xdna_pti import __version__, adapter, dispatch, metrics, phases, pmode, shim, split, timeline, trace, viz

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


def _cmd_pmode(args: argparse.Namespace) -> int:
    res = pmode.configure(args.mode, use_pkexec=not args.no_pkexec)
    print(res.output)
    return 0 if res.ok else 1


def _cmd_trace(args: argparse.Namespace) -> int:
    command = [a for a in args.command if a != "--"]
    if not command:
        print("xdna-prof trace: give a command after --", file=sys.stderr)
        return 2
    out_dir = Path(args.profile_dir) if args.profile_dir else trace.default_out_dir()
    config = {"trace_size": args.size, "tiles": args.tiles, "rotate": args.rotate}
    parsed, rc, warnings = [], 0, []
    try:
        if args.rotate > 1:
            if args.worker_count:
                per = max(1, (args.worker_count + args.rotate - 1) // args.rotate)
                groups = [f"skip:{i * per}:first:{per}" for i in range(args.rotate)]
            elif args.tile_list:
                # one groups per '|': e.g. "0,2;1,2|2,2;3,2"
                groups = [g for g in args.tile_list.split("|") if g]
            else:
                print("xdna-prof trace: --rotate needs --worker-count or --tile-list", file=sys.stderr)
                return 2
            for i, grp in enumerate(groups):
                if not grp:
                    continue
                rc_i, files = trace.run(command, size=args.size, tiles=grp, out_dir=out_dir,
                                        timeout_s=args.timeout, lateral=args.lateral,
                                        distribute=args.distribute)
                rc = rc or rc_i
                if files:
                    parsed.append(trace.load(files[-1]))
                else:
                    warnings.append({"code": "W_NO_TRACE", "detail": f"rotate group {i}: no JSON"})
        else:
            rc, files = trace.run(command, size=args.size, tiles=args.tiles, out_dir=out_dir,
                                  timeout_s=args.timeout, lateral=args.lateral,
                                  distribute=args.distribute)
            if files:
                parsed.append(trace.load(files[-1]))
            else:
                warnings.append({"code": "W_NO_TRACE", "detail": f"no JSON under {out_dir}"})
    except Exception as exc:
        print(f"xdna-prof trace: {exc}", file=sys.stderr)
        return 6

    rep = trace.report(parsed, command=command, returncode=rc, out_dir=out_dir,
                       config=config, meta=trace.load_meta(trace.meta_path(out_dir)),
                       warnings=warnings)
    with (_SCHEMAS / "xdna.trace.v1.json").open("r", encoding="utf-8") as f:
        errors = schema.validate(rep, json.load(f))
    if errors:
        for e in errors:
            print(f"xdna-prof trace: schema: {e}", file=sys.stderr)
        return 5
    if args.out == "-":
        print(json.dumps(rep, indent=2, sort_keys=True))
        return 0
    if args.out:
        Path(args.out).write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.perfetto:
        Path(args.perfetto).write_text(json.dumps(trace.to_perfetto(rep)) + "\n", encoding="utf-8")
    if not args.no_print:
        s = rep["summary"]
        print(f"trace: runs={rep['run']['runs']} tiles={len(rep['tiles'])} windows={s['count']} "
              f"min/median/max={s['min']}/{s['median']}/{s['max']} cycles")
        c = rep["clock"]
        print(f"clock: {c['source']} @ {c['hz']} Hz, confidence={c['confidence']}"
              + (f", drift {c.get('drift_us')} us" if c.get("drift_us") is not None else ""))
        for w in rep["warnings"]:
            print(f"  [{w['code']}] {w.get('detail','')}")
    return 0 if rep["summary"]["count"] else 6


def _cmd_ext(args: argparse.Namespace) -> int:
    """Run a command with the external profiling adapter installed (artlite unmodified)."""
    env = {}
    mode = args.mode
    if mode:
        env["ARTLITE_PROFILE"] = mode
    for flag, name in (("counters", "ARTLITE_PROFILE_COUNTERS"), ("tiles", "ARTLITE_PROFILE_TILES"),
                       ("events", "ARTLITE_PROFILE_EVENTS"), ("size", "ARTLITE_PROFILE_TRACE_SIZE"),
                       ("sample_every", "ARTLITE_PROFILE_SAMPLE_EVERY"), ("dir", "ARTLITE_PROFILE_DIR"),
                       ("win", "XDNA_PROFILE_WIN")):
        value = getattr(args, flag, None)
        if value is not None:
            env[name] = str(value)
    if args.count_windows:
        env["XDNA_PROFILE_COUNT_WINDOWS"] = "1"
    if args.no_prelower:
        env["XDNA_PROFILE_NO_PRELOWER"] = "1"
    if args.share_col is not None:
        env["XDNA_PROFILE_SHARE_COL"] = str(args.share_col)
    if args.share_endpoints:
        env["XDNA_PROFILE_SHARE_ENDPOINTS"] = "1"
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("xdna-prof ext: no command (use: xdna-prof ext [opts] -- <cmd...>)", file=sys.stderr)
        return 2
    return adapter.run(command, env=env)


def _discover_sources(out_dir: Path) -> tuple[list[Path], Path | None, Path | None]:
    """(shim files, memtile file, design) an adapter run left in ``out_dir``."""
    shim_files = sorted(out_dir.glob("*_sh_counters.json"))
    mt_files = sorted(out_dir.glob("*_mt_counters.json"))
    design = None
    manifest = out_dir / "adapter_sources.json"
    if manifest.exists():
        try:
            data = json.loads(manifest.read_text())
            designs = [Path(p["design"]) for p in data.get("programs", []) if p.get("design")]
            if len(designs) == 1 and designs[0].exists():
                design = designs[0]
        except (OSError, ValueError, KeyError):
            design = None
    return shim_files, (mt_files[0] if mt_files else None), design


def _cmd_split(args: argparse.Namespace) -> int:
    """One traffic table: the shim's per-stream split joined with the memtile's bytes."""
    if args.run:
        command = args.command
        if command and command[0] == "--":
            command = command[1:]
        if not command:
            print("xdna-prof traffic-split: --run needs a command after --", file=sys.stderr)
            return 2
        out_dir = Path(args.dir) if args.dir else Path(tempfile.mkdtemp(prefix="xdna-split-"))
        env = {"ARTLITE_PROFILE": "counters"}
        if args.counters:
            env["ARTLITE_PROFILE_COUNTERS"] = args.counters
        if args.tiles:
            env["ARTLITE_PROFILE_TILES"] = args.tiles
        if args.sample_every:
            env["ARTLITE_PROFILE_SAMPLE_EVERY"] = str(args.sample_every)
        env["ARTLITE_PROFILE_DIR"] = str(out_dir)
        rc = adapter.run(command, env=env)
        shim_files, mt, design = _discover_sources(out_dir)
        if not shim_files or design is None:
            print(f"xdna-prof traffic-split: the run left {len(shim_files)} shim counters file(s) "
                  f"and design={design} in {out_dir}", file=sys.stderr)
            return 6
        args.shim = [str(p) for p in shim_files]
        args.memtile = str(mt) if mt else None
        args.design = str(design)
        if rc != 0:
            print(f"xdna-prof traffic-split: the profiled command exited {rc}", file=sys.stderr)
    necessary = {}
    for item in (args.necessary or "").split(","):
        item = item.strip()
        if not item:
            continue
        stream, _, value = item.partition("=")
        try:
            necessary[stream.strip()] = int(float(value))
        except ValueError:
            print(f"xdna-prof traffic-split: --necessary wants A=4597608960 (got {item!r})",
                  file=sys.stderr)
            return 2
    calibrate = {}
    for item in (args.calibrate or "").split(","):
        item = item.strip()
        if not item:
            continue
        stream, _, value = item.partition("=")
        try:
            calibrate[stream.strip()] = int(float(value))
        except ValueError:
            print(f"xdna-prof traffic-split: --calibrate wants A=BYTES (got {item!r})", file=sys.stderr)
            return 2
    rep = split.analyze(args.shim, args.design, memtile_counters=args.memtile,
                        necessary=necessary or None, calibrate=calibrate or None,
                        memtile_stream=args.memtile_stream, wrap_threshold=args.wrap_threshold,
                        skip_first=args.skip_first)
    with (_SCHEMAS / "xdna.split.v1.json").open("r", encoding="utf-8") as f:
        errors = schema.validate(rep, json.load(f))
    if errors:
        for e in errors:
            print(f"xdna-prof traffic-split: schema: {e}", file=sys.stderr)
        return 5
    if args.out and args.out != "-":
        Path(args.out).write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    if args.viz:
        Path(args.viz).write_text(json.dumps(viz.split_bars(rep), indent=2, sort_keys=True) + "\n")
    if args.viz_series:
        Path(args.viz_series).write_text(
            json.dumps(viz.split_series(rep), indent=2, sort_keys=True) + "\n")
    if not args.no_print:
        print(f"{'stream':>6} {'dir':>5} {'ch':>3} {'granular':>9} {'shim events/dispatch':>21} "
              f"{'bytes/dispatch':>15} {'necessary':>14} {'amp':>7} {'source':>18}")
        for row in rep["streams"]:
            events = row.get("events") or []
            shown = ", ".join(str(v) for v in events[:4]) + ("..." if len(events) > 4 else "")
            nbytes = row.get("bytes_median")
            need = row.get("necessary")
            amp = row.get("amplification")
            print(f"{row.get('stream') or '-':>6} {row['direction']:>5} {row['channel']:>3} "
                  f"{row['granularity']:>9} {shown:>21} "
                  f"{(nbytes if nbytes is not None else '-'):>15} "
                  f"{(need if need is not None else '-'):>14} "
                  f"{(amp if amp is not None else '-'):>7} {str(row.get('source') or '-'):>18}")
        for w in rep["warnings"]:
            print(f"  [{w['code']}] {w['detail']}")
    else:
        print(json.dumps(rep, indent=2, sort_keys=True))
    return 0


def _cmd_shim(args: argparse.Namespace) -> int:
    """Shim counters + the design -> per-stream, per-channel traffic split."""
    bd_bytes = {}
    for item in (args.bd_bytes or "").split(","):
        item = item.strip()
        if not item:
            continue
        stream, _, value = item.partition("=")
        try:
            bd_bytes[stream.strip()] = int(value)
        except ValueError:
            print(f"xdna-prof shim: --bd-bytes wants A=9280,C=128 (got {item!r})", file=sys.stderr)
            return 2
    calibrate = {}
    for item in (args.calibrate or "").split(","):
        item = item.strip()
        if not item:
            continue
        stream, _, value = item.partition("=")
        try:
            calibrate[stream.strip()] = int(float(value))
        except ValueError:
            print(f"xdna-prof shim: --calibrate wants A=4597608960 (got {item!r})", file=sys.stderr)
            return 2
    objects = shim.parse_objects(args.design) if args.design else {}
    rep = shim.analyze(args.counters, args.design, bd_bytes=bd_bytes or None,
                       calibrate=calibrate or None, objects=objects,
                       skip_zero=not args.keep_zero, skip_first=args.skip_first)
    with (_SCHEMAS / "xdna.shim.v1.json").open("r", encoding="utf-8") as f:
        errors = schema.validate(rep, json.load(f))
    if errors:
        for e in errors:
            print(f"xdna-prof shim: schema: {e}", file=sys.stderr)
        return 5
    if args.out and args.out != "-":
        Path(args.out).write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    if not args.no_print:
        print(f"{'dir':>5} {'ch':>3} {'stream':>7} {'granular':>9} {'obj B':>6} "
              f"{'disp':>6} {'events/dispatch':>18} {'bytes/dispatch':>18} {'bytes/completion':>20}")
        for row in rep["channels"]:
            per = row["events"]
            shown = ", ".join(str(v) for v in per[:6]) + ("..." if len(per) > 6 else "")
            nbytes = row.get("bytes_median")
            per_completion = row.get("calibrated_bytes_per_completion")
            granularity = row.get("granularity", "-")
            obj = row.get("object_bytes")
            byt = row.get("bytes") or []
            bshown = (", ".join(str(v) for v in byt[:6]) + ("..." if len(byt) > 6 else "")) if byt else "-"
            print(f"{row['direction']:>5} {row['channel']:>3} {row['stream'] or '-':>7} "
                  f"{granularity:>9} {(obj if obj is not None else '-'):>6} "
                  f"{row['samples']:>6} {shown:>16} {bshown:>18} "
                  f"{(per_completion if per_completion is not None else '-'):>20}")
        if rep["streams"]:
            print(f"{len(rep['streams'])} shim endpoint(s) in the design: "
                  + ", ".join(sorted({f"{s['stream'] or '?'}@{s['direction']}:{s['channel']}"
                                      for s in rep["streams"]})))
        for w in rep["warnings"]:
            print(f"  [{w['code']}] {w['detail']}")
    else:
        print(json.dumps(rep, indent=2, sort_keys=True))
    return 0


def _cmd_memtile(args: argparse.Namespace) -> int:
    """Memtile BD counters -> per-sample bytes / amplification (overlay path)."""
    try:
        rep = traffic.memtile(args.counters, args.object_bytes,
                              necessary_bytes=args.necessary,
                              skip_zero=not args.keep_zero)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"xdna-prof memtile: {exc}", file=sys.stderr)
        return 2
    with (_SCHEMAS / "xdna.memtile_traffic.v1.json").open("r", encoding="utf-8") as f:
        errors = schema.validate(rep, json.load(f))
    if errors:
        for e in errors:
            print(f"xdna-prof memtile: schema: {e}", file=sys.stderr)
        return 5
    if args.json:
        Path(args.json).write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not args.no_print:
        print(f"{'sample':>6} {'ts_us':>12} {'bds':>10} {'bytes':>14} {'amp':>8}")
        for r in rep["samples"]:
            amp = "-" if r["amplification"] is None else f"{r['amplification']:.4f}"
            print(f"{r['sample']:>6} {r['ts_us']:>12.1f} {r['bds']:>10} {r['bytes']:>14} {amp:>8}")
        s_ = rep["summary"]
        print(f"median: bds {s_['median_bds']} bytes {s_['median_bytes']} "
              f"amp {s_['median_amplification']}")
        for w in rep["warnings"]:
            print(f"  [{w['code']}] {w['detail']}")
    return 0


def _cmd_timeline(args: argparse.Namespace) -> int:
    """Upstream artlite.timeline JSON -> xdna.timeline/v1 (+ optional chart)."""
    try:
        rep = timeline.analyze(args.json)
    except (OSError, ValueError) as exc:
        print(f"xdna-prof timeline: {exc}", file=sys.stderr)
        return 2
    with (_SCHEMAS / "xdna.timeline.v1.json").open("r", encoding="utf-8") as f:
        errors = schema.validate(rep, json.load(f))
    if errors:
        for e in errors:
            print(f"xdna-prof timeline: schema: {e}", file=sys.stderr)
        return 5
    if args.out and args.out != "-":
        Path(args.out).write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    if args.viz:
        Path(args.viz).write_text(json.dumps(viz.timeline_classes(rep), indent=2, sort_keys=True) + "\n")
    if not args.no_print:
        for kind in rep["kinds"]:
            label = kind.get("label") or "dispatch"
            if kind.get("variant"):
                label = f"{label} v{kind['variant']}"
            head = (f"{label} on {kind.get('design')}: {kind.get('dispatches')} dispatch(es), "
                    f"{kind.get('samples')} timed")
            if kind.get("discarded"):
                head += f", {kind['discarded']} discarded"
            print(head)
            if kind.get("dispatch_ms") is not None:
                print(f"  dispatch {kind['dispatch_ms']:.3f} ms median, classes sum "
                      f"{kind.get('sum_ms') or 0:.3f} ms, reads {kind.get('read_mb') or 0:.2f} MB "
                      f"({kind.get('array_read_mb') or 0:.2f} MB pushed by the array), port "
                      f"{kind.get('port_ms') or 0:.3f} ms at {kind.get('rate_gbs')} GB/s")
            print(f"  {'class':34s} {'n':>4s} {'ms':>8s} {'us each':>8s} {'issue':>7s} "
                  f"{'wait':>7s} {'read MB':>8s} {'port ms':>8s} {'over ms':>8s}")
            for row in kind["classes"]:
                def f(value, spec):
                    return format(value, spec) if value is not None else "-"
                print(f"  {str(row['class'])[:34]:34s} {row['n']:4d} {f(row['ms'], '.3f'):>8s} "
                      f"{f(row['us_each'], '.1f'):>8s} {f(row['issue_us'], '.1f'):>7s} "
                      f"{f(row['wait_us'], '.1f'):>7s} {f(row['read_mb'], '.2f'):>8s} "
                      f"{f(row['port_ms'], '.3f'):>8s} {f(row['over_ms'], '.3f'):>8s}")
        for w in rep["warnings"]:
            print(f"  [{w['code']}] {w['detail']}")
    else:
        print(json.dumps(rep, indent=2, sort_keys=True))
    return 0


def _cmd_dispatch(args: argparse.Namespace) -> int:
    trep = json.loads(Path(args.trace).read_text())
    prep = json.loads(Path(args.phases).read_text()) if args.phases else None
    rep = dispatch.analyze(trep, prep, warmup=args.warmup)
    with (_SCHEMAS / "xdna.dispatch.v1.json").open("r", encoding="utf-8") as f:
        errors = schema.validate(rep, json.load(f))
    if errors:
        for e in errors:
            print(f"xdna-prof dispatch: schema: {e}", file=sys.stderr)
        return 5
    if args.out and args.out != "-":
        Path(args.out).write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    if not args.no_print:
        print(f"{'dispatch':>8} {'wall_us':>9} {'tax_us':>8} {'wait_us':>9} "
              f"{'windows':>8} {'tiles':>5} {'med_cyc':>8} {'warmup':>6}")
        for r in rep["dispatches"]:
            def f(v, spec=".1f"):
                return format(v, spec) if v is not None else "-"
            print(f"{r['dispatch']:>8} {f(r['wall_us']):>9} {f(r['tax_us']):>8} {f(r['wait_us']):>9} "
                  f"{f(r['windows'], 'd'):>8} {f(r['tiles'], 'd'):>5} {f(r['median_cycles']):>8} "
                  f"{'yes' if r['warmup'] else '':>6}")
        s_ = rep["summary"]
        print(f"median: wall {f(s_['median_wall_us'])} us, tax {f(s_['median_tax_us'])} us, "
              f"windows {f(s_['median_windows'], 'd')}, {f(s_['median_window_cycles'])} cycles/window")
        for w in rep["warnings"]:
            print(f"  [{w['code']}] {w['detail']}")
    else:
        print(json.dumps(rep, indent=2, sort_keys=True))
    return 0


def _cmd_viz(args: argparse.Namespace) -> int:
    try:
        rep = json.loads(Path(args.trace).read_text())
    except Exception as exc:
        print(f"xdna-prof viz: {exc}", file=sys.stderr)
        return 6
    if rep.get("schema") != "xdna.trace/v1":
        print("xdna-prof viz: --trace needs an xdna.trace/v1 report", file=sys.stderr)
        return 2
    if args.kind == "timeline":
        out = viz.trace_timeline(rep)
    elif args.kind == "flame":
        out = viz.trace_flame(rep)
    elif args.kind == "hist":
        out = viz.trace_histogram(rep)
    else:
        print(f"xdna-prof viz: unknown kind {args.kind}", file=sys.stderr)
        return 2
    with (_SCHEMAS / "xdna.viz.v1.json").open("r", encoding="utf-8") as f:
        errors = schema.validate(out, json.load(f))
    if errors:
        for e in errors:
            print(f"xdna-prof viz: schema: {e}", file=sys.stderr)
        return 5
    if args.out == "-":
        print(json.dumps(out, indent=2, sort_keys=True))
    elif args.out:
        Path(args.out).write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not args.no_print:
        print(f"{out['kind']}: {out['title']} -> {args.out}")
    return 0


def _cmd_phases(args: argparse.Namespace) -> int:
    command = [a for a in args.command if a != "--"]
    if not command:
        print("xdna-prof phases: give a command after --", file=sys.stderr)
        return 2
    raw, rc = phases.run(command, timeout_s=args.timeout)
    rep = phases.report(raw, command=command, returncode=rc,
                        warmup_dispatches=args.warmup)
    with (_SCHEMAS / "xdna.phases.v1.json").open("r", encoding="utf-8") as f:
        errors = schema.validate(rep, json.load(f))
    if errors:
        for e in errors:
            print(f"xdna-prof phases: schema: {e}", file=sys.stderr)
        return 5
    if args.out:
        Path(args.out).write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    if not args.no_print:
        phases.print_report(rep)
    return rc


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
    set_res = restore_res = None
    try:
        if args.pmode == "turbo":
            with pmode.turbo(restore_to=args.restore_to, use_pkexec=not args.no_pkexec) as (set_res, holder):
                rc, parsed = metrics.run_command(command, out_dir=out_dir, section=section,
                                                 sample_every=args.sample_every, timeout_s=args.timeout,
                                                 host_tracks=host_tracks)
            restore_res = holder.get("restore")
        else:
            if args.pmode == "default":
                set_res = pmode.configure("default", use_pkexec=not args.no_pkexec)
            rc, parsed = metrics.run_command(command, out_dir=out_dir, section=section,
                                             sample_every=args.sample_every, timeout_s=args.timeout,
                                             host_tracks=host_tracks)
    except FileNotFoundError as exc:
        print(f"xdna-prof: {exc}", file=sys.stderr)
        return 6
    except Exception as exc:  # timeout, etc.
        print(f"xdna-prof: command failed: {exc}", file=sys.stderr)
        return 6

    extra = []
    if set_res is not None:
        extra.append({"code": "I_PMODE", "detail": f"pmode {set_res.requested}: rc={set_res.rc} "
                                                  f"(pkexec={set_res.used_pkexec})"})
        if not set_res.ok:
            extra.append({"code": "W_PMODE", "detail": f"pmode not set: {set_res.output[:200]}"})
    if restore_res is not None and not restore_res.ok:
        extra.append({"code": "W_PMODE_RESTORE", "detail": f"restore failed: {restore_res.output[:200]}"})
    rep = metrics.report(section=section, plan_obj=plan, command=command, returncode=rc,
                         out_dir=out_dir, parsed=parsed, host_tracks=host_tracks,
                         extra_warnings=extra)
    rep["env"]["pmode"] = {
        "requested": args.pmode,
        "set": None if set_res is None else {"rc": set_res.rc, "ok": set_res.ok, "pkexec": set_res.used_pkexec},
        "restored": None if restore_res is None else {"rc": restore_res.rc, "ok": restore_res.ok},
    }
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

    vz = sub.add_parser("viz", help="trace report -> xdna.viz/v1 (chart interface)")
    vz.add_argument("--trace", required=True)
    vz.add_argument("--kind", choices=("timeline", "flame", "hist"), default="timeline")
    vz.add_argument("--out", default="-")
    vz.add_argument("--no-print", action="store_true")
    vz.set_defaults(func=_cmd_viz)

    ext = sub.add_parser("ext", help="run a command with the external profiling adapter "
                                     "(artlite unmodified)")
    ext.add_argument("--mode", choices=["counters", "trace"])
    ext.add_argument("--counters", help="counter specs, e.g. \"m:77:77,core:33:34\"")
    ext.add_argument("--tiles", help="tile selection for counters/trace")
    ext.add_argument("--events", help="trace event names")
    ext.add_argument("--size", type=int, help="trace buffer bytes")
    ext.add_argument("--sample-every", type=int, help="sample every N dispatches")
    ext.add_argument("--dir", help="output directory")
    ext.add_argument("--win", help="kernel event window (applies to models whose win is empty)")
    ext.add_argument("--count-windows", action="store_true",
                     help="parse each dump for an exact per-dispatch window count")
    ext.add_argument("--no-prelower", action="store_true")
    ext.add_argument("--share-col", type=int)
    ext.add_argument("--share-endpoints", action="store_true",
                     help="move each shim tile's out-stream ends onto one S2MM channel so the "
                          "trace has the other (see docs/adapter.md for its current limit)")
    ext.add_argument("command", nargs=argparse.REMAINDER)
    ext.set_defaults(func=_cmd_ext)

    sp = sub.add_parser("traffic-split", help="shim split + memtile bytes -> one traffic table")
    sp.add_argument("--shim", action="append",
                    help="a *_sh_counters.json (repeatable: one per counter channel pair); "
                         "not needed with --run")
    sp.add_argument("--memtile", help="the *_mt_counters.json from the same run")
    sp.add_argument("--design", help="design.mlir (stream map + object sizes); not needed with --run")
    sp.add_argument("--run", action="store_true",
                    help="profile the command after -- first, then analyze what the run left")
    sp.add_argument("--dir", help="output directory for --run (default: a temporary one)")
    sp.add_argument("--counters", help="counter specs for --run, e.g. \"sh:20:20,mt:25:25\"")
    sp.add_argument("--tiles", help="tile selection for --run")
    sp.add_argument("--sample-every", type=int, help="sample every N dispatches for --run")
    sp.add_argument("--viz", help="also write the xdna.viz/v1 bars envelope here")
    sp.add_argument("--viz-series", help="also write the per-dispatch xdna.viz/v1 line envelope")
    sp.add_argument("command", nargs=argparse.REMAINDER)
    sp.add_argument("--necessary", help="bytes the work needed per stream, e.g. A=4597608960")
    sp.add_argument("--calibrate", help="bytes per dispatch measured elsewhere, e.g. X=...")
    sp.add_argument("--memtile-stream", help="input stream the memtile counts belong to")
    sp.add_argument("--wrap-threshold", type=int, default=shim.WRAP_THRESHOLD,
                    help="samples at or above this are counter wraps and are dropped")
    sp.add_argument("--skip-first", type=int, default=0, help="drop the leading (warmup) dispatches")
    sp.add_argument("--out")
    sp.add_argument("--no-print", action="store_true")
    sp.set_defaults(func=_cmd_split)

    sh = sub.add_parser("shim", help="shim counters + design -> per-stream channel split")
    sh.add_argument("--counters", required=True, help="the *_sh_counters.json")
    sh.add_argument("--design", help="design.mlir, to map channels to streams")
    sh.add_argument("--bd-bytes", help="descriptor bytes per stream, e.g. A=9280,C=128")
    sh.add_argument("--calibrate",
                    help="known bytes per dispatch per stream (from the memtile counters or the "
                         "model's byte total), e.g. A=4597608960")
    sh.add_argument("--keep-zero", action="store_true", help="keep all-zero samples")
    sh.add_argument("--skip-first", type=int, default=0,
                    help="drop the leading dispatches (the first one is a warmup: it moves a "
                         "different amount than the steady-state ones)")
    sh.add_argument("--out")
    sh.add_argument("--no-print", action="store_true")
    sh.set_defaults(func=_cmd_shim)

    mt = sub.add_parser("memtile", help="memtile BD counters -> bytes/amplification")
    mt.add_argument("counters", help="*_mt_counters.json from `ext --counters mt:25:25`")
    mt.add_argument("--object-bytes", type=int, required=True,
                    help="bytes one BD moves (the A-stream object, e.g. 9280)")
    mt.add_argument("--necessary", type=int, help="algorithmically necessary bytes")
    mt.add_argument("--keep-zero", action="store_true", help="keep zero samples (prefill gaps)")
    mt.add_argument("--json", help="write the report here")
    mt.add_argument("--no-print", action="store_true")
    mt.set_defaults(func=_cmd_memtile)

    tl = sub.add_parser("timeline", help="upstream artlite.timeline JSON -> xdna.timeline/v1")
    tl.add_argument("--json", required=True,
                    help="the file `python -m artlite.timeline --json FILE -- CMD` wrote")
    tl.add_argument("--viz", help="also write the xdna.viz/v1 bars envelope here")
    tl.add_argument("--out")
    tl.add_argument("--no-print", action="store_true")
    tl.set_defaults(func=_cmd_timeline)

    dv = sub.add_parser("dispatch", help="join a trace and a phases report -> xdna.dispatch/v1 "
                                        "(legacy for overlays; see `timeline`)")
    dv.add_argument("--trace", required=True)
    dv.add_argument("--phases", help="xdna.phases/v1 report for the same run (optional: the trace "
                                     "report already carries the host spans)")
    dv.add_argument("--warmup", type=int, default=0, help="leading dispatches to mark as warmup")
    dv.add_argument("--out")
    dv.add_argument("--no-print", action="store_true")
    dv.set_defaults(func=_cmd_dispatch)

    ph = sub.add_parser("phases", help="host phase accounting -> xdna.phases/v1")
    ph.add_argument("--warmup", type=int, default=1, help="dispatches to exclude as warmup")
    ph.add_argument("--timeout", type=float, default=None)
    ph.add_argument("--out")
    ph.add_argument("--no-print", action="store_true")
    ph.add_argument("command", nargs=argparse.REMAINDER)
    ph.set_defaults(func=_cmd_phases)

    tr = sub.add_parser("trace", help="trace mode -> xdna.trace/v1 (M2)")
    tr.add_argument("--size", type=int, default=262144)
    tr.add_argument("--tiles", default="all")
    tr.add_argument("--rotate", type=int, default=1)
    tr.add_argument("--lateral", action="store_true", help="route the trace to a spare shim column")
    tr.add_argument("--distribute", action="store_true", help="split trace across two S2MM channels")
    tr.add_argument("--worker-count", type=int, default=None,
                    help="with --rotate: total workers, split into skip:M:first:N groups")
    tr.add_argument("--tile-list", default=None, help="col,row;col,row for --rotate")
    tr.add_argument("--profile-dir", default=None)
    tr.add_argument("--timeout", type=float, default=None)
    tr.add_argument("--out")
    tr.add_argument("--perfetto", help="write Chromium JSON for ui.perfetto.dev")
    tr.add_argument("--no-print", action="store_true")
    tr.add_argument("command", nargs=argparse.REMAINDER)
    tr.set_defaults(func=_cmd_trace)

    pm = sub.add_parser("pmode", help="set the NPU power mode (pkexec)")
    pm.add_argument("mode", choices=("turbo", "default", "performance", "balanced", "powersaver"))
    pm.add_argument("--no-pkexec", action="store_true")
    pm.set_defaults(func=_cmd_pmode)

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
    c.add_argument("--pmode", choices=("turbo", "default"), default=None,
                   help="set the NPU power mode via pkexec for this run, restore afterwards")
    c.add_argument("--restore-to", default="default")
    c.add_argument("--no-pkexec", action="store_true")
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
