#!/usr/bin/env python3
"""Build ``data.js`` for the offline XDNA viz dashboard.

Reads every ``docs/viz/data/*.viz.json`` file (``xdna.viz/v1``), validates the
envelope, and emits a single classic script assigning the datasets to
``window.XDNA_VIZ``.  No network, no bundler, no hand editing.

Usage:
    python3 docs/viz/web/build.py            # write docs/viz/web/data.js
    python3 docs/viz/web/build.py --check    # validate only, never write
    python3 docs/viz/web/build.py --out foo  # write somewhere else

The output is deterministic: rebuilding from unchanged JSON produces a
byte-identical data.js (there is deliberately no build timestamp).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE.parent / "data"
DEFAULT_OUT = HERE / "data.js"

SCHEMA = "xdna.viz/v1"
KINDS = ("timeline", "flame", "bars", "line", "histogram", "roofline",
         "diagnostics", "table", "lanes", "bundle_table", "bundle_stream")

# Presentation order used by the dashboard; unknown datasets are appended
# alphabetically so adding a new export keeps working without editing this file.
ORDER = (
    "trace_1core_timeline",
    "trace_1core_hierarchy",
    "trace_1core_host",
    "trace_1core_flame",
    "gelu_bundles",
    "model_bundles",
    "gelu_stream",
    "model_stream",
    "model_buffers",
    "gelu_traffic",
    "trace_1core_diagnostics",
    "trace_1core_launches",
    "trace_1core_lanes",
    "trace_1core_bandwidth",
    "sol",
    "roofline",
    "trace_1core_activity_timeline",
    "trace_1core_overlap",
    "bubble",
    "trace_1core_histogram",
    "pmode",
    "vliw",
    "readback",
    "coverage",
)

HEADER = """\
/* eslint-disable */
/*
 * GENERATED FILE - do not edit by hand.
 * Source : docs/viz/data/*.viz.json  (interface: docs/viz/README.md, schema.v1.json)
 * Builder: python3 docs/viz/web/build.py
 *
 * Classic script (file:// friendly): defines window.XDNA_VIZ with all
 * xdna.viz/v1 datasets keyed by their export file stem.
 */
"""


class BuildError(Exception):
    """Invalid input dataset."""


def _fail(name: str, message: str) -> None:
    raise BuildError(f"{name}: {message}")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _require(cond: bool, name: str, message: str) -> None:
    if not cond:
        _fail(name, message)


def validate(name: str, doc: Any) -> None:
    """Cheap structural checks; not a full JSON-Schema implementation."""
    _require(isinstance(doc, dict), name, "top level must be an object")
    for key in ("schema", "kind", "title", "palette", "payload"):
        _require(key in doc, name, f"missing required key {key!r}")
    _require(doc["schema"] == SCHEMA, name, f"schema must be {SCHEMA!r}")
    _require(doc["kind"] in KINDS, name, f"unknown kind {doc['kind']!r}")
    _require(isinstance(doc["title"], str) and doc["title"], name, "empty title")
    _require(isinstance(doc["palette"], dict), name, "palette must be an object")
    _require(isinstance(doc["payload"], dict), name, "payload must be an object")
    payload = doc["payload"]
    kind = doc["kind"]

    if kind == "timeline":
        tracks = payload.get("tracks")
        _require(isinstance(tracks, list) and tracks, name, "timeline.tracks is empty")
        for t in tracks:
            _require(isinstance(t, dict), name, "track must be an object")
            _require(isinstance(t.get("intervals"), list), name, "track.intervals must be a list")
            if "depth" in t:
                _require(isinstance(t["depth"], int) and t["depth"] >= 0, name, "track.depth must be a non-negative int")
            if "role" in t:
                _require(t["role"] in ("group", "row"), name, "track.role must be group|row")
            if t.get("parent") is not None:
                _require(isinstance(t["parent"], str) and t["parent"], name, "track.parent must be a string or null")
            for iv in t["intervals"]:
                for field in ("start", "end", "value"):
                    _require(_is_number(iv.get(field)), name, f"interval.{field} must be numeric")
                _require(iv["end"] >= iv["start"], name, "interval end < start")
                _require(isinstance(iv.get("category"), str) and iv["category"],
                         name, "interval.category must be a non-empty string (palette key)")
        dom = payload.get("x_domain")
        _require(isinstance(dom, list) and len(dom) == 2 and all(map(_is_number, dom)),
                 name, "timeline.x_domain must be [min, max]")
    elif kind == "flame":
        root = payload.get("root")
        _require(isinstance(root, dict), name, "flame.root must be an object")

        def walk(node: Any, path: str) -> None:
            _require(isinstance(node, dict), name, f"{path} must be an object")
            _require(isinstance(node.get("name"), str), name, f"{path}.name must be a string")
            _require(_is_number(node.get("value")), name, f"{path}.value must be numeric")
            for child in node.get("children") or []:
                walk(child, f"{path}.children[]")

        walk(root, "root")
    elif kind == "roofline":
        points = payload.get("points")
        ceilings = payload.get("ceilings")
        _require(isinstance(points, list) and points, name, "roofline.points is empty")
        for point in points:
            _require(isinstance(point, dict), name, "roofline point must be an object")
            for field in ("intensity", "throughput"):
                _require(_is_number(point.get(field)), name, f"roofline point.{field} must be numeric")
        _require(isinstance(ceilings, list) and ceilings, name, "roofline.ceilings is empty")
        for ceiling in ceilings:
            _require(isinstance(ceiling, dict), name, "roofline ceiling must be an object")
            _require(ceiling.get("type") in ("flat", "slope"), name,
                     "roofline ceiling.type must be flat|slope")
            if ceiling["type"] == "flat":
                _require(_is_number(ceiling.get("y")), name, "flat ceiling.y must be numeric")
            else:
                _require(_is_number(ceiling.get("slope")), name, "slope ceiling.slope must be numeric")
        if payload.get("distance") is not None:
            _require(_is_number(payload["distance"]), name, "roofline.distance must be numeric or null")
    elif kind == "diagnostics":
        items = payload.get("items")
        _require(isinstance(items, list), name, "diagnostics.items must be a list")
        for item in items:
            _require(isinstance(item, dict), name, "diagnostics item must be an object")
            _require(item.get("severity") in ("info", "warn", "error"), name,
                     "diagnostics item.severity must be info|warn|error")
            _require(isinstance(item.get("code"), str) and item["code"], name,
                     "diagnostics item.code must be a non-empty string")
            _require(isinstance(item.get("detail"), str), name,
                     "diagnostics item.detail must be a string")
    elif kind == "table":
        columns = payload.get("columns")
        rows = payload.get("rows")
        _require(isinstance(columns, list) and columns, name, "table.columns is empty")
        for col in columns:
            _require(isinstance(col.get("key"), str) and col["key"], name, "table column.key required")
            _require(isinstance(col.get("label"), str) and col["label"], name, "table column.label required")
            _require(col.get("type", "str") in ("int", "float", "str", "string"), name,
                     "table column.type must be int|float|str")
        _require(isinstance(rows, list), name, "table.rows must be a list")
        for row in rows:
            _require(isinstance(row, dict), name, "table row must be an object")
            for col in columns:
                _require(col["key"] in row, name, f"table row missing column {col['key']!r}")
    elif kind == "lanes":
        _require(_is_number(payload.get("bin_cycles")) and payload["bin_cycles"] > 0,
                 name, "lanes.bin_cycles must be positive")
        panels = payload.get("panels")
        _require(isinstance(panels, list) and panels, name, "lanes.panels is empty")
        for panel in panels:
            _require(isinstance(panel, dict), name, "lanes panel must be an object")
            _require(isinstance(panel.get("dispatch"), int), name, "lanes panel.dispatch must be an int")
            _require(isinstance(panel.get("name"), str), name, "lanes panel.name must be a string")
            xs = panel.get("x")
            _require(isinstance(xs, list) and xs and all(map(_is_number, xs)), name,
                     "lanes panel.x must be a numeric list")
            series = panel.get("series")
            _require(isinstance(series, dict) and series, name, "lanes panel.series is empty")
            for key, values in series.items():
                _require(isinstance(values, list) and len(values) == len(xs), name,
                         f"lanes series {key!r} length != x length")
    elif kind == "bundle_table":
        slots = payload.get("slot_order")
        loops = payload.get("loops")
        _require(isinstance(slots, list) and slots, name, "bundle_table.slot_order is empty")
        _require(all(isinstance(s, str) and s for s in slots), name,
                 "bundle_table.slot_order must be strings")
        _require(isinstance(loops, list) and loops, name, "bundle_table.loops is empty")
        for loop in loops:
            _require(isinstance(loop, dict), name, "bundle_table loop must be an object")
            _require(isinstance(loop.get("name"), str) and loop["name"], name,
                     "bundle_table loop.name required")
            _require(isinstance(loop.get("ii"), int) and loop["ii"] >= 1, name,
                     "bundle_table loop.ii must be a positive int")
            bundles = loop.get("bundles")
            _require(isinstance(bundles, list) and bundles, name,
                     "bundle_table loop.bundles is empty")
            for bundle in bundles:
                _require(isinstance(bundle, dict), name, "bundle_table bundle must be an object")
                _require(isinstance(bundle.get("index"), int), name, "bundle.index must be an int")
                _require(isinstance(bundle.get("slots"), dict), name, "bundle.slots must be an object")
                for key, value in bundle["slots"].items():
                    _require(key in slots, name, f"bundle.slots key {key!r} not in slot_order")
                    _require(_is_number(value), name, f"bundle.slots.{key} must be numeric")
                insns = bundle.get("instructions")
                _require(isinstance(insns, list) and all(isinstance(i, str) for i in insns),
                         name, "bundle.instructions must be a list of strings")
    elif kind == "bundle_stream":
        slots = payload.get("slot_order")
        functions = payload.get("functions")
        total = payload.get("total_bundles")
        cfg = payload.get("cfg")
        _require(isinstance(slots, list) and slots, name, "bundle_stream.slot_order is empty")
        _require(all(isinstance(s, str) and s for s in slots), name,
                 "bundle_stream.slot_order must be strings")
        _require(_is_number(total) and total > 0, name, "bundle_stream.total_bundles must be positive")
        _require(isinstance(functions, list) and functions, name, "bundle_stream.functions is empty")
        for f in functions:
            _require(isinstance(f, dict), name, "bundle_stream function must be an object")
            for field in ("name", "start", "count"):
                _require(field in f, name, f"bundle_stream function missing {field!r}")
            _require(isinstance(f["name"], str) and f["name"], name,
                     "bundle_stream function.name required")
            _require(_is_number(f["start"]) and _is_number(f["count"]), name,
                     "bundle_stream function start/count must be numeric")
            for field in ("ii", "iters", "bound", "cycles"):
                if f.get(field) is not None:
                    _require(_is_number(f[field]), name,
                             f"bundle_stream function.{field} must be numeric or null")
            lanes = f.get("slot_lanes")
            _require(isinstance(lanes, dict), name, "bundle_stream function.slot_lanes required")
            for key, values in lanes.items():
                _require(key in slots, name, f"bundle_stream slot_lanes key {key!r} not in slot_order")
                _require(isinstance(values, list) and all(isinstance(v, int) and v >= 0 for v in values),
                         name, f"bundle_stream slot_lanes.{key} must be an int list")
            bundles = f.get("bundles")
            _require(isinstance(bundles, list) and bundles, name,
                     "bundle_stream function.bundles is empty")
            for bundle in bundles:
                _require(isinstance(bundle.get("index"), int), name,
                         "bundle_stream bundle.index must be int")
                values = bundle.get("slots")
                _require(isinstance(values, list) and len(values) == len(slots), name,
                         f"bundle_stream bundle.slots must be {len(slots)} ints")
                _require(all(isinstance(v, int) and v >= 0 for v in values), name,
                         "bundle_stream bundle.slots values must be non-negative ints")
                _require(isinstance(bundle.get("instructions"), list), name,
                         "bundle_stream bundle.instructions must be a list")
            for loop in f.get("loops") or []:
                _require(isinstance(loop, dict), name, "bundle_stream loop must be an object")
                _require(_is_number(loop.get("start")) and _is_number(loop.get("end")), name,
                         "bundle_stream loop start/end must be numeric")
                _require(_is_number(loop.get("bundles")), name,
                         "bundle_stream loop.bundles must be numeric")
        _require(isinstance(cfg, dict), name, "bundle_stream.cfg required")
        nodes = cfg.get("nodes")
        edges = cfg.get("edges")
        _require(isinstance(nodes, list) and nodes, name, "bundle_stream.cfg.nodes is empty")
        _require(isinstance(edges, list), name, "bundle_stream.cfg.edges must be a list")
        node_ids = set()
        for node in nodes:
            _require(isinstance(node, dict), name, "bundle_stream cfg node must be an object")
            for field in ("id", "label", "function", "start", "end", "bundles"):
                _require(field in node, name, f"bundle_stream cfg node missing {field!r}")
            _require(isinstance(node["id"], str) and node["id"], name,
                     "bundle_stream cfg node.id required")
            _require(node["id"] not in node_ids, name,
                     f"duplicate cfg node id {node['id']!r}")
            node_ids.add(node["id"])
            _require(_is_number(node["start"]) and _is_number(node["end"]) and
                     _is_number(node["bundles"]), name,
                     "bundle_stream cfg node start/end/bundles must be numeric")
        for edge in edges:
            _require(isinstance(edge, dict), name, "bundle_stream cfg edge must be an object")
            _require(edge.get("from") in node_ids and edge.get("to") in node_ids, name,
                     "bundle_stream cfg edge references unknown node")
            _require(edge.get("kind") in ("next", "loop"), name,
                     "bundle_stream cfg edge.kind must be next|loop")
            if edge.get("kind") == "loop":
                _require(_is_number(edge.get("iters")), name,
                         "bundle_stream loop edge.iters must be numeric")
    elif kind == "bars":
        _require(isinstance(payload.get("categories"), list), name, "bars.categories required")
        series = payload.get("series")
        _require(isinstance(series, list) and series, name, "bars.series is empty")
        for s in series:
            _require(isinstance(s.get("name"), str), name, "series.name must be a string")
            _require(isinstance(s.get("values"), list), name, "series.values must be a list")
            _require(len(s["values"]) == len(payload["categories"]), name,
                     "series.values length != categories length")
    elif kind == "line":
        _require(isinstance(payload.get("x"), list), name, "line.x required")
        series = payload.get("series")
        _require(isinstance(series, list) and series, name, "line.series is empty")
        for s in series:
            _require(isinstance(s.get("points"), list), name, "series.points must be a list")
            for point in s["points"]:
                _require(isinstance(point, list) and len(point) == 2 and all(map(_is_number, point)),
                         name, "line point must be [x, y]")
        for a in payload.get("annotations") or []:
            _require(_is_number(a.get("y")), name, "annotation.y must be numeric")
    elif kind == "histogram":
        bins = payload.get("bins")
        _require(isinstance(bins, list) and bins, name, "histogram.bins is empty")
        for b in bins:
            for field in ("x0", "x1", "count"):
                _require(_is_number(b.get(field)), name, f"bin.{field} must be numeric")


def summarize(doc: dict[str, Any]) -> str:
    kind = doc["kind"]
    payload = doc["payload"]
    if kind == "timeline":
        tracks = payload["tracks"]
        intervals = sum(len(t["intervals"]) for t in tracks)
        suspects = sum(1 for t in tracks for i in t["intervals"] if i["category"] == "suspect")
        return f"timeline  {len(tracks)} tracks / {intervals} intervals / {suspects} suspect"
    if kind == "flame":
        nodes = 0
        suspects = 0
        stack = [payload["root"]]
        while stack:
            node = stack.pop()
            nodes += 1
            if (node.get("meta") or {}).get("suspect"):
                suspects += 1
            stack.extend(node.get("children") or [])
        return f"flame     {nodes} nodes / {suspects} suspect"
    if kind == "roofline":
        p = payload
        return (f"roofline  {len(p.get('points') or [])} point(s) / "
                f"{len(p.get('ceilings') or [])} ceilings")
    if kind == "diagnostics":
        items = payload.get("items") or []
        counts = {"info": 0, "warn": 0, "error": 0}
        for item in items:
            counts[item.get("severity", "info")] += 1
        return f"diagnostics {len(items)} items / {counts['warn']} warn / {counts['error']} error"
    if kind == "table":
        return f"table     {len(payload.get('columns') or [])} columns / {len(payload.get('rows') or [])} rows"
    if kind == "lanes":
        panels = payload.get("panels") or []
        bins = len(panels[0].get("x") or []) if panels else 0
        nseries = len(panels[0].get("series") or {}) if panels else 0
        return f"lanes     {len(panels)} panels / {bins} bins / {nseries} series"
    if kind == "bundle_stream":
        functions = payload.get("functions") or []
        return (f"stream    {len(functions)} functions / {payload.get('total_bundles')} bundles / "
                f"{len(payload.get('slot_order') or [])} slots")
    if kind == "bundle_table":
        loops = payload.get("loops") or []
        bundles = sum(len(loop.get("bundles") or []) for loop in loops)
        return f"bundle_table {len(loops)} loops / {bundles} bundles / {len(payload.get('slot_order') or [])} slots"
    if kind == "bars":
        p = payload
        return (f"bars      {len(p['categories'])} categories / {len(p['series'])} series / "
                f"{'stacked' if p.get('stacked') else 'grouped'}")
    if kind == "line":
        p = payload
        points = sum(len(s["points"]) for s in p["series"])
        return f"line      {len(p['series'])} series / {points} points / {len(p.get('annotations') or [])} annotations"
    if kind == "histogram":
        return f"histogram {len(payload['bins'])} bins"
    return kind


RAW_FILES = ("model_buffers.json", "gelu_traffic.json", "model_trace_kernels.json", "model_dispatch.json", "traffic_split.json", "traffic_split_bars.json")


def wrap_model_buffers(raw: dict[str, Any]) -> dict[str, Any]:
    ll = raw["little_law"]
    columns = ll["per_column"]
    needed_1us = next(item["bytes_needed_per_column"] for item in ll["needed"]
                     if item["latency_us"] == 1.0)
    return {
        "schema": SCHEMA,
        "kind": "bars",
        "title": "Buffer streams",
        "subtitle": "9B decode design · 8 columns · FIFO depth is latency hiding",
        "palette": {"in flight": "#3470c8", "needed at 1 µs": "#e68c28"},
        "payload": {
            "categories": [f"col {item['column']}" for item in columns],
            "series": [
                {"name": "in flight", "values": [item["in_flight_bytes"] for item in columns]},
                {"name": "needed at 1 µs", "values": [needed_1us for _ in columns]},
            ],
            "y_label": "bytes per column",
            "stacked": False,
            "little_law": ll,
            "groups": raw.get("groups"),
            "streams": raw.get("streams"),
            "total_in_flight_bytes": raw.get("total_in_flight_bytes"),
            "warnings": raw.get("warnings", []),
            "source": raw.get("source"),
            "raw_schema": raw.get("schema"),
        },
    }


def wrap_gelu_traffic(raw: dict[str, Any]) -> dict[str, Any]:
    columns = [
        {"key": "channel", "label": "channel", "type": "str"},
        {"key": "direction", "label": "direction", "type": "str"},
        {"key": "bds", "label": "BDs", "type": "int"},
        {"key": "object_bytes", "label": "object", "type": "int", "unit": "B"},
        {"key": "bytes", "label": "bytes", "type": "int", "unit": "B"},
    ]
    rows = []
    for channel in raw["channels"]:
        rows.append({
            "channel": channel["channel"],
            "direction": channel["direction"],
            "bds": channel["bds"],
            "object_bytes": channel["object_bytes"],
            "bytes": channel["bytes"],
        })
    return {
        "schema": SCHEMA,
        "kind": "table",
        "title": "GELU traffic",
        "subtitle": "2 channels · 131072 bytes moved · amplification 1.00×",
        "palette": {"moved": "#3470c8", "needed": "#3c965a"},
        "payload": {
            "columns": columns,
            "rows": rows,
            "amplification": raw.get("amplification"),
            "amplification_basis": raw.get("amplification_basis"),
            "total_moved_bytes": raw.get("total_moved_bytes"),
            "design_bytes_per_dispatch": raw.get("design_bytes_per_dispatch"),
            "source": raw.get("source"),
            "raw_schema": raw.get("schema"),
        },
    }


def wrap_model_trace_kernels(raw: dict[str, Any]) -> dict[str, Any]:
    kernels = raw.get("kernels") or []
    rows = []
    for kernel in kernels:
        tiles = len(kernel.get("tiles") or [])
        windows = kernel.get("windows")
        rows.append({
            "dispatch": kernel.get("dispatch"),
            "windows": windows,
            "tiles": tiles,
            "median_cycles": kernel.get("median_cycles"),
            "total_cycles": kernel.get("total_cycles"),
            "windows_per_tile": round(windows / tiles, 1) if tiles else None,
        })
    columns = [
        {"key": "dispatch", "label": "dispatch", "type": "int"},
        {"key": "windows", "label": "windows", "type": "int"},
        {"key": "tiles", "label": "tiles", "type": "int"},
        {"key": "median_cycles", "label": "median", "type": "float", "unit": "cycles"},
        {"key": "total_cycles", "label": "total", "type": "float", "unit": "cycles"},
        {"key": "windows_per_tile", "label": "windows / tile", "type": "float"},
    ]
    total_windows = sum(k.get("windows", 0) for k in kernels)
    return {
        "schema": SCHEMA,
        "kind": "table",
        "title": "Kernel calls per dispatch",
        "subtitle": "0.6B decode · win=tile · 4 dispatches",
        "palette": {"dispatch": "#3470c8", "window": "#3c965a"},
        "payload": {
            "columns": columns,
            "rows": rows,
            "dispatch_source": raw.get("dispatch_source"),
            "summary": raw.get("summary"),
            "warnings": raw.get("warnings", []),
            "env": raw.get("env"),
            "tiles": raw.get("tiles"),
            "windows_total": total_windows,
            "dispatches": len(kernels),
            "median_window_cycles": 999,
            "raw_schema": raw.get("schema"),
        },
    }


def wrap_model_dispatch(raw: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for item in raw.get("dispatches") or []:
        wall = item.get("wall_us")
        tax = item.get("tax_us")
        windows = item.get("windows")
        tiles = item.get("tiles") or 0
        rows.append({
            "dispatch": item.get("dispatch"),
            "wall_us": wall,
            "tax_us": tax,
            "tax_pct": round(100.0 * tax / wall, 2) if wall else None,
            "windows": windows,
            "windows_per_tile": round(windows / tiles, 1) if tiles else None,
            "median_cycles": item.get("median_cycles"),
            "warmup": bool(item.get("warmup")),
        })
    columns = [
        {"key": "dispatch", "label": "dispatch", "type": "int"},
        {"key": "wall_us", "label": "wall", "type": "float", "unit": "us"},
        {"key": "tax_us", "label": "host tax", "type": "float", "unit": "us"},
        {"key": "tax_pct", "label": "tax % of wall", "type": "float", "unit": "%"},
        {"key": "windows", "label": "windows", "type": "int"},
        {"key": "windows_per_tile", "label": "windows / tile", "type": "float"},
        {"key": "median_cycles", "label": "median", "type": "float", "unit": "cycles"},
    ]
    return {
        "schema": SCHEMA,
        "kind": "table",
        "title": "Per-dispatch panorama",
        "subtitle": "0.6B decode · wall, host tax and windows per dispatch",
        "palette": {"wall": "#3470c8", "tax": "#e68c28", "windows": "#3c965a"},
        "payload": {
            "columns": columns,
            "rows": rows,
            "summary": raw.get("summary"),
            "warnings": raw.get("warnings", []),
            "raw_schema": raw.get("schema"),
        },
    }


def wrap_traffic_split(raw: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for stream in raw.get("streams") or []:
        events = stream.get("events") or []
        rows.append({
            "stream": stream.get("stream"),
            "dir_ch": f"{stream.get('direction')}:{stream.get('channel')}",
            "granularity": stream.get("granularity"),
            "events_per_dispatch": events[0] if events else None,
            "bytes_per_dispatch": stream.get("bytes_median"),
            "necessary": stream.get("necessary"),
            "amplification": stream.get("amplification"),
            "source": stream.get("source") or "unmeasured (events only)",
        })
    columns = [
        {"key": "stream", "label": "stream", "type": "str"},
        {"key": "dir_ch", "label": "dir:ch", "type": "str"},
        {"key": "granularity", "label": "granularity", "type": "str"},
        {"key": "events_per_dispatch", "label": "events / dispatch", "type": "int"},
        {"key": "bytes_per_dispatch", "label": "bytes / dispatch", "type": "int", "unit": "B"},
        {"key": "necessary", "label": "necessary", "type": "int", "unit": "B"},
        {"key": "amplification", "label": "amp", "type": "float"},
        {"key": "source", "label": "source", "type": "str"},
    ]
    return {
        "schema": SCHEMA,
        "kind": "table",
        "title": "Array-edge traffic split",
        "subtitle": "0.6B Q4_1 · measured shim + memtile attribution",
        "palette": {"A": "#3470c8", "C": "#3c965a", "D": "#e68c28", "X": "#969696"},
        "payload": {
            "columns": columns,
            "rows": rows,
            "summary": raw.get("summary"),
            "warnings": raw.get("warnings", []),
            "source": raw.get("source"),
            "streams": raw.get("streams"),
            "raw_schema": raw.get("schema"),
        },
    }


def wrap_identity(raw: dict[str, Any]) -> dict[str, Any]:
    return raw


def load_raw_datasets() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    datasets: dict[str, Any] = {}
    sources: list[dict[str, Any]] = []
    wrappers = {
        "model_buffers": wrap_model_buffers,
        "gelu_traffic": wrap_gelu_traffic,
        "model_trace_kernels": wrap_model_trace_kernels,
        "model_dispatch": wrap_model_dispatch,
        "traffic_split": wrap_traffic_split,
        "traffic_split_bars": wrap_identity,
    }
    for filename in RAW_FILES:
        path = DATA_DIR / filename
        key = path.name[: -len(".json")]
        try:
            raw_bytes = path.read_bytes()
            raw = json.loads(raw_bytes)
        except (OSError, json.JSONDecodeError) as exc:
            raise BuildError(f"{path.name}: {exc}") from exc
        doc = wrappers[key](raw)
        validate(path.name, doc)
        datasets[key] = doc
        sources.append({
            "name": path.name,
            "bytes": len(raw_bytes),
            "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        })
    return datasets, sources


def load_datasets() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    files = sorted(DATA_DIR.glob("*.viz.json"))
    if not files:
        raise BuildError(f"no *.viz.json under {DATA_DIR}")

    datasets: dict[str, Any] = {}
    sources: list[dict[str, Any]] = []
    for path in files:
        name = path.name[: -len(".viz.json")]
        try:
            raw = path.read_bytes()
            doc = json.loads(raw)
        except (OSError, json.JSONDecodeError) as exc:
            raise BuildError(f"{path.name}: {exc}") from exc
        validate(path.name, doc)
        datasets[name] = doc
        sources.append({
            "name": path.name,
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        })

    raw_datasets, raw_sources = load_raw_datasets()
    for key, doc in raw_datasets.items():
        datasets[key] = doc
    sources.extend(raw_sources)

    ordered = {k: datasets[k] for k in ORDER if k in datasets}
    for k in sorted(datasets):
        ordered.setdefault(k, datasets[k])
    return ordered, sources


def render_js(datasets: dict[str, Any], sources: list[dict[str, Any]]) -> str:
    canonical = json.dumps(datasets, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    meta = {
        "schema": SCHEMA,
        "generator": "docs/viz/web/build.py",
        "digest": digest,
        "datasets": len(datasets),
        "sources": sources,
    }
    payload = json.dumps(datasets, ensure_ascii=False, indent=2, sort_keys=False)
    meta_js = json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=False)
    return (
        f"{HEADER}\n"
        f"window.XDNA_VIZ = {payload};\n\n"
        f"window.XDNA_VIZ_BUILD = {meta_js};\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="output path (default: data.js)")
    parser.add_argument("--check", action="store_true", help="validate inputs only; write nothing")
    args = parser.parse_args(argv)

    try:
        datasets, sources = load_datasets()
        js = render_js(datasets, sources)
    except BuildError as exc:
        print(f"build.py: error: {exc}", file=sys.stderr)
        return 1

    out = Path(args.out)
    print(f"xdna.viz build  ({len(datasets)} datasets, {sum(s['bytes'] for s in sources)} bytes of JSON)")
    for name, doc in datasets.items():
        print(f"  {name:24s} {summarize(doc)}")
    if args.check:
        print("check only: inputs valid, nothing written")
        return 0
    out.write_text(js, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
