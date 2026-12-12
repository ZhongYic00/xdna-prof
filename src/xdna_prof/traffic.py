"""Bytes moved versus bytes needed (``xdna.traffic/v1``).

The ``traffic`` counter section counts finished buffer descriptors on the shim's
S2MM / MM2S channels.  Multiply that by the bytes one descriptor moves — the object
size of the object FIFO that feeds the channel — and you get the traffic the array
actually pulled from / pushed to DDR.  Compared with the bytes the algorithm needs,
that ratio is the XDNA equivalent of ncu's "traffic amplification": 1.0 means every
byte that crosses the shim was needed, above 1.0 means re-reads or padding.

The mapping channel -> FIFO comes from the placed design: a FIFO that names a shim
tile in the same direction is a candidate.  When several candidates exist the
report says so instead of guessing.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

SCHEMA = "xdna.traffic/v1"

_FIFO = re.compile(r"aie\.objectfifo\s+@(\w+)\(([^)]*)\)\s*:\s*!aie\.objectfifo<memref<([^>]*)>>")
_DEPTH = re.compile(r"(\d+)\s*:\s*i32\s*$")
_TILE = re.compile(r"(%\S+)\s*=\s*aie\.tile\((\d+),\s*(\d+)\)")
_LOGICAL = re.compile(r"(%\S+)\s*=\s*aie\.logical_tile<\w+>\((\d+),\s*(\d+)\)")
_ELEM = (("bf16", 2), ("f16", 2), ("f32", 4), ("i32", 4), ("ui32", 4), ("i16", 2), ("i8", 1), ("ui8", 1))
_BD_COUNT = re.compile(r"DMA_(S2MM|MM2S)_(?:SEL)?(\d+)_FINISHED_BD")
_TASK = re.compile(r"aiex\.dma_configure_task_for\s+@(\w+)\s*\{(.*?)aie\.dma_bd\(([^)]*)\)", re.S)
_LEN = re.compile(r"len = (\d+)")


def _object_bytes(ty: str) -> int:
    dims = [int(x) for x in re.findall(r"(\d+)x", ty)]
    n = 1
    for d in dims:
        n *= d
    for name, size in _ELEM:
        if name in ty:
            return n * size
    return n


def _tiles(text: str) -> dict[str, tuple[int, int]]:
    out = {}
    for rx in (_TILE, _LOGICAL):
        for m in rx.finditer(text):
            out[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return out


def shim_streams(mlir: str | Path) -> list[dict]:
    """Every FIFO that names a shim tile, with its direction and object size."""
    text = Path(mlir).read_text()
    tiles = _tiles(text)
    out = []
    for m in _FIFO.finditer(text):
        name, endpoints, ty = m.group(1), m.group(2), m.group(3)
        ends = [e.strip().lstrip("{").rstrip("}").strip() for e in endpoints.split(",")]
        shim_ends = [e for e in ends if tiles.get(e, (None, 1))[1] == 0]
        if not shim_ends:
            continue
        depth_m = _DEPTH.search(endpoints.strip())
        # The shim's first endpoint produces (MM2S, into the array), a later one consumes
        # (S2MM, out of the array); that is the convention the designs follow.
        first_is_shim = tiles.get(ends[0], (None, 1))[1] == 0
        out.append({
            "name": name,
            "object_bytes": _object_bytes(ty),
            "depth": int(depth_m.group(1)) if depth_m else 1,
            "direction": "S2MM" if first_is_shim else "MM2S",
            "shim_tiles": [list(tiles[e]) for e in shim_ends],
        })
    return out


def design_bds(mlir: str | Path) -> list[dict]:
    """The buffer descriptors the design configures per dispatch (from its runtime sequence).

    Each ``aiex.dma_configure_task_for`` carries the FIFO's BD with an explicit ``len``
    and a typed memref argument, so the bytes one descriptor moves are exact.
    """
    text = Path(mlir).read_text()
    elem_of: dict[str, int] = {}
    rows = []
    for m in _TASK.finditer(text):
        fifo, body, bd = m.group(1), m.group(2), m.group(3)
        len_m = _LEN.search(bd)
        if not len_m:
            continue
        ty = re.search(r"memref<([^>]*)>", bd)
        nbytes = int(len_m.group(1))
        elem = 1
        if ty:
            for name, size in _ELEM:
                if name in ty.group(1):
                    elem = size
                    break
        rows.append({"fifo": fifo, "elements": nbytes, "element_bytes": elem,
                     "bytes": nbytes * elem})
        elem_of[fifo] = nbytes * elem
    return rows


def analyze(mlir: str | Path, counters: str | Path, *, necessary_bytes: int | None = None,
            dispatches: int | None = None, bds_per_dispatch: int | None = None,
            object_bytes: int | None = None,
            channel_bytes: dict[str, int] | None = None) -> dict:
    """Bytes moved per shim channel and the amplification against ``necessary_bytes``."""
    streams = shim_streams(mlir)
    parsed = json.loads(Path(counters).read_text())
    events = parsed if isinstance(parsed, list) else parsed.get("events", [])
    counts: dict[str, int] = {}
    for e in events:
        if e.get("ph") == "M":
            continue
        name = str(e.get("name", ""))
        m = _BD_COUNT.search(name)
        if not m:
            continue
        key = f"{m.group(1)}_{m.group(2)}"
        counts[key] = counts.get(key, 0) + int(e.get("args", {}).get("value") or 0)

    # The design's own buffer descriptors: the exact byte count each shim task moves.
    bds_of_design = design_bds(mlir)
    design_bytes = sum(b["bytes"] for b in bds_of_design)
    design_by_fifo = {b["fifo"]: b["bytes"] for b in bds_of_design}

    warnings: list[dict] = []
    rows = []
    total = 0
    explicit = bds_per_dispatch is not None
    if explicit:
        # A measured per-dispatch BD count (counters with --sample-every 1, the steady
        # dispatches only) and one known object size: the direct amplification figure.
        obj = int(object_bytes) if object_bytes else (
            max(design_by_fifo.values()) if design_by_fifo else 0)
        if not obj:
            warnings.append({"code": "W_NO_OBJECT_SIZE",
                             "detail": "--bds-per-dispatch needs --object-bytes or a design with BDs"})
        else:
            moved = int(bds_per_dispatch) * obj
            total = moved
            rows.append({"channel": "measured", "direction": "in", "bds": int(bds_per_dispatch),
                         "object_bytes": obj, "object_source": "argument" if object_bytes else "largest design BD",
                         "bytes": moved, "fifo": None})
    for key, bds in sorted(counts.items()):
        if explicit:
            break
        direction, channel = key.split("_")
        if channel_bytes and key in channel_bytes:
            nbytes = int(channel_bytes[key])
            source, obj = "argument", None
        elif bds_of_design:
            # Without a channel->FIFO map, a channel's byte count is the mean over the
            # design's descriptors in that direction (all of one stream is usually uniform).
            cands = [s for s in streams if s["direction"] == direction]
            pool = [design_by_fifo[s["name"]] for s in cands if s["name"] in design_by_fifo]
            if not pool:
                pool = [b["bytes"] for b in bds_of_design]
            nbytes = int(round(sum(pool) / len(pool)))
            source, obj = "mean of the design's BDs", None
            if len(set(pool)) > 1:
                warnings.append({"code": "W_AMBIGUOUS_CHANNEL",
                                 "detail": f"{direction} {channel}: {len(set(pool))} distinct BD sizes "
                                           f"({sorted(set(pool))[:4]}); bytes use their mean {nbytes}"})
        else:
            cands = [s for s in streams if s["direction"] == direction]
            if not cands:
                continue
            nbytes = cands[0]["object_bytes"]
            source, obj = "objectfifo object size", cands[0]["name"]
        moved = bds * nbytes
        total += moved
        rows.append({"channel": key, "direction": direction, "bds": bds,
                     "object_bytes": nbytes, "object_source": source,
                     "bytes": moved, "fifo": obj})

    # Amplification: bytes moved vs the bytes the design itself asked for per dispatch.
    design_per_dispatch = design_bytes / dispatches if (design_bytes and dispatches) else design_bytes
    if explicit and necessary_bytes:
        design_per_dispatch = None  # (the measured count already covers what the design configures)
    amp = None
    basis = None
    if necessary_bytes and total:
        amp = round(total / int(necessary_bytes), 4)
        basis = "necessary bytes"
    elif design_per_dispatch:
        amp = round(total / design_per_dispatch, 4)
        basis = "design BDs per dispatch"
    elif necessary_bytes:
        amp = round(total / int(necessary_bytes), 4)
        basis = "necessary bytes"
    if necessary_bytes and total:
        amp = round(total / int(necessary_bytes), 4)
        basis = "necessary bytes"
    if amp is not None and amp > 1.10:
        # 3% above 1.0 is the object-size granularity, not amplification worth chasing.
        warnings.append({"code": "W_AMPLIFIED",
                         "detail": f"moved {total} B vs {basis}: {amp:.2f}x, traffic is amplified "
                                   "(re-reads or padding)"})
        if amp < 0.95:
            warnings.append({"code": "W_UNDER_MEASURED",
                             "detail": f"moved {total} B vs necessary {necessary_bytes} B: the counters "
                                       "cover only some channels (the shim has 2) or the run is partial"})
    return {
        "schema": SCHEMA,
        "source": {"mlir": Path(mlir).name, "counters": Path(counters).name,
                   "shim_fifos": len(streams), "design_bds": len(bds_of_design),
                   "dispatches": dispatches},
        "channels": rows,
        "total_moved_bytes": total,
        "design_bytes_per_dispatch": design_per_dispatch,
        "necessary_bytes": necessary_bytes,
        "bds_per_dispatch": bds_per_dispatch,
        "amplification": amp,
        "amplification_basis": basis,
        "warnings": warnings,
    }


# --------------------------------------------------------------------------- memtile counters
MEMTILE_SCHEMA = "xdna.memtile_traffic/v1"


def memtile(counters: str | Path, object_bytes: int, necessary_bytes: int | None = None,
            *, skip_zero: bool = True) -> dict:
    """Memtile BD counters -> per-sample bytes and amplification.

    ``*_mt_counters.json`` from ``xdna-prof ext --counters mt:25:25 --sample-every 1``
    holds one counter value per tile per sampled dispatch.  Summing the tiles of one
    timestamp gives the BDs of that dispatch; one BD moves ``object_bytes`` (the A-stream
    object, e.g. 9280 B for Qwen3.5-9B Q4_K).  This is the overlay-path traffic probe:
    the shim counters are 0 on that path, the memtile counters are not.
    """
    if object_bytes <= 0:
        raise ValueError("object_bytes must be > 0")
    parsed = json.loads(Path(counters).read_text())
    events = parsed if isinstance(parsed, list) else parsed.get("events", [])
    labels: set[str] = set()
    per_ts: dict[float, int] = {}
    for e in events:
        if e.get("ph") != "C":
            continue
        name = str(e.get("name", ""))
        if e.get("cat") not in (None, "npu_counter") and "FINISHED_BD" not in name:
            continue
        if "FINISHED_BD" not in name:
            continue
        labels.add(name)
        ts = float(e.get("ts", 0.0))
        per_ts[ts] = per_ts.get(ts, 0) + int(e.get("args", {}).get("value") or 0)

    warnings: list[dict] = []
    rows = []
    for ts, bds in sorted(per_ts.items()):
        if skip_zero and bds == 0:
            continue
        nbytes = bds * object_bytes
        amp = None if not necessary_bytes else round(nbytes / int(necessary_bytes), 6)
        rows.append({"sample": len(rows), "ts_us": ts, "bds": bds,
                     "bytes": nbytes, "amplification": amp})
    if not rows:
        warnings.append({"code": "W_NO_SAMPLES",
                         "detail": "no nonzero FINISHED_BD samples; did the run dispatch?"})
    if len(labels) > 1:
        warnings.append({"code": "W_MULTIPLE_COUNTERS",
                         "detail": f"{len(labels)} FINISHED_BD labels in one file; "
                                   "the rows sum them together (check for mirrored counters)"})
    med_bds = sorted(r["bds"] for r in rows)[(len(rows) - 1) // 2] if rows else None
    med_bytes = med_bds * object_bytes if med_bds is not None else None
    med_amp = (round(med_bytes / int(necessary_bytes), 6)
               if med_bytes is not None and necessary_bytes else None)
    if med_amp is not None and med_amp > 1.10:
        warnings.append({"code": "W_AMPLIFIED",
                         "detail": f"median {med_bytes} B vs necessary {necessary_bytes} B: "
                                   f"{med_amp:.3f}x"})
    return {
        "schema": MEMTILE_SCHEMA,
        "source": {"counters": Path(counters).name, "object_bytes": object_bytes,
                   "necessary_bytes": necessary_bytes, "labels": sorted(labels)},
        "samples": rows,
        "summary": {"samples": len(rows), "median_bds": med_bds,
                    "median_bytes": med_bytes, "median_amplification": med_amp,
                    "skipped_zero": skip_zero},
        "warnings": warnings,
    }
