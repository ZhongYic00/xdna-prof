# xdna-prof

Profiling tools for AMD XDNA (aie2p) kernels, built around the fact that the array
is **statically scheduled**: the compiler already knows the ideal cycle count, so
pipeline bubbles are a subtraction and SOL is an accounting problem, not a sampling
problem.

**Status: M0 (static) implemented; M1 (counters) in progress.**

| tool | layer | device | output |
|---|---|---|---|
| `xdna-sched` | static: schedule, VLIW mix, bubble, SOL, txn diff | none | `xdna.sched/v1`, `xdna.analysis/v1` |
| `xdna-prof` (M1) | counters / trace / clock model | read-only | `xdna.prof/v1` |

Design notes live in the AIE workspace:
`~/Packages/NPU/docs/notes/2026-12-04-xdna-profiling-tooling-plan.md`.

## Run

The M0 tool imports `artlite.measure_ii` (the source of truth for II/NS/ZOL) and
Peano's clang.  Use artlite's venv:

```bash
bin/xdna-sched machine
bin/xdna-sched schedule path/to/kernel.cc --json /tmp/s.json
bin/xdna-sched analyze /tmp/s.json --macs 1000000 --bytes 1000000 --json -
bin/xdna-sched txn buildA buildB --diff
```

`XDNA_PYTHON` overrides the interpreter; `XDNA_MACHINE` overrides `machine.json`.

## What the numbers mean

- `bubble.ideal_cycles` — sum of the **top-level** loops' `prologue + iters*II + epilogue`.
- `bubble.ramp` — prologue+epilogue / ideal (short trips pay it).
- `bubble.schedule_gap` — `Σ max(0, II-bound)*iters / ideal`; `bound` is the per-iteration
  resource bound from `measure_ii` (slot counts, not RecMII).
- `bubble.spill_tax` — spill/reload instructions / issued slots (an issue-slot fraction,
  not a cycle count; the latency depends on the loop).
- `bubble.unaccounted` — only with `--measured-cycles`: measured − ideal.  Non-zero
  means time outside the measured window (host gap, dispatch floor), not a mystery stall.
- `sol.slot` — busiest slot ops / cycles (1 op/slot/cycle).
- `sol.mac` — MACs / (cycles × 512 int8 or 256 bf16).
- `sol.ddr` — bytes / (cycles × 27.6 B/cyc) for this machine.
- `roofline.distance` — roof / achieved; 1.0 is on the roof.

Missing shape inputs stay `null` with a warning; the tool never guesses.

## Determinism

`schedule`/`analyze`/`txn`/`asm` are T0: same source + same toolchain + same
`machine.json` produce the same JSON (no timestamps).  Different llvm-aie versions
are not comparable; the version is in `env.toolchain`.

## Tests

```bash
~/Github/artlite/.venv/bin/python -m pytest tests -q
```

`tests/test_sched.py` uses the first cached artlite RTC kernel and is skipped when
no cache exists.
