"""Counter sections, planning, artlite adapter and report assembly (M1)."""

from __future__ import annotations

import json
import math
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from xdna_prof import machine as machine_mod

_SECTION_DIR = Path(__file__).with_name("sections")
_MAX_PER_MODULE = {"core": 4, "mem": 2, "mt": 4, "sh": 2}
# Measured on this host: artlite's H-clock host track calls the driver's clock query,
# 3.73 ms/call.  With HOST_TRACKS=0 the sampled dispatch cost is the counter readback only.
HOST_TRACK_US = 3700.0
_TILE_RE = re.compile(r"tile\((\d+),(\d+)\)")


# --------------------------------------------------------------------------- sections
def load_section(name_or_path: str) -> dict:
    """Load a named section (``window``/``stalls``/``banks``) or a JSON path."""
    p = Path(name_or_path)
    if not p.is_file():
        p = _SECTION_DIR / f"{name_or_path}.json"
    if not p.is_file():
        raise FileNotFoundError(f"unknown section {name_or_path!r}; have "
                                f"{[x.stem for x in sorted(_SECTION_DIR.glob('*.json'))]}")
    with p.open("r", encoding="utf-8") as f:
        sec = json.load(f)
    if sec.get("schema") != "xdna.pti.section/v1":
        raise ValueError(f"{p}: unsupported section schema {sec.get('schema')!r}")
    if not sec.get("pairs"):
        raise ValueError(f"{p}: empty pairs")
    return sec


def split_pair(spec: str) -> tuple[str, str]:
    """``33:34`` -> (core, 33:34); ``m:77:77`` -> (mem, 77:77)."""
    parts = spec.split(":")
    if len(parts) == 2:
        return "core", spec
    if len(parts) == 3:
        module, start, stop = parts
        module = {"m": "mem", "mt": "mt", "sh": "sh", "core": "core", "mem": "mem"}.get(module, module)
        if module not in _MAX_PER_MODULE:
            raise ValueError(f"unknown counter module {module!r} in {spec!r}")
        return module, f"{start}:{stop}"
    raise ValueError(f"bad counter pair {spec!r}; want start:stop or module:start:stop")


# Conservative allowlist of counter event ids verified in the AIE2P map / artlite.
# The register address itself comes from artlite's npu_regs; this is the second gate
# that refuses an unknown id before any ioctl is issued.
_ALLOWED = {
    "core": set([1, 23, 24, 25, 26, 28, 29, 33, 34, 37, 38, 39, 44, 45]),
    "mem": set(range(16, 85)),
    "mt": set(range(0, 161)),
    "sh": set(range(0, 129)),
}


def validate_pairs(pairs: list[str]) -> list[str]:
    """Refuse event ids outside the allowlist; return normalised pairs."""
    out = []
    for spec in pairs:
        module, pair = split_pair(spec)
        start, stop = (int(x, 0) for x in pair.split(":"))
        if start not in _ALLOWED[module] or stop not in _ALLOWED[module]:
            raise ValueError(f"{spec}: event id outside the {module} allowlist "
                             f"({sorted(_ALLOWED[module])[:6]}...); look it up in the AIE2P map first")
        out.append(spec)
    return out


def modules(pairs: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for spec in pairs:
        module, pair = split_pair(spec)
        out.setdefault(module, []).append(pair)
    return out


# --------------------------------------------------------------------------- planning
@dataclass
class Plan:
    section: str
    pairs: list[str]
    tiles: int
    sample_every: int
    per_sample_us: float
    per_dispatch_us: float
    total_us: float | None
    reads_per_sample: int
    read_us: float = 20.0
    host_track_us: float = 0.0
    warnings: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "section": self.section,
            "pairs": self.pairs,
            "tiles": self.tiles,
            "sample_every": self.sample_every,
            "reads_per_sample": self.reads_per_sample,
            "read_us": self.read_us,
            "host_track_us": round(self.host_track_us, 3),
            "per_sample_us": round(self.per_sample_us, 3),
            "per_dispatch_us": round(self.per_dispatch_us, 3),
            "total_us": round(self.total_us, 3) if self.total_us is not None else None,
            "warnings": self.warnings,
        }


def plan(section: dict, *, tiles: int, sample_every: int, budget_us: float | None = None,
         dispatches: int | None = None, host_tracks: bool = True,
         read_us: float = 20.0) -> Plan:
    if tiles <= 0:
        raise ValueError("tiles must be > 0")
    if sample_every <= 0:
        raise ValueError("sample_every must be > 0")
    pairs = validate_pairs(list(section["pairs"]))
    by_module = modules(pairs)
    warnings = []
    for module, plist in by_module.items():
        limit = _MAX_PER_MODULE[module]
        if len(plist) > limit:
            raise ValueError(f"{section['name']}: {len(plist)} {module} pairs > {limit} counters")
        if len(plist) == limit:
            warnings.append({"code": "W_ALL_COUNTERS",
                             "detail": f"all {limit} {module} counters used; no room for a second pass"})

    cost = float(read_us)
    reads = tiles * len(pairs)
    host_us = HOST_TRACK_US if host_tracks else 0.0
    per_sample = reads * cost + host_us
    per_dispatch = per_sample / sample_every
    total = None
    if dispatches is not None:
        total = per_sample * math.ceil(dispatches / sample_every)
    if budget_us is not None and per_dispatch > budget_us:
        need = math.ceil(per_sample / budget_us)
        warnings.append({"code": "W_OVER_BUDGET",
                         "detail": f"{per_dispatch:.0f} us/dispatch > budget {budget_us:.0f} us; "
                                   f"use --sample-every {need}"})
    if section.get("caveats"):
        warnings.append({"code": "I_CAVEAT", "detail": section["caveats"]})
    return Plan(section["name"], pairs, tiles, sample_every, per_sample, per_dispatch,
                total, reads, cost, host_us, warnings)


def env_for(section: dict, *, sample_every: int, out_dir: str | Path,
            host_tracks: bool = True) -> dict[str, str]:
    """The documented artlite switches; the only supported adapter in M1."""
    return {
        "ARTLITE_PROFILE": "1",
        "ARTLITE_PROFILE_COUNTERS": ",".join(section["pairs"]),
        "ARTLITE_PROFILE_SAMPLE_EVERY": str(sample_every),
        "ARTLITE_PROFILE_DIR": str(out_dir),
        "ARTLITE_PROFILE_HOST_TRACKS": "1" if host_tracks else "0",
    }


# --------------------------------------------------------------------------- parsing
def _module_of(path: Path) -> str:
    name = path.name
    if name.endswith("_mt_counters.json"):
        return "mt"
    if name.endswith("_sh_counters.json"):
        return "sh"
    return "core"


def parse_chrome(path: str | Path) -> dict:
    """Parse the Chromium JSON that artlite's ``Profiler`` writes.

    Metadata: ``process_name`` for each tile (pid 1..N), ``thread_name`` for each
    counter label (tid 1..M).  Counter events: ``cat=npu_counter``, ts in us since
    the Profiler was created; host events: pid 0, ``cat=host``.
    """
    p = Path(path)
    events = json.loads(p.read_text(encoding="utf-8"))
    tile_names: dict[int, str] = {}
    thread_names: dict[tuple[int, int], str] = {}
    for e in events:
        if e.get("ph") != "M":
            continue
        if e.get("name") == "process_name":
            pid = int(e["pid"])
            name = str(e["args"]["name"])
            if pid > 0:
                tile_names[pid] = name
        elif e.get("name") == "thread_name":
            thread_names[(int(e["pid"]), int(e["tid"]))] = str(e["args"]["name"])

    counters, host = [], []
    for e in events:
        if e.get("ph") != "C":
            continue
        if e.get("cat") == "npu_counter":
            pid, tid = int(e["pid"]), int(e["tid"])
            label = thread_names.get((pid, tid), f"counter{tid}")
            name = tile_names.get(pid, f"pid{pid}")
            m = _TILE_RE.search(name)
            tile = [int(m.group(1)), int(m.group(2))] if m else None
            module = _module_of(p)
            for prefix in ("core", "mem", "mt", "sh"):
                if label.startswith(prefix + ":"):
                    module, label = prefix, label[len(prefix) + 1:]
                    break
            counters.append({
                "tile": tile,
                "module": module,
                "counter": label,
                "ts_us": float(e["ts"]),
                "value": int(e["args"]["value"]),
            })
        elif e.get("cat") == "host":
            host.append({"name": e["name"], "ts_us": float(e["ts"]), "value": float(e["args"]["value"])})

    counters.sort(key=lambda x: (x["ts_us"], x["module"], tuple(x["tile"] or (-1, -1)), x["counter"]))
    samples = 0
    last = None
    for c in counters:
        if last is None or abs(c["ts_us"] - last) > 1e-6:
            samples += 1
            last = c["ts_us"]
    return {"path": str(p), "module": _module_of(p), "counters": counters,
            "host": host, "samples": samples, "tiles": sorted(tile_names.values())}


def collect(out_dir: str | Path) -> list[dict]:
    files = sorted(Path(out_dir).glob("*_counters.json")) + sorted(Path(out_dir).glob("counters.json"))
    return [parse_chrome(f) for f in files]


# --------------------------------------------------------------------------- report
def report(*, section: dict, plan_obj: Plan, command: list[str] | None,
           returncode: int | None, out_dir: str | Path, parsed: list[dict],
           mode: str = "counters", host_tracks: bool = True,
           extra_warnings: list[dict] | None = None) -> dict:
    machine = machine_mod.load()
    tiles = [t for p in parsed for t in p.get("tiles", [])]
    metrics = [m for p in parsed for m in p["counters"]]
    host = [h for p in parsed for h in p["host"]]
    warnings = list(plan_obj.warnings)
    for p in parsed:
        if not p["counters"]:
            warnings.append({"code": "W_EMPTY", "detail": f"{p['path']}: no npu_counter events"})
    if returncode not in (0, None):
        warnings.append({"code": "W_RC", "detail": f"command exited {returncode}; partial report"})
    if extra_warnings:
        warnings.extend(extra_warnings)
    if not parsed:
        warnings.append({"code": "W_NO_FILES", "detail": f"no *_counters.json under {out_dir}"})

    hclock = sorted(h["value"] for h in host if h["name"] == "H clock MHz")
    clock_hz = machine["clock_hz"]
    if hclock:
        med = hclock[len(hclock) // 2]
        if med < clock_hz / 1e6 * 0.9:
            warnings.append({"code": "W_CLOCK_GATED",
                             "detail": f"H clock {med:.0f} MHz < {clock_hz/1e6:.0f} MHz nominal: "
                                       "default pmode gates stalled cores; counts can undercount. "
                                       "Use `xrt-smi configure --pmode turbo` before counting."})

    def _sum(prefix: str) -> int:
        return sum(int(m["value"]) for m in metrics if m["counter"].startswith(prefix))

    window_cycles = _sum("INSTR_EVENT_0->INSTR_EVENT_1")
    window_count = _sum("INSTR_EVENT_0->INSTR_EVENT_0")
    derived = {
        "window_cycles": window_cycles,
        "window_count": window_count,
        "avg_cycles_per_window": (round(window_cycles / window_count, 3) if window_count else None),
        "level_cycles": {m["counter"]: int(m["value"]) for m in metrics
                         if m["counter"].startswith(("LOCK_STALL->", "MEMORY_STALL->",
                                                     "STREAM_STALL->", "CASCADE_STALL->"))},
    }

    return {
        "schema": "xdna.prof/v1",
        "mode": mode,
        "env": {
            "tool": "xdna-prof/0.1.0",
            "machine": {"schema": machine["schema"], "name": machine.get("name"),
                        "clock_hz": machine["clock_hz"]},
            "config": {"section": section["name"], "pairs": section["pairs"],
                       "sample_every": plan_obj.sample_every, "tiles": plan_obj.tiles,
                       "host_tracks": host_tracks},
            "env_vars": env_for(section, sample_every=plan_obj.sample_every, out_dir=out_dir,
                                host_tracks=host_tracks),
        },
        "run": {
            "command": command,
            "returncode": returncode,
            "out_dir": str(out_dir),
            "files": [p["path"] for p in parsed],
            "samples": sum(p["samples"] for p in parsed),
            "tiles": sorted(set(tiles)),
        },
        "plan": plan_obj.as_dict(),
        "metrics": metrics,
        "derived": derived,
        "host": host,
        "warnings": warnings,
    }


def run_command(command: list[str], *, out_dir: str | Path, section: dict, sample_every: int,
                timeout_s: float | None = None, host_tracks: bool = True) -> tuple[int, list[dict]]:
    """Run the user's command with the artlite profiling environment set."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    env = dict(**__import__("os").environ)
    env.update(env_for(section, sample_every=sample_every, out_dir=out, host_tracks=host_tracks))
    proc = subprocess.run(command, env=env, timeout=timeout_s)
    return proc.returncode, collect(out)
