"""One traffic table for the whole array edge: shim split plus memtile bytes.

Two counter modules answer different halves of the same question, and neither is enough
alone:

* the **shim** counters say *which stream* a DDR-facing channel carried (the design's
  ``aie.route_endpoint ... {channelIndex}`` map) and how many descriptor completions it
  made.  The S2MM side completes once per object (byte-accurate), the MM2S side completes
  once per descriptor task, so its bytes need the memtile or a calibration;
* the **memtile** counters count the per-object ring the input streams are re-armed from,
  which makes them byte-accurate for the input side, but they cannot say which of two input
  streams a count belongs to (a placed design's two S2MM channels report the same value).

``xdna-prof traffic-split`` joins them into one row per stream: direction/channel from the
design, granularity from the direction, shim events, memtile BDs where they apply, bytes with
their source, and amplification against a stated necessary size.  It names no model: streams
are letters (A/X/C/D) taken from the design's own names, object sizes from its object FIFO
pools.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import shim

SCHEMA = "xdna.split/v1"

#: A build is identified by the eight hex characters artlite puts in the counters file name
#: (``<Program>_<hash>_sh_counters.json``) and in the design's directory (``rtc_<hash>...``).
_PROGRAM = re.compile(r"_(?P<key>[0-9a-f]{8})_(?:sh|mt)_counters\.json$")
_DESIGN = re.compile(r"r(?:tc|ender)_(?P<key>[0-9a-f]{8})")


def program_key(path: str | Path) -> str | None:
    """The build's eight-hex key, from a counters file name or a design's directory."""
    match = _PROGRAM.search(Path(path).name) or _DESIGN.search(str(Path(path).parent))
    return match.group("key") if match else None

#: which counter label carries the input objects (per object, so byte-accurate)
_MEMTILE_IN = ("S2MM_SEL0", "S2MM_SEL1")


def _memtile_samples(counters: str | Path, wrap_threshold: int) -> tuple[dict, dict]:
    """{(direction, channel): [per-dispatch BDs]} from a ``*_mt_counters.json``."""
    parsed = json.loads(Path(counters).read_text())
    events = parsed if isinstance(parsed, list) else parsed.get("events", [])
    samples: dict[float, dict[tuple[str, int], int]] = {}
    labels: set[str] = set()
    for event in events:
        if event.get("ph") != "C":
            continue
        name = str(event.get("name", ""))
        if "FINISHED_BD" not in name:
            continue
        for key in ("S2MM_SEL0", "S2MM_SEL1", "MM2S_SEL0", "MM2S_SEL1"):
            if f"DMA_{key}" in name:
                direction, channel = key.split("_SEL")
                labels.add(name)
                ts = float(event.get("ts", 0.0))
                samples.setdefault(ts, {})
                samples[ts][(direction, int(channel))] = (
                    samples[ts].get((direction, int(channel)), 0)
                    + int(event.get("args", {}).get("value") or 0))
                break
    per_channel: dict[tuple[str, int], list[int]] = {}
    wrapped = 0
    for ts in sorted(samples):
        for key, value in samples[ts].items():
            if value >= wrap_threshold:
                wrapped += 1
                continue
            per_channel.setdefault(key, []).append(value)
    return per_channel, {"labels": sorted(labels), "wrapped": wrapped}


def analyze(shim_counters: list[str | Path], design: str | Path, *,
            memtile_counters: str | Path | None = None, necessary: dict[str, int] | None = None,
            calibrate: dict[str, int] | None = None, memtile_stream: str | None = None,
            wrap_threshold: int = shim.WRAP_THRESHOLD, skip_first: int = 0) -> dict:
    """Shim + memtile counters, one design -> the traffic table.

    ``necessary``: stream letter -> bytes the work needed (amplification is
    ``bytes / necessary``).  ``memtile_stream``: the input stream the memtile counts belong
    to; when the design has exactly one input stream it is inferred, otherwise the report
    names the ambiguity instead of guessing.
    """
    objects = shim.parse_objects(design)
    warnings: list[dict] = []
    design_key = program_key(design)
    for path in shim_counters:
        key = program_key(path)
        if key and design_key and key != design_key:
            # (counters and design from different builds: the streams still map, but the
            # numbers belong to another program and must not be presented as this one's)
            warnings.append({"code": "W_PROGRAM_MISMATCH",
                             "detail": f"{Path(path).name} comes from build {key}, the design from "
                                       f"{design_key}; the rows are shown but they are not that "
                                       "design's run (pass the counters of the same build)"})
    rows: list[dict] = []
    seen: dict[tuple[str, int], int] = {}
    for path in shim_counters:
        report = shim.analyze(path, design, objects=objects, calibrate=calibrate,
                              skip_first=skip_first, wrap_threshold=wrap_threshold)
        for warning in report["warnings"]:
            if warning["code"] not in {w["code"] for w in warnings}:
                warnings.append(warning)
        for channel in report["channels"]:
            key = (channel["direction"], channel["channel"])
            if key in seen:
                warnings.append({"code": "W_DUPLICATE_CHANNEL",
                                 "detail": f"{key[0]}:{key[1]} is in more than one counters file; "
                                           "the first one wins (pass the run whose memtile "
                                           "counters you pair it with first)"})
                continue
            seen[key] = 1
            rows.append(dict(channel, counters=str(path)))

    # Every stream the design declares belongs in the table, even when this run's two shim
    # counters sampled another channel: an unsampled stream shows events but no count.
    sampled = {(row["direction"], row["channel"]) for row in rows}
    for declared in shim.parse_streams(design):
        key = (declared["direction"], declared["channel"])
        if key in sampled:
            continue
        sampled.add(key)
        rows.append({"direction": declared["direction"], "channel": declared["channel"],
                     "stream": declared["stream"], "granularity": shim.GRANULARITY.get(declared["direction"]),
                     "object_bytes": objects.get(declared["stream"]), "events": [],
                     "samples": 0, "tiles_per_sample": 0, "counters": None})
        warnings.append({"code": "I_UNSAMPLED",
                         "detail": f"{declared['direction']}:{declared['channel']} "
                                   f"({declared['stream']}) is in the design but this run's counters "
                                   "sampled another channel of the shim"})

    # the memtile counts the input objects; attribute them to one stream
    memtile_bds: list[int] = []
    memtile_meta: dict = {}
    if memtile_counters is not None:
        per_channel, memtile_meta = _memtile_samples(memtile_counters, wrap_threshold)
        if memtile_meta["wrapped"]:
            warnings.append({"code": "W_COUNTER_WRAP",
                             "detail": f"{memtile_meta['wrapped']} memtile sample(s) above the wrap "
                                       "threshold were excluded"})
        sel0 = per_channel.get(("S2MM", 0))
        sel1 = per_channel.get(("S2MM", 1))
        if sel0 and sel1 and sel0 == sel1:
            warnings.append({"code": "W_MIRRORED",
                             "detail": "the memtile's S2MM SEL0 and SEL1 report the same counts; "
                                       "they are one transfer stream, not two (do not add them)"})
        chosen = sel0 or sel1 or []
        if skip_first:
            chosen = chosen[skip_first:]
        memtile_bds = chosen
        inputs = sorted({row["stream"] for row in rows
                         if row["direction"] == "MM2S" and row.get("stream")})
        if memtile_stream is None:
            if len(inputs) == 1:
                memtile_stream = inputs[0]
            elif inputs:
                warnings.append({"code": "W_INPUT_SPLIT",
                                 "detail": f"the memtile counts all input objects but the design has "
                                           f"{inputs} streams; pass --memtile-stream to attribute "
                                           "them (the counters cannot split them)"})
        elif inputs and memtile_stream not in inputs:
            warnings.append({"code": "W_MEMTILE_STREAM",
                             "detail": f"--memtile-stream {memtile_stream} is not one of the design's "
                                       f"input streams {inputs}"})

    for row in rows:
        stream = row.get("stream")
        obj = row.get("object_bytes")
        row.pop("events_median", None)
        if row["granularity"] == "object" and obj and row.get("bytes"):
            row["bytes_median"] = row["bytes"][len(row["bytes"]) // 2]
            row["source"] = "measured"
        elif memtile_stream and stream == memtile_stream and obj and memtile_bds:
            row["memtile_bds"] = memtile_bds
            row["bytes"] = [bds * obj for bds in memtile_bds]
            row["bytes_median"] = row["bytes"][len(row["bytes"]) // 2]
            row["source"] = "measured (memtile)"
        elif calibrate and stream in calibrate:
            row["bytes_median"] = int(calibrate[stream])
            row["source"] = "calibrated"
        else:
            row["bytes_median"] = None
            row["source"] = None
        need = (necessary or {}).get(stream) if stream else None
        row["necessary"] = need
        row["amplification"] = (round(row["bytes_median"] / need, 4)
                                if need and row["bytes_median"] else None)

    for row in rows:
        if row["direction"] == "MM2S" and row["bytes_median"] is None and row.get("stream"):
            if not any(w["code"] == "I_GRANULARITY" for w in warnings):
                warnings.append({"code": "I_GRANULARITY",
                                 "detail": "the MM2S side counts descriptor tasks, not bytes: its rows "
                                           "stay byte-less unless the memtile counters or "
                                           "--calibrate supply them"})
    return {
        "schema": SCHEMA,
        "source": {"design": str(design), "shim": [str(p) for p in shim_counters],
                   "memtile": str(memtile_counters) if memtile_counters else None,
                   "wrap_threshold": wrap_threshold,
                   "objects": objects, "memtile_stream": memtile_stream,
                   "memtile_labels": memtile_meta.get("labels", [])},
        "streams": rows,
        "summary": {
            "streams": len(rows),
            "measured_bytes": sum(r["bytes_median"] or 0 for r in rows if r["source"] == "measured"),
            "with_bytes": sum(1 for r in rows if r["bytes_median"]),
        },
        "warnings": warnings,
    }
