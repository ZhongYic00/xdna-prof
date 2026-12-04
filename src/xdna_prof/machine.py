"""Machine constants for aie2p (Strix Point), loaded from ``machine.json``.

All ceilings are split into ``measured`` and ``spec`` in the JSON's provenance
block; callers must not silently mix them.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

_REQUIRED = (
    "schema",
    "clock_hz",
    "mac_per_cycle_per_core",
    "slots",
    "ports",
    "bytes_per_cycle",
    "limits",
)


def _default_path() -> Path:
    env = os.environ.get("XDNA_MACHINE")
    if env:
        return Path(env)
    return Path(__file__).with_name("machine.json")


@lru_cache(maxsize=None)
def load(path: str | None = None) -> dict:
    p = Path(path) if path else _default_path()
    with p.open("r", encoding="utf-8") as f:
        data = json.load(f)
    missing = [k for k in _REQUIRED if k not in data]
    if missing:
        raise ValueError(f"{p}: missing machine keys {missing}")
    if data.get("schema") != "xdna.machine/v1":
        raise ValueError(f"{p}: unsupported machine schema {data.get('schema')!r}")
    return data


def clock_hz(machine: dict | None = None) -> int:
    return int((machine or load())["clock_hz"])


def peak_mac_per_cycle(machine: dict | None = None, dtype: str = "int8") -> int:
    m = machine or load()
    try:
        return int(m["mac_per_cycle_per_core"][dtype])
    except KeyError as exc:
        raise ValueError(f"unknown dtype {dtype!r}; have {sorted(m['mac_per_cycle_per_core'])}") from exc


def bytes_per_cycle(machine: dict | None = None, level: str = "ddr_read") -> float:
    m = machine or load()
    try:
        return float(m["bytes_per_cycle"][level])
    except KeyError as exc:
        raise ValueError(f"unknown level {level!r}; have {sorted(m['bytes_per_cycle'])}") from exc


def limits(machine: dict | None = None) -> dict:
    return (machine or load())["limits"]
