"""Profile artlite from outside: the adapter installs every hook as a monkeypatch.

artlite already ships the instrumentation *surface* (``ARTLITE_PROFILE=counters|trace``,
``PROFILE_TILES/EVENTS/TRACE_SIZE/SAMPLE_EVERY``, the ``win=`` event windows, the
``win->WIN`` template constant, ``inject_perf_counters``, ``pre_lower_trace``,
``install_iron_hook``).  What it does not do is drive that surface on an **overlay**
design: an overlay dispatches host-built transactions, so the design's runtime sequence
(which holds the counter programming and the trace BD/start broadcast) never executes and
the trace buffer is never appended to the dispatch.  That is the gap this module fills
from outside, with artlite unmodified:

============================  ============================================================
hook                          reason
============================  ============================================================
``build._write_design``       pick a shim column whose two out-streams share an S2MM
                              channel (a trace needs the other one), then always run the
                              trace flow insertion -- the sequence must carry the BD and
                              the task push for the host to replay
``ArtcOperator._attach``      parse ``design.mlir`` into the replayable setup (head /
                              arm / tail writes, trace BD, task push), stored on the op
``overlay.Sequence.__init__``  emit the setup's per-transaction head writes (counter
                              programming, trace start) beside the design's own tile writes
``_native.Kernel.dispatch``   arm the trace once, append the trace buffer to the argument
                              list, dump after every dispatch, sample the counters, and
                              time the host phases
``_native.Buffer.sync_*``     the h2d / d2h segments of the host phases
``decode.protocol.WINS``      let ``XDNA_PROFILE_WIN`` set the window of models whose
                              ``win`` argument is empty (no model-specific code)
============================  ============================================================

Everything it reads comes from ``design.mlir``, the profile configuration and the
instrumented run itself: no model name, shape or result is assumed.  The env-var names it
honours are artlite's own (``ARTLITE_PROFILE*``) plus ``XDNA_PROFILE_*`` for the extras
this module adds.

Usage: ``xdna-prof ext [options] -- <command>`` runs ``<command>`` with the adapter
installed (through a ``sitecustomize`` file on ``PYTHONPATH``, so an interpreter that
artlite starts itself is covered too).
"""

from __future__ import annotations

import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Iterable, NamedTuple

# ---------------------------------------------------------------------------------------
# state


class _Program(NamedTuple):
    """Per-program adapter state (the program is the unit artlite builds and dispatches)."""

    prog: Any
    work_dir: str
    trace_raw: Any = None
    armed: bool = False
    seq: int = 0
    dumps: tuple = ()
    windows_total: int = 0


STATE: dict[str, Any] = {
    "installed": False,
    "programs": {},           # id(program) -> _Program
    "kernels": {},            # id(kernel) -> program
    "hooks": [],              # the (module, attribute) pairs that were replaced
    "checks": [],             # self-check results
    "phases": [],             # per-dispatch host segments
    "dispatch": 0,
    "h2d": [], "d2h": [],     # bytes moved by the syncs inside the current dispatch
    "recursion": False,
    "share_col": None,
    "cwd": os.getcwd(),
}


def _cfg():
    """artlite's own profile configuration (parsed from ``ARTLITE_PROFILE*``)."""
    from artlite import profiling

    return profiling.get_config()


def _env_flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() not in ("", "0", "off", "false", "no")


def _env_int(name: str) -> int | None:
    raw = os.environ.get(name)
    return int(raw) if raw not in (None, "") else None


# ---------------------------------------------------------------------------------------
# design.mlir parsing: the operations an overlay has to replay


def _sequence_ops(mlir_text: str) -> list[tuple]:
    """The runtime sequence's replayable operations: tile register writes, the trace sink's
    BD/address patch, and the data tasks (as boundaries)."""
    lines = mlir_text.split("\n")
    start = next((i for i, line in enumerate(lines) if "aie.runtime_sequence(" in line), None)
    if start is None:
        return []
    depth, end = 0, len(lines) - 1
    for i in range(start, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        if i > start and depth <= 0:
            end = i
            break
    constants: dict[str, int] = {}
    ops: list[tuple] = []
    number = r"-?\d+"
    write = re.compile(r"aiex\.npu\.write32\((%\S+), (%\S+)\) \{column = (\d+) : i32, row = (\d+) : i32\}")
    mask = re.compile(r"aiex\.npu\.maskwrite32\((%\S+), (%\S+), (%\S+)\) \{column = (\d+) : i32, "
                      r"row = (\d+) : i32\}")
    bd = re.compile(r"aiex\.npu\.writebd \{(.*)\}")
    from artlite import txn

    queues = {(int(addr) & 0xFFFFF): (direction, channel)
              for direction in (txn.S2MM, txn.MM2S) for channel, addr in enumerate(txn.QUEUE[direction])}
    for line in lines[start:end + 1]:
        text = line.strip()
        found = re.match(rf"(%\S+) = arith\.constant ({number}) : i\d+", text)
        if found:
            constants[found.group(1)] = int(found.group(2))
            continue

        def value(token: str) -> int | None:
            token = token.strip()
            if token in constants:
                return constants[token]
            return int(token) if re.fullmatch(number, token) else None

        m = write.search(text)
        if m:
            addr, val = value(m.group(1)), value(m.group(2))
            if addr is not None and val is not None:
                ops.append(("write", int(m.group(3)), int(m.group(4)), addr, val))
            continue
        m = mask.search(text)
        if m:
            addr, val, msk = value(m.group(1)), value(m.group(2)), value(m.group(3))
            if None not in (addr, val, msk):
                ops.append(("mask", int(m.group(4)), int(m.group(5)), addr, val, msk))
            continue
        m = bd.search(text)
        if m:
            attrs = dict(re.findall(r"(\w+) = (\d+)(?: : i32)?", m.group(1)))
            ops.append(("bd", {k: int(v) for k, v in attrs.items()}))
            continue
        if "aiex.dma_start_task" in text or "aiex.task_" in text:
            ops.append(("task",))
            continue
        if "aie.dma_bd" in text:
            # (a data transfer: its BD configuration is preceded by a task; the boundary that
            # matters is the start, recorded above)
            continue
        m = re.search(r"aiex\.npu\.push_queue\((%\S+), (%\S+), (%\S+)\) \{column = (\d+) : i32, "
                      r"direction = (\d+) : i32, channel = (\d+) : i32, bd_id = (\d+) : i32\}", text)
        if m:
            ops.append(("push", int(m.group(4)), int(m.group(5)), int(m.group(6)), int(m.group(7))))
            continue
        if "aie.runtime_sequence" in text or text in ("}", ""):
            continue
        if "aiex.npu.sync(" in text or "aiex.npu.done" in text:
            ops.append(("done",))
    del queues
    return ops


class Setup(NamedTuple):
    """What an overlay has to replay: per-transaction head writes, the one-shot arming
    (trace BD + task push), and the stop writes after the data tasks."""

    head: tuple = ()
    tail: tuple = ()
    arm: tuple = ()
    bd: tuple | None = None      # (column, bd id, bytes, packet id)
    push: tuple | None = None    # (column, direction, channel, bd id)


def parse_setup(mlir_text: str) -> Setup | None:
    """The replayable setup of a design (``Setup``); None when its sequence holds none."""
    ops = _sequence_ops(mlir_text)
    if not ops:
        return None
    first_task = next((i for i, op in enumerate(ops) if op[0] == "task"), len(ops))
    last_data = max((i for i, op in enumerate(ops) if op[0] in ("task", "done")), default=-1)
    bd_index = next((i for i, op in enumerate(ops) if op[0] == "bd"), None)
    push_index = next((i for i, op in enumerate(ops) if op[0] == "push"), None)
    if bd_index is None or push_index is None or push_index > first_task:
        head = tuple(op for op in ops[:first_task] if op[0] in ("write", "mask"))
        tail = tuple(op for op in ops[last_data + 1:] if op[0] in ("write", "mask"))
        return Setup(head=head, tail=tail) if head or tail else None
    arm = tuple(op for op in ops[bd_index:push_index + 1] if op[0] in ("write", "mask"))
    head = tuple(op for op in ops[:bd_index] if op[0] in ("write", "mask"))
    head += tuple(op for op in ops[push_index + 1:first_task] if op[0] in ("write", "mask"))
    tail = tuple(op for op in ops[last_data + 1:] if op[0] in ("write", "mask"))
    attrs = ops[bd_index][1]
    column = int(attrs.get("column", 0))
    bd = (column, int(attrs.get("bd_id", 15)), int(attrs.get("buffer_length", 0)),
          int(attrs.get("packet_id", 0)) if attrs.get("enable_packet") else None)
    push_op = ops[push_index]
    return Setup(head=head, tail=tail, arm=arm, bd=bd, push=(push_op[1], push_op[2], push_op[3], push_op[4]))


def emit_tile_write(t, write: tuple) -> None:
    """One parsed tile register write into a transaction under construction."""
    from artlite import txn

    if write[0] == "write":
        _, col, row, addr, val = write
        t.write32(txn.tile_address(col, row, addr), val)
    else:
        _, col, row, addr, val, msk = write
        t.maskwrite32(txn.tile_address(col, row, addr), val, msk)


# ---------------------------------------------------------------------------------------
# the trace needs a free shim S2MM channel: share one column's two out-streams


def share_s2mm(mlir_text: str, cols: Iterable[int]) -> tuple[str, int]:
    """Unpin the shim S2MM ends of the columns' out-stream object FIFOs and let each pair
    share a channel, so the trace overlay finds one free for its egress."""
    cols = set(cols)
    tiles = {m.group(1): (int(m.group(2)), int(m.group(3)))
             for m in re.finditer(r"(%\S+) = aie\.logical_tile<ShimNOCTile>\((\d+), (\d+)\)", mlir_text)}
    if not tiles:
        return mlir_text, 0
    head_re = re.compile(r"^(?P<indent> *)aie\.objectfifo @(?P<name>\w+)\((?P<producer>.*?), "
                         r"\{(?P<consumers>[^{}]*)\}, (?P<depth>[^()]*)\)(?P<after>.*)$")
    by_col: dict[int, list[str]] = {}
    ends: dict[str, tuple[str, re.Match, re.Match]] = {}
    for line in mlir_text.split("\n"):
        p = head_re.match(line)
        if p is None:
            continue
        consumers = [c.strip() for c in p.group("consumers").split(",") if c.strip()]
        if len(consumers) != 1 or consumers[0] not in tiles:
            continue
        if tiles[consumers[0]][0] not in cols:
            continue
        attrs = re.match(r"\s*(?P<attrs>\{[^{}]*\})?\s*(?P<suffix>:.*)$", p.group("after"))
        if attrs is None or attrs.group("attrs") is None:
            continue
        pinned = re.search(r"cons_ports = \[#aie\.end_port<DMA : \d+>\]", attrs.group("attrs"))
        if pinned is None:
            continue
        unpinned = (attrs.group("attrs")[:pinned.start()] + "cons_ports = [#aie.end_port<DMA>]"
                    + attrs.group("attrs")[pinned.end():])
        ends[p.group("name")] = (unpinned, p, attrs)
        by_col.setdefault(tiles[consumers[0]][0], []).append(p.group("name"))
    if not ends:
        return mlir_text, 0
    sharing = {name: [other for other in names if other != name]
               for names in by_col.values() for name in names if len(names) > 1}
    out: list[str] = []
    for line in mlir_text.split("\n"):
        p = head_re.match(line)
        if p is None or p.group("name") not in ends:
            out.append(line)
            continue
        attrs_text, _, attrs = ends[p.group("name")]
        if p.group("name") in sharing:
            listing = ", ".join("@" + other for other in sharing[p.group("name")])
            inner = attrs_text[1:-1].rstrip()
            attrs_text = "{" + (inner + ", " if inner else "") + f"aie.shareable_with = [{listing}]" + "}"
        out.append(f"{p.group('indent')}aie.objectfifo @{p.group('name')}({p.group('producer')}, "
                   f"{{{p.group('consumers')}}}, {p.group('depth')}) {attrs_text} {attrs.group('suffix')}")
    return "\n".join(out), len(ends)


def share_shim_endpoints(mlir_text: str) -> tuple[str, int]:
    """Let each shim tile's out-stream endpoints share one S2MM channel.

    Upstream declares the shim ends as ``aie.route_endpoint @name(%shim_noc_tile_C_0) DMA
    {channelIndex = i, ...}``.  A trace overlay needs one S2MM channel on its egress
    column, and a placed model uses both (its ``C`` and ``D`` out-streams).  Moving both
    ends onto channel 0 with mutual ``aie.shareable_with`` -- which the dialect documents
    as the author's explicit permission, overriding the lifetime analysis -- frees
    channel 1 for the trace.  Returns (new text, number of endpoints moved).
    """
    pattern = re.compile(
        r"^(?P<indent> *)aie\.route_endpoint @(?P<name>\w+)\((?P<tile>%[^)]+)\) DMA "
        r"\{(?P<attrs>[^}]*)\}(?P<tail>.*)$")
    by_tile: dict[str, list[str]] = {}
    for line in mlir_text.split("\n"):
        m = pattern.match(line)
        if m and "__cons__dma" in m.group("name"):
            by_tile.setdefault(m.group("tile"), []).append(m.group("name"))
    if not by_tile:
        return mlir_text, 0
    moved = 0
    out: list[str] = []
    for line in mlir_text.split("\n"):
        m = pattern.match(line)
        if m is None or "__cons__dma" not in m.group("name"):
            out.append(line)
            continue
        peers = by_tile.get(m.group("tile"), [])
        attrs = re.sub(r"aie\.shareable_with = \[[^\]]*\],?\s*", "", m.group("attrs")).strip().rstrip(",")
        attrs = re.sub(r"channelIndex = \d+", "channelIndex = 0", attrs)
        if len(peers) > 1:
            others = ", ".join("@" + n for n in peers if n != m.group("name"))
            attrs = attrs + f", aie.shareable_with = [{others}]"
            moved += 1
        out.append(f"{m.group('indent')}aie.route_endpoint @{m.group('name')}({m.group('tile')}) "
                   f"DMA {{{attrs}}}{m.group('tail')}")
    return "\n".join(out), moved


def _trace_egress_column(mlir_text: str) -> int | None:
    """The column the design's trace egress would land on: the first shim tile that has a
    pair of pinned S2MM out-stream ends to share, else the first shim tile."""
    tiles = [int(m.group(2)) for m in
             re.finditer(r"%\S+ = aie\.logical_tile<ShimNOCTile>\((\d+), (\d+)\)", mlir_text)]
    if not tiles:
        return None
    for col in sorted(set(tiles)):
        text, n = share_s2mm(mlir_text, [col])
        if n >= 2:
            return col
    return sorted(set(tiles))[0]


def set_trace_egress(mlir_text: str, col: int) -> str:
    """Point the trace overlay's egress at shim column ``col``: the trace flows of every
    traced tile route there (``aie.trace.host_config``'s ``egress_shim_col``)."""
    pattern = re.compile(r"aie\.trace\.host_config \{(?P<body>[^}]*)\}")

    def repl(m: re.Match) -> str:
        body = m.group("body").rstrip().rstrip(",")
        return "aie.trace.host_config {" + body + f", egress_shim_col = {col} : i32" + "}"

    return pattern.sub(repl, mlir_text, count=1)


def _prelower(mlir_path: str, work_dir: str) -> str:
    """Run the trace flow insertion ourselves (artlite only does it for its optional egress
    flags): it is what turns the design's ``aie.trace`` ops into the shim BD + task push in
    the runtime sequence that an overlay has to replay."""
    from artlite import profiling

    out_path = os.path.join(work_dir, "design_xprof.mlir")
    profiling._run_aie_opt(
        "builtin.module(aie.device("
        "aie-insert-trace-flows,"
        "aie-trace-to-config,aie-trace-pack-reg-writes,"
        "aie-inline-trace-config),aie-fuse-trace-buffers)",
        mlir_path,
        out_path,
        what="trace pre-lowering (adapter)",
        tail=2000,
    )
    return out_path


# ---------------------------------------------------------------------------------------
# the hooks


def _wrap(target: Any, attribute: str, factory) -> None:
    """Replace ``target.attribute`` with ``factory(original)`` and record where it went."""
    original = getattr(target, attribute, None)
    if original is None:
        raise RuntimeError(f"adapter: {getattr(target, '__qualname__', target)!s}.{attribute} is missing")
    replacement = factory(original)
    replacement.__xprof_original__ = original  # type: ignore[attr-defined]
    setattr(target, attribute, replacement)
    if isinstance(target, type):  # (a class method: locate it through its module)
        module = getattr(sys.modules.get(target.__module__), target.__qualname__.split(".")[0], target)
        STATE["hooks"].append((target.__module__, target.__qualname__, attribute))
    else:  # (a module-level function)
        STATE["hooks"].append((getattr(target, "__name__", str(target)), None, attribute))


def _hook_build() -> None:
    from artlite.operators import build

    def factory(original):
        def _write_design(spec, mlir_path, work_dir):
            original(spec, mlir_path, work_dir)
            cfg = _cfg()
            if cfg is None or cfg.mode != "trace":
                return
            if cfg.trace_lateral or cfg.trace_distribute:
                return  # (artlite already lowered it with its own options)
            if os.environ.get("XDNA_PROFILE_NO_PRELOWER") == "1":
                return
            with open(mlir_path) as f:
                text = f.read()
            # (placement first: the shim tiles and their route endpoints only exist after it)
            placed = os.path.join(work_dir, "design_xprof_placed.mlir")
            from artlite import profiling as _artlite_profiling

            _artlite_profiling._run_aie_opt("builtin.module(aie-place-tiles)", mlir_path, placed,
                                            what="place (adapter)", tail=1200)
            with open(placed) as f:
                text = f.read()
            os.remove(placed)
            col = _env_int("XDNA_PROFILE_SHARE_COL")
            changed = 0
            if _env_flag("XDNA_PROFILE_SHARE_ENDPOINTS"):
                # (the egress channel has to come from somewhere: this is the transform that
                # frees one, and it is opt-in because aiecc's channel verifier still rejects
                # two pinned ends on one channel -- see docs/adapter.md)
                text, changed = share_shim_endpoints(text)
            if changed == 0:  # (an older design: object FIFOs with pinned cons ports)
                if col is None:
                    col = _trace_egress_column(text)
                if col is not None:
                    text, changed = share_s2mm(text, [col])
            if col is None:
                col = _trace_egress_column(text) or 0
            text = set_trace_egress(text, col)
            STATE["share_col"] = col
            with open(mlir_path, "w") as f:
                f.write(text)
            try:
                lowered = _prelower(mlir_path, work_dir)
            except RuntimeError as exc:
                message = str(exc)
                if "no S2MM channels available" in message:
                    raise RuntimeError(
                        "adapter: trace needs a free shim S2MM channel and this design uses "
                        "all of them.  Upstream artlite now declares object FIFOs as "
                        "``aie.objectfifo.pool``/segment, which the older ``cons_ports`` "
                        "sharing transform cannot rewrite.  Profile counters (``--mode "
                        "counters``) meanwhile, or free a channel in the design."
                    ) from exc
                raise
            if lowered != mlir_path:
                shutil.copy(lowered, mlir_path)
                os.remove(lowered)

        return _write_design

    _wrap(build, "_write_design", factory)


def _hook_render_cache() -> None:
    """Keep the profiling configuration in the render cache key.

    The cache key hashes the operator's identity and the sources, not the profile
    configuration, so a render made without profiling would be reused for an instrumented
    build (and ``build`` then refuses the mismatch).  Adding the profile key makes the two
    renders distinct -- one patch instead of forcing ``ARTLITE_IGNORE_CACHE``, which would
    rebuild every design.
    """
    import hashlib

    from artlite.operators import build as build_module
    from artlite.operators import render_cache

    def factory(original):
        def _key(op):
            key = original(op)
            if key is None:
                return None
            cfg = _cfg()
            extra = repr(build_module.profile_key(cfg))
            return hashlib.sha256((key + extra).encode()).hexdigest()[:32]

        return _key

    _wrap(render_cache, "_key", factory)


def _hook_attach() -> None:
    from artlite.operators import base

    def factory(original):
        def _attach(self, *args, **kwargs):
            result = original(self, *args, **kwargs)
            prog = getattr(self, "_program", None)
            if prog is None or getattr(prog, "insts_path", None) is None:
                return result
            work_dir = os.path.dirname(prog.insts_path)
            setup = None
            try:
                with open(os.path.join(work_dir, "design.mlir")) as f:
                    setup = parse_setup(f.read())
            except OSError:
                setup = None
            self._xprof_setup = setup
            self._xprof_work_dir = work_dir
            STATE["programs"][id(prog)] = _Program(prog=prog, work_dir=work_dir)
            return result

        return _attach

    _wrap(base.ArtcOperator, "_attach", factory)


def _hook_sequence() -> None:
    from artlite import overlay

    def factory(original):
        def __init__(self, op, *args, **kwargs):
            original(self, op, *args, **kwargs)
            setup = getattr(op, "_xprof_setup", None)
            if setup is None:
                return
            for write in setup.head:
                emit_tile_write(self.txn, write)

        return __init__

    _wrap(overlay.Sequence, "__init__", factory)


def _state_for(kernel: Any) -> _Program | None:
    prog = STATE["kernels"].get(id(kernel))
    return STATE["programs"].get(id(prog)) if prog is not None else None


def _arm(kernel: Any, state: _Program) -> None:
    """Arm the trace sink once: its BD (into the trace buffer) and one task push."""
    if state.armed:
        return
    state.armed = True
    op = getattr(state.prog, "_xprof_op", None)
    setup = getattr(op, "_xprof_setup", None) if op is not None else None
    if setup is None or setup.bd is None or setup.push is None:
        return
    from artlite import txn
    from artlite.overlay import Transaction

    dev = getattr(state.prog, "_overlay_device", None)
    arm = txn.Txn()
    for write in setup.head:
        emit_tile_write(arm, write)
    for write in setup.arm:
        emit_tile_write(arm, write)
    column, bd_id, nbytes, packet = setup.bd
    address = txn.device_address(state.trace_raw, 0, state.prog._ctx)
    arm.shim_bd(column, bd_id, address=address, nbytes=nbytes, packet=packet)
    push_col, direction, channel, push_bd = setup.push
    arm.shim_push(push_col, direction, channel, push_bd)
    words = arm.words()
    if dev is not None:
        kernel.dispatch(Transaction(dev, words).buffer, list(dev.buffers.values()))
    else:  # (a program without an overlay device: a plain instruction buffer)
        buf = state.prog._device.alloc_insts_buffer(words.nbytes)
        buf.map().view("uint32")[: words.size] = words
        kernel.dispatch(buf, [])


def _dump(kernel: Any, state: _Program) -> None:
    """Write the trace buffer to the output directory and record this dispatch's totals."""
    from artlite import _native

    cfg = _cfg()
    if cfg is None:
        return
    name = getattr(state.prog, "_prof_name", None) or "program"
    path = os.path.join(cfg.out_dir, f"{name}.ttbin")
    _native.dump_buffer(state.trace_raw, path)
    state.seq += 1
    state.dumps = state.dumps + (path,)
    if _env_flag("XDNA_PROFILE_COUNT_WINDOWS"):
        from artlite import profiling as artlite_profiling

        total = _count_windows(path, state.work_dir)
        if total is not None:
            state.windows_total = total
        del artlite_profiling
    STATE.setdefault("trace_meta", []).append(
        {"seq": state.seq, "windows_total": state.windows_total, "trace_bytes": 0})


def _count_windows(ttbin_path: str, work_dir: str) -> int | None:
    """Kernel windows (INSTR_EVENT_0 -> INSTR_EVENT_1 pairs) the dump holds so far.

    The trace region is cumulative, so the growth between two dispatches is exactly the
    second one's windows -- the exact per-dispatch split, without a marker BD.
    """
    import numpy as np

    phys = os.path.join(work_dir, "design.mlir.prj", "input_with_addresses.mlir")
    if not os.path.exists(phys):
        return None
    try:
        from aie.utils.trace.parse import parse_trace

        raw = np.fromfile(ttbin_path, dtype=np.uint32)
        with open(phys) as f:
            events = parse_trace(raw, f.read())
    except Exception:
        return None
    return sum(1 for e in events if e.get("name") == "INSTR_EVENT_1" and e.get("ph") == "B")


def _hook_kernel() -> None:
    """Cover all three ways artlite drives the array: ``dispatch`` (blocking), and
    ``dispatch_async`` + ``dispatch_wait`` (what an overlay's ``submit``/``wait`` uses)."""
    from artlite import _native

    def state_of(kernel: Any):
        prog = STATE["kernels"].get(id(kernel))
        return STATE["programs"].get(id(prog)) if prog is not None else None

    def prepare(kernel: Any, data_bufs, *, arm: bool):
        """Append the trace buffer and arm the sink before a dispatch."""
        state = state_of(kernel)
        cfg = _cfg()
        if state is None or cfg is None:
            return None, data_bufs
        bufs = [*data_bufs]
        if cfg.mode == "trace" and state.trace_raw is not None:
            if not bufs or bufs[-1] is not state.trace_raw:
                bufs.append(state.trace_raw)
            if arm:
                STATE["recursion"] = True
                try:
                    _arm(kernel, state)
                finally:
                    STATE["recursion"] = False
        return state, bufs

    def start(state: _Program | None) -> dict:
        device = getattr(state.prog, "_device", None) if state is not None else None
        return {"state": state, "t0": time.perf_counter(), "wall_start": time.perf_counter(),
                "busy0": device.busy_ns() if device is not None else 0,
                "trace_seq": getattr(state.prog, "_trace_seq", 0) if state is not None else 0}

    def finish(state: _Program | None, watch: dict) -> None:
        if state is None or _cfg() is None:
            return
        wall = time.perf_counter() - watch["t0"]
        device = getattr(state.prog, "_device", None)
        busy = (device.busy_ns() - watch["busy0"]) if device is not None else 0
        cfg = _cfg()
        if cfg.mode == "trace" and getattr(state.prog, "_trace_seq", 0) == watch["trace_seq"]:
            STATE["recursion"] = True
            try:
                _dump(None, state)
            finally:
                STATE["recursion"] = False
        _sample(state, wall, busy)

    def dispatch_factory(original):
        def dispatch(self, ctrl_code, data_bufs, *args, **kwargs):
            if STATE["recursion"]:
                return original(self, ctrl_code, data_bufs, *args, **kwargs)
            state, bufs = prepare(self, data_bufs, arm=True)
            watch = start(state)
            result = original(self, ctrl_code, bufs, *args, **kwargs)
            finish(state, watch)
            return result

        return dispatch

    def async_factory(original):
        def dispatch_async(self, ctrl_code, data_bufs, *args, **kwargs):
            if STATE["recursion"]:
                return original(self, ctrl_code, data_bufs, *args, **kwargs)
            state, bufs = prepare(self, data_bufs, arm=True)
            STATE["pending"] = start(state)
            return original(self, ctrl_code, bufs, *args, **kwargs)

        return dispatch_async

    def wait_factory(original):
        def dispatch_wait(self, *args, **kwargs):
            watch = STATE.pop("pending", None)
            result = original(self, *args, **kwargs)
            if watch is not None:
                finish(watch["state"], watch)
            return result

        return dispatch_wait

    _wrap(_native.Kernel, "dispatch", dispatch_factory)
    _wrap(_native.Kernel, "dispatch_async", async_factory)
    _wrap(_native.Kernel, "dispatch_wait", wait_factory)


def _sample(state: _Program, wall: float, busy: int = 0) -> None:
    """One row per dispatch: the host's wall time, the device busy time, the counters."""
    cfg = _cfg()
    if cfg is None:
        return
    STATE["dispatch"] += 1
    index = STATE["dispatch"]
    STATE.setdefault("pending_rows", []).append({
        "dispatch": index,
        "wall_us": round(wall * 1e6, 3),
        "busy_us": round(busy / 1e3, 3),
        "h2d_bytes": int(sum(STATE["h2d"])),
        "d2h_bytes": int(sum(STATE["d2h"])),
    })
    STATE["h2d"].clear()
    STATE["d2h"].clear()
    if index % max(1, int(cfg.sample_every)) != 0:
        return
    STATE["phases"].extend(STATE["pending_rows"])
    STATE["pending_rows"].clear()
    for prof in getattr(state.prog, "_profilers", ()):
        try:
            prof.sample()
        except Exception:  # (a profiler the section does not cover)
            pass


def _hook_phases() -> None:
    from artlite import _native

    for name in ("sync_to_device", "sync_from_device", "sync_lines"):
        if getattr(_native.Buffer, name, None) is None:
            continue
        kind = "h2d" if name == "sync_to_device" else "d2h"

        def make(original, kind=kind):
            def method(self, *args, **kwargs):
                nbytes = args[0] if args and isinstance(args[0], int) else 0
                t0 = time.perf_counter()
                result = original(self, *args, **kwargs)
                STATE[kind].append(int(nbytes))
                STATE.setdefault("sync_us", []).append((time.perf_counter() - t0) * 1e6)
                return result

            return method

        _wrap(_native.Buffer, name, make)


def _hook_win() -> None:
    """``XDNA_PROFILE_WIN``: the window of models whose ``win`` argument is empty.

    ``WINS.get(self.win, 0)`` is what the design renders as ``WIN``; an empty ``win`` maps
    to a key the dict does not hold, so adding that key is enough -- no model has to be
    touched and nothing model-specific is assumed.
    """
    from artlite.decode import protocol

    name = os.environ.get("XDNA_PROFILE_WIN") or os.environ.get("ARTLITE_PROFILE_WIN")
    if not name:
        return
    if name not in protocol.WINS:
        raise RuntimeError(f"adapter: unknown window {name!r}; known: {sorted(protocol.WINS)}")
    protocol.WINS[""] = protocol.WINS[name]


def _hook_program() -> None:
    from artlite import Program

    def factory(original):
        def _kernel(self):
            kernel = original(self)
            STATE["kernels"][id(kernel)] = self
            state = STATE["programs"].get(id(self))
            cfg = _cfg()
            if state is not None and cfg is not None and cfg.mode == "trace" and state.trace_raw is None:
                state = state._replace(trace_raw=getattr(self, "_trace_raw", None))
                STATE["programs"][id(self)] = state
            return kernel

        return _kernel

    _wrap(Program, "_kernel", factory)


def _hook_device() -> None:
    """Give the arming path access to the overlay device's buffers and the op's setup."""
    from artlite import overlay

    def factory(original):
        def dispatch(self, transaction):
            prog = self._prog
            state = STATE["programs"].get(id(prog))
            if state is not None:
                STATE["programs"][id(prog)] = state._replace()
                prog._overlay_device = self
                prog._xprof_op = self.op
            return original(self, transaction)

        return dispatch

    _wrap(overlay.OverlayDevice, "dispatch", factory)


# ---------------------------------------------------------------------------------------
# install / finalize


def install() -> dict:
    """Install every hook (idempotent) and return the self-check report."""
    if STATE["installed"]:
        return {"installed": True, "hooks": STATE["hooks"], "checks": STATE["checks"]}
    import artlite  # noqa: F401  (the hooks need it imported first)
    # Prime artlite's profiling configuration now: it caches the first parse for the whole
    # process, and a call that runs before the environment is visible would pin "disabled"
    # for every later caller (the build then refuses a render its spec says was unprofiled).
    from artlite import profiling as _priming

    if _priming.get_config() is None:
        _priming._SESSION.parsed = False
        _priming.get_config()

    if _env_flag("XDNA_PROFILE_DEBUG"):
        from artlite import profiling as _p

        def cfg_factory(original):
            def get_config(*args, **kwargs):
                value = original(*args, **kwargs)
                print(f"[adapter] get_config -> {'None' if value is None else value.mode} "
                      f"(env={os.environ.get('ARTLITE_PROFILE')!r})", file=sys.stderr, flush=True)
                return value

            return get_config

        _wrap(_p, "get_config", cfg_factory)
        from artlite.operators import base as _base

        def spec_factory(original):
            def build_spec(self):
                spec = original(self)
                print(f"[adapter] build_spec {spec.label}: profile_key={spec.profile_key!r} "
                      f"get_config={_cfg() is not None}", file=sys.stderr, flush=True)
                return spec

            return build_spec

        _wrap(_base.ArtcOperator, "build_spec", spec_factory)
    _hook_win()
    _hook_render_cache()
    _hook_build()
    _hook_attach()
    _hook_program()
    _hook_sequence()
    _hook_device()
    _hook_kernel()
    _hook_phases()
    STATE["installed"] = True
    STATE["checks"] = _self_check()
    atexit.register(_finalize)
    return {"installed": True, "hooks": STATE["hooks"], "checks": STATE["checks"]}


def _self_check() -> list[dict]:
    """Verify every hook is in place and effective: a silent miss would read as "no data"."""
    import artlite

    checks: list[dict] = []
    for module_name, owner, attribute in STATE["hooks"]:
        module = sys.modules.get(module_name)
        target = module
        if owner:
            target = module
            for part in owner.split("."):
                target = getattr(target, part, None)
                if target is None:
                    break
        current = getattr(target, attribute, None) if target is not None else None
        checks.append({
            "hook": f"{module_name}.{owner + '.' if owner else ''}{attribute}",
            "present": current is not None,
            "wrapped": bool(getattr(current, "__xprof_original__", None)),
        })
    return checks


def _finalize() -> None:
    """Convert the dumps and write the phase rows (the counters file artlite writes itself)."""
    cfg = _cfg()
    if cfg is None:
        return
    from artlite import profiling as artlite_profiling

    converted = []
    for state in STATE["programs"].values():
        paths = {path for path in state.dumps}
        for path in sorted(paths):
            if not os.path.exists(path):
                continue
            phys = os.path.join(state.work_dir, "design.mlir.prj", "input_with_addresses.mlir")
            if not os.path.exists(phys):
                continue
            try:
                out = artlite_profiling.convert_trace_dump(path, phys)
            except Exception as exc:  # (an empty or partial dump is a warning, not a failure)
                sys.stderr.write(f"xdna-prof adapter: {path}: {exc}\n")
                continue
            if out is not None:
                converted.append(out)
    STATE["phases"].extend(STATE.get("pending_rows") or [])
    STATE["pending_rows"] = []
    if STATE["phases"]:
        rows = STATE["phases"]
        payload = {
            "schema": "xdna.phases/v1",
            "dispatches": [{"index": row["dispatch"], "submit_us": 0.0, "wait_us": row["wall_us"],
                            "dispatch_us": row["wall_us"], "wall_us": row["wall_us"],
                            "busy_us": row["busy_us"], "tax_us": round(row["wall_us"] - row["busy_us"], 3),
                            "h2d_bytes": row["h2d_bytes"], "d2h_bytes": row["d2h_bytes"]} for row in rows],
            "host_stats": {"source": "adapter", "dispatches": len(rows)},
        }
        path = os.path.join(cfg.out_dir, "phases.json")
        with open(path, "w") as f:
            json.dump(payload, f, indent=2, sort_keys=True)
    # Where the run's designs are, for the tools that join a counters file back to its
    # design (``xdna-prof traffic-split``): one entry per program profiled.
    programs = [{"work_dir": state.work_dir,
                 "design": os.path.join(state.work_dir, "design.mlir")}
                for state in STATE["programs"].values()]
    if programs:
        path = os.path.join(cfg.out_dir, "adapter_sources.json")
        with open(path, "w") as f:
            json.dump({"schema": "xdna.adapter_sources/v1", "programs": programs}, f,
                      indent=2, sort_keys=True)
    if STATE.get("trace_meta"):
        path = os.path.join(cfg.out_dir, "trace_meta.json")
        with open(path, "w") as f:
            json.dump({"schema": "xdna.trace_meta/v1", "runs": STATE["trace_meta"]}, f, indent=2)
    STATE["converted"] = converted


# ---------------------------------------------------------------------------------------
# command line: run a process with the adapter installed


SITECUSTOMIZE = '''\
"""Installed by `xdna-prof ext`: the external profiling adapter, before artlite is imported."""
import os
import sys

if os.environ.get("XDNA_PROFILE_INSTALL") == "1":
    import xdna_pti.adapter as adapter
    adapter.install()
'''


def run(argv: list[str], *, env: dict[str, str] | None = None) -> int:
    """Run ``argv`` with the adapter installed in the process (and in any it starts)."""
    shim = tempfile.mkdtemp(prefix="xdna-profile-")
    with open(os.path.join(shim, "sitecustomize.py"), "w") as f:
        f.write(SITECUSTOMIZE)
    environ = dict(os.environ)
    environ["PYTHONPATH"] = os.pathsep.join(filter(None, [shim, os.environ.get("PYTHONPATH", "")]))
    environ["XDNA_PROFILE_INSTALL"] = "1"
    if env:
        environ.update({key: str(value) for key, value in env.items()})
    try:
        return subprocess.call(argv, env=environ)
    finally:
        shutil.rmtree(shim, ignore_errors=True)
