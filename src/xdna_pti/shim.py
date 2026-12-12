"""Shim-level traffic split: which DDR-facing channel carries which stream.

The shim tile owns the array's only view of memory, so its DMA channels are the finest
place to attribute traffic: per column one MM2S channel per input stream and one S2MM
channel per output stream.  A design states that mapping in its ``aie.route_endpoint``
ops, and the shim's counters state how many descriptors each channel completed, so the two
together give "stream X moved N events on column c's channel i" without any model name.

Two things this module is careful about, both measured rather than assumed:

* **Which counter means what.** On these designs ``DMA_*_FINISHED_BD`` counts the shim's
  own descriptor completions, and a shim descriptor is re-armed by the tile it feeds (the
  memtile owns the per-object ring).  The count therefore tracks *descriptor completions*,
  not bytes: for Qwen3-0.6B the weights are 330 MB per dispatch but MM2S 0 completes 84
  descriptors per column, i.e. one per layer per stream, not one per 10 KB object.  A
  per-BD byte figure is reported only when the caller states the descriptors' bytes, and it
  carries ``I_BD_BYTES`` so the assumption travels with the number.
* **Mirrored channels.** A design whose two S2MM ends share one channel reports the same
  count twice; the rows are not summed.

The authoritative per-object byte counts live on the memtile (``xdna-prof memtile``), where
the object ring really is; this report is the *split by stream and channel*, which the
memtile counters cannot give for the output side.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

SCHEMA = "xdna.shim/v1"

_ROUTE = re.compile(
    r"aie\.route_endpoint @(?P<name>[\w$]+)\((?P<tile>%\w+)\) DMA \{(?P<attrs>[^}]*)\}")
_SHIM_TILE = re.compile(r"%shim(?:_noc)?_tile_(?P<col>\d+)_(?P<row>\d+)")
_FIFO_LETTER = re.compile(r"(?:^|_)(?P<letter>[A-Z])(?P<col>\d+)(?:_|$)")
_CHANNEL = re.compile(r"channelIndex = (?P<channel>\d+)")

DIRECTIONS = {"prod": "MM2S", "cons": "S2MM"}

_DTYPE_BYTES = {"bf16": 2, "f16": 2, "f32": 4, "i32": 4, "ui32": 4, "i16": 2, "i8": 1, "ui8": 1, "i4": 1}
_POOL = re.compile(
    r"aie\.objectfifo\.pool @(?P<name>[\w$]+)\(%(?P<tile>\w+)\)"
    r"(?:\s*\{[^}]*\})?\s*: (?P<type>memref<(?P<count>\d+)x(?P<dtype>\w+)>)")


def parse_objects(design: str | Path) -> dict[str, int]:
    """Stream letter -> bytes of one object, from the design's object FIFO pools.

    A pool's ``memref<NxT>`` states the object size the stream moves, which is what a
    descriptor's completion transfers when one completion moves one object.  Letters come
    from the pool name (``q35m_A0__cons__pool`` -> ``A``), the same convention the route
    endpoints follow, so both maps line up without model knowledge.
    """
    text = Path(design).read_text()
    sizes: dict[str, int] = {}
    for match in _POOL.finditer(text):
        letter = _FIFO_LETTER.search(match.group("name"))
        if letter is None:
            continue
        dtype = match.group("dtype")
        unit = _DTYPE_BYTES.get(dtype)
        if unit is None:
            continue
        sizes[letter.group("letter")] = int(match.group("count")) * unit
    return sizes


def parse_streams(design: str | Path) -> list[dict]:
    """The design's shim channels: one row per (column, direction, channel, stream).

    A route endpoint's name carries the stream it belongs to (``<prefix>_A0__prod__dma``
    is column 0's weight stream); a name without such a part is reported by its fifo name
    alone.  Rows are deduplicated per channel, because a design can put two streams on one
    channel deliberately (``aie.shareable_with``).
    """
    text = Path(design).read_text()
    rows: list[dict] = []
    for match in _ROUTE.finditer(text):
        name = match.group("name")
        tile = _SHIM_TILE.search(match.group("tile"))
        if tile is None:
            continue  # (not a shim endpoint: a memtile or core DMA)
        channel = _CHANNEL.search(match.group("attrs"))
        if channel is None:
            continue
        direction = next((value for key, value in DIRECTIONS.items() if f"__{key}__" in name), None)
        if direction is None:
            continue
        letter = _FIFO_LETTER.search(name)
        rows.append({
            "column": int(tile.group("col")),
            "row": int(tile.group("row")),
            "direction": direction,
            "channel": int(channel.group("channel")),
            "stream": letter.group("letter") if letter else None,
            "endpoint": name,
        })
    rows.sort(key=lambda row: (row["direction"], row["channel"], row["column"], row["endpoint"]))
    return rows


def _counter_name(text: str) -> tuple[str | None, int | None, str | None]:
    """(direction, channel, event) of a shim counter label, e.g. ``DMA_S2MM_0_FINISHED_BD``."""
    match = re.search(r"DMA_(?P<direction>S2MM|MM2S)_(?P<channel>\d+)_(?P<event>\w+)", text)
    if match is None:
        return None, None, None
    return match.group("direction"), int(match.group("channel")), match.group("event")


def _parse_counters(counters: str | Path) -> dict:
    """{timestamp: {(direction, channel): value}} from a ``*_sh_counters.json`` file."""
    parsed = json.loads(Path(counters).read_text())
    events = parsed if isinstance(parsed, list) else parsed.get("events", [])
    samples: dict[float, dict[tuple[str, int], int]] = {}
    labels: set[str] = set()
    raw: dict[tuple[float, tuple[str, int]], int] = {}
    for event in events:
        if event.get("ph") != "C":
            continue
        name = str(event.get("name", ""))
        direction, channel, _ = _counter_name(name)
        if direction is None:
            continue
        labels.add(name)
        ts = float(event.get("ts", 0.0))
        key = (direction, channel)
        samples.setdefault(ts, {})
        samples[ts][key] = samples[ts].get(key, 0) + int(event.get("args", {}).get("value") or 0)
        raw[(ts, key)] = raw.get((ts, key), 0) + 1
    return {"samples": samples, "labels": sorted(labels), "raw": raw}


#: A counter sample above this is a wrap artifact, not traffic: the shim's BD counters are
#: narrower than a whole prefill burst (a 512-token depth run reported 34,359,737,688 =
#: 2^35 - 680 on the dispatch that streamed the prompt).
WRAP_THRESHOLD = 1 << 31

#: Which side's counter counts objects and which counts tasks.  Measured, not assumed:
#: the shim's S2MM descriptor completes once per object the core pushes (Qwen3-0.6B's `D`
#: stream reports 896 completions of a 128 B object = 114,688 B per token, exactly the
#: model's KV bytes), while its MM2S descriptor is re-armed by the tile it feeds (the
#: memtile reports 2,064 objects per shim completion on Qwen3.5-9B's weight stream).
GRANULARITY = {"MM2S": "task", "S2MM": "object"}


def analyze(counters: str | Path, design: str | Path | None = None, *,
            bd_bytes: dict[str, int] | None = None, calibrate: dict[str, int] | None = None,
            objects: dict[str, int] | None = None, skip_zero: bool = True,
            skip_first: int = 0, wrap_threshold: int | None = None) -> dict:
    """Shim counters (+ the design's channel map) -> per-stream per-dispatch split.

    ``bd_bytes``: stream letter -> bytes one descriptor completes.  Supplying it adds a
    byte column and an ``I_BD_BYTES`` caveat (see the module docstring: the counter tracks
    descriptor completions, whose byte count is a property of the design, not of the
    counter).

    ``objects``: stream letter -> bytes of one object (``parse_objects``).  A stream whose
    counter is object-granular gets ``bytes = events x object``; a task-granular one does not,
    and its ``bytes`` stays None unless ``calibrate`` supplies a measured total.

    ``calibrate``: stream letter -> bytes per dispatch, measured elsewhere (the memtile
    counters, or the model's own byte total).  The completion size the hardware uses is
    re-programmed per layer at run time, so it is not in the static design; measuring it
    against a known byte total is the only honest way to turn these counts into bytes, and
    the report says so with ``I_CALIBRATED``.
    """
    parsed = _parse_counters(counters)
    samples = parsed["samples"]
    raw = parsed["raw"]
    objects = dict(objects or {})
    streams = parse_streams(design) if design is not None else []
    stream_of = {(row["direction"], row["channel"]): row["stream"] for row in streams}
    by_channel: dict[tuple[str, int], list[int]] = {}
    tiles: dict[tuple[str, int], int] = {}
    per_sample: list[dict] = []
    ordered = sorted(samples)
    wraps: list[dict] = []
    for ts in ordered[skip_first:]:
        values = samples[ts]
        if skip_zero and not any(values.values()):
            continue
        limit = WRAP_THRESHOLD if wrap_threshold is None else wrap_threshold
        suspicious = {f"{d}:{c}": v for (d, c), v in values.items() if v >= limit}
        if suspicious:
            wraps.append({"ts_us": round(ts, 3), "values": suspicious})
            continue  # (a wrapped read says nothing about this dispatch's traffic)
        total = 0
        for key, value in values.items():
            # one value per tile per timestamp: the per-dispatch figure is their sum
            by_channel.setdefault(key, []).append(value)
            tiles[key] = tiles.get(key, 0) + raw.get((ts, key), 1)
            total += value
        per_sample.append({"sample": len(per_sample), "ts_us": round(ts, 3), "events": total,
                           "per_channel": {f"{d}:{c}": v for (d, c), v in sorted(values.items())}})

    warnings: list[dict] = []
    channels = []
    for key in sorted(by_channel):
        direction, channel = key
        values = by_channel[key]
        n = len(values)
        if n == 0:
            continue
        median = sorted(values)[(n - 1) // 2]
        stream = stream_of.get(key)
        granularity = GRANULARITY.get(direction, "unknown")
        row = {"direction": direction, "channel": channel, "stream": stream,
               "granularity": granularity,
               "samples": n, "tiles_per_sample": tiles.get(key, 0) // max(1, n),
               "events_median": median, "events_total": sum(values),
               "events": values}
        if stream in objects:
            row["object_bytes"] = objects[stream]
            if granularity == "object":
                row["bytes"] = [v * objects[stream] for v in values]
                row["bytes_median"] = median * objects[stream]
                row["bytes_total"] = sum(values) * objects[stream]
                row["bytes_source"] = "object counter x object size"
        if bd_bytes and stream in bd_bytes:
            row["bytes_per_descriptor"] = bd_bytes[stream]
            row["bytes_median"] = median * bd_bytes[stream]
            row["bytes_total"] = sum(values) * bd_bytes[stream]
        if calibrate and stream in calibrate and median:
            row["calibrated_bytes_per_dispatch"] = int(calibrate[stream])
            row["calibrated_bytes_per_completion"] = round(int(calibrate[stream]) / median, 1)
        channels.append(row)
    if objects:
        warnings.append({"code": "I_GRANULARITY",
                         "detail": "MM2S counts task completions and S2MM counts objects: the S2MM "
                                   "side is byte-accurate (one completion per object the core "
                                   "pushes), the MM2S side needs a calibration or the memtile "
                                   "counters for bytes"})
    if bd_bytes and 'objects' not in {w.get("code") for w in warnings}:
        warnings.append({"code": "I_BD_BYTES",
                         "detail": "bytes = descriptor completions x the descriptor's bytes; the "
                                   "counter counts completions, so this is only the transfer size "
                                   "when one completion moves exactly one object"})
    if wraps:
        warnings.append({"code": "W_COUNTER_WRAP",
                         "detail": f"{len(wraps)} sample(s) read a value above 2^31 (a counter "
                                   "wrap during a large transfer); they are excluded from the "
                                   "medians: " + str(wraps[:2])})
    if calibrate:
        warnings.append({"code": "I_CALIBRATED",
                         "detail": "bytes per dispatch were supplied for "
                                   f"{sorted(calibrate)}; the bytes-per-completion column is "
                                   "that total divided by the measured completions (the hardware "
                                   "re-programs the descriptor per layer, so this is not in the "
                                   "static design)"})
    if design is not None and not streams:
        warnings.append({"code": "W_NO_STREAMS",
                         "detail": "no shim route endpoints in the design: the channel->stream "
                                   "split is missing (older designs declare object FIFO ends)"})
    # (two counters that report the same numbers are one channel mirrored, not two streams)
    mirrored = []
    for i, a in enumerate(channels):
        for b in channels[i + 1:]:
            if a["events"] == b["events"] and a["events_total"]:
                mirrored.append([f"{a['direction']}:{a['channel']}", f"{b['direction']}:{b['channel']}"])
    if mirrored:
        warnings.append({"code": "W_MIRRORED",
                         "detail": f"identical counts on {mirrored}: the same channel reported twice; "
                                   "do not add them"})
    return {
        "schema": SCHEMA,
        "source": {"counters": str(counters), "design": str(design) if design else None,
                   "labels": parsed["labels"]},
        "streams": streams,
        "channels": channels,
        "samples": per_sample,
        "warnings": warnings,
    }
