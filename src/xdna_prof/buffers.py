"""In-flight depth analysis of a placed AIE design (``xdna.buffers/v1``).

The XDNA array has no caches and no hardware prefetcher: a stream's latency is
hidden only by the depth of its object FIFOs, i.e. by how many objects a producer
may run ahead of its consumer.  This reads a placed ``design.mlir`` and reports,
per stream, the depth, the object size and the bytes in flight, then applies
Little's law at the machine's measured DRAM bandwidth: ``bytes_in_flight`` must
cover ``bandwidth x latency`` or the stream cannot stay at the roof.

No device is touched; the input is the MLIR the build already produced
(``design.mlir`` or ``design.mlir.prj/*placed.mlir``).
"""

from __future__ import annotations

import re
from pathlib import Path

from . import machine as machine_mod

SCHEMA = "xdna.buffers/v1"

# ``aie.objectfifo @name(<fifos>, depth : i32) : !aie.objectfifo<memref<...>>``
_FIFO = re.compile(r"aie\.objectfifo\s+@(\w+)\(([^)]*)\)\s*:\s*!aie\.objectfifo<memref<([^>]*)>>")
_DEPTH = re.compile(r"(\d+)\s*:\s*i32\s*$")
_TILE = re.compile(r"(%\S+)\s*=\s*aie\.tile\((\d+),\s*(\d+)\)")
_LOGICAL = re.compile(r"(%\S+)\s*=\s*aie\.logical_tile<\w+>\((\d+),\s*(\d+)\)")

_ELEM = (("bf16", 2), ("f16", 2), ("f32", 4), ("i32", 4), ("ui32", 4), ("i16", 2), ("i8", 1), ("ui8", 1))


def _object_bytes(ty: str) -> int:
    """Bytes of one object of a memref type (dims multiplied, element type inferred)."""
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


def analyze(mlir: str | Path, *, bandwidth_gbps: float | None = None,
            latencies_us: tuple[float, ...] = (0.5, 1.0, 2.0)) -> dict:
    """Report each stream's in-flight bytes and the latency it can cover."""
    path = Path(mlir)
    text = path.read_text()
    machine = machine_mod.load()
    bw_default = machine["bytes_per_cycle"]["ddr_read"] * machine["clock_hz"] / 1e9
    bw = float(bandwidth_gbps) if bandwidth_gbps is not None else bw_default
    tiles = _tiles(text)

    streams = []
    for m in _FIFO.finditer(text):
        name, endpoints, ty = m.group(1), m.group(2), m.group(3)
        d = _DEPTH.search(endpoints.strip())
        depth = int(d.group(1)) if d else 1
        obj = _object_bytes(ty)
        base = name.split("_")[0]
        tile = tiles.get(endpoints.split(",")[0].strip().lstrip("{"))
        streams.append({
            "name": name,
            "group": base,
            "depth": depth,
            "object_bytes": obj,
            "in_flight_bytes": depth * obj,
            "tile": list(tile) if tile else None,
            "type": ty,
        })

    streams.sort(key=lambda s: -s["in_flight_bytes"])
    total = sum(s["in_flight_bytes"] for s in streams)
    groups: dict[str, dict] = {}
    for s in streams:
        g = groups.setdefault(s["group"], {"streams": 0, "in_flight_bytes": 0,
                                           "min_depth": s["depth"], "max_depth": s["depth"]})
        g["streams"] += 1
        g["in_flight_bytes"] += s["in_flight_bytes"]
        g["min_depth"] = min(g["min_depth"], s["depth"])
        g["max_depth"] = max(g["max_depth"], s["depth"])

    # Little's law.  A stream in flight at the machine's whole bandwidth is the loose
    # upper bound; the useful figure shares the bandwidth between the columns that run
    # concurrently (each column's FIFOs must cover the latency of its own share).
    columns = sorted({s["tile"][0] for s in streams if s["tile"]})
    n_col = max(1, len(columns))
    per_column = {}
    for s in streams:
        if s["tile"]:
            c = per_column.setdefault(s["tile"][0], {"column": s["tile"][0], "streams": 0, "in_flight_bytes": 0})
            c["streams"] += 1
            c["in_flight_bytes"] += s["in_flight_bytes"]
    share = bw / n_col
    for c in per_column.values():
        c["bandwidth_share_gbps"] = round(share, 2)
        c["coverable_latency_us"] = round(c["in_flight_bytes"] / (share * 1e9) * 1e6, 3)
    per_stream = [{"name": s["name"], "in_flight_bytes": s["in_flight_bytes"],
                   "coverable_latency_us_at_share": round(s["in_flight_bytes"] / (share * 1e9) * 1e6, 3)}
                  for s in streams[:8]]
    need = [{"latency_us": lat, "bytes_needed_per_column": round(share * 1e9 * lat * 1e-6, 1)}
            for lat in latencies_us]

    return {
        "schema": SCHEMA,
        "source": {"path": path.name, "fifos": len(streams), "tiles": len(tiles)},
        "machine": {"bandwidth_gbps": round(bw, 2),
                    "source": "machine.json ddr_read" if bandwidth_gbps is None else "argument"},
        "total_in_flight_bytes": total,
        "streams": streams,
        "groups": groups,
        "little_law": {"bandwidth_gbps": round(bw, 2), "columns": n_col,
                       "bandwidth_share_gbps": round(share, 2),
                       "needed": need, "per_column": sorted(per_column.values(),
                                                            key=lambda c: c["column"]),
                       "per_stream": per_stream},
        "warnings": ([] if streams else [{"code": "W_NO_FIFOS",
                                          "detail": "no aie.objectfifo with a memref type in this MLIR"}])
                    + ([{"code": "W_NO_DEPTH", "detail": "no depth on some FIFOs: assumed 1"}]
                       if any(not _DEPTH.search(f" {s['depth']} : i32 ") for s in streams) else []),
    }
