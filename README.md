# xdna-prof

Profiling tools for AMD XDNA (aie2p) kernels, built around the fact that the array
is **statically scheduled**: the compiler already knows the ideal cycle count, so
pipeline bubbles are a subtraction and SOL is an accounting problem, not a sampling
problem.

**Status: M0 (static) and M1 (counters) implemented and verified on this machine.**

| tool | layer | device | output |
|---|---|---|---|
| `xdna-sched` | static: schedule, VLIW mix, bubble, SOL, txn diff | none | `xdna.sched/v1`, `xdna.analysis/v1` |
| `xdna-prof` (M1) | counters via the artlite adapter | read-only | `xdna.prof/v1` |

M1 covers counters only. Trace, PC sampling and the clock model are M2/M4.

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

## M1: counters

```bash
bin/xdna-prof sections
bin/xdna-prof counters --section window --tiles 8 --sample-every 10 --dry-run --out -
bin/xdna-prof counters --section stalls --tiles 1 --sample-every 1 --out p.json -- <cmd>
```

The adapter sets the documented `ARTLITE_PROFILE*` switches, runs the command and
parses the Chromium JSON the runtime writes.  This process never issues a counter
ioctl: the runtime owns the registers and the allowlist, and the tool refuses an
event id outside its own conservative allowlist before anything runs.

First hardware run (GELU, 1 column, default pmode):

```
run: rc=0 samples=1 metrics=4
host: dispatch wall us=327.78, device busy us=128.646, H clock MHz=839
window: 21366 cycles over 64 window(s), avg 333.8 cycles/window
level: LOCK_STALL = 42439 cycles-high; MEMORY_STALL = 1206 cycles-high
[W_CLOCK_GATED] H clock 839 MHz < 1810 MHz nominal: default pmode gates stalled cores
```

`W_CLOCK_GATED` is the documented trap: counting must be done in turbo
(`xrt-smi configure --pmode turbo`, root-only because `SET_STATE` needs it).
The window count/cycle ratio is still deterministic across runs; treat the
absolute numbers as a lower bound under clock gating.

**Measured overhead on this host** (1-tile GELU, one sampled dispatch):

| cost | measured | note |
|---|---|---|
| `H clock MHz` host track | **3.73 ms/query** | dominates small ops; `--no-host-tracks` skips it |
| counter read | **~60 µs/read** (40–85, noisy) | documented 20 µs; `--read-us` overrides the plan |

`--no-host-tracks` needs artlite's `ARTLITE_PROFILE_HOST_TRACKS` switch (added with
this tool; `0` skips the clock/busy tracks and their driver queries).

### Joining the two tools (the point of M0+M1)

The GELU fixture's schedule (per call) and the counters (64 calls) close:

```bash
bin/xdna-sched schedule ~/.cache/artlite/*/rtc_beb1b8b8*/kernel.cc --json s.json
bin/xdna-sched analyze s.json --measured-cycles 21366 --calls 64
# bubble: ideal 20096 (314/call), measured 21366, unaccounted 1270
#         = 19.8 cycles/call: the event0/event1 pair + call/return, outside the schedule
```

So the static model is exact modulo the instrumentation floor; there is no
mystery stall to sample. That is the M0/M1 claim.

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
