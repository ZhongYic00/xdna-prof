# Building on upstream `artlite.timeline`

`python -m artlite.timeline [options] -- COMMAND` (artlite `865b3b19`) instruments the
overlay sequencers and reports, per kind of dispatch, one row per class of segments: the
segment's time, the firmware's issue time and waits, the bytes it pushed (from the
transaction's own BDs plus the array's control packets), the port time those bytes take at a
rate, and optionally per-core stalled / PC / call counters. It is the deepest dynamic view
available, so this project builds on it instead of re-measuring the same thing.

```bash
# on the device (the tool is upstream's; this project only reads its output)
python -m artlite.timeline --skip 1 --json out/timeline.json \
    -- artlite-cli -m model.gguf -p Hi -n 4 --greedy

# offline: our contract, warnings and chart
xdna-prof timeline --json out/timeline.json --viz out/timeline_bars.json
```

`xdna-prof timeline` reads the JSON (no device) and writes `xdna.timeline/v1`: per kind —
label, design, variant, dispatches, samples, skipped, discarded, dispatch_ms, sum_ms,
read_mb, array_read_mb, port_ms, implied_mhz — and per class — `class`, `n`, `ms`, `us_each`,
`issue_us`, `wait_us`, `read_mb`, `write_mb`, `array_read_mb`, `port_ms`, `over_ms`,
`ops_each`, `site`. `--viz` turns it into the `xdna.viz/v1` bars the dashboard consumes
(segment time beside port time).

Warnings travel with the report:

| code | meaning |
|---|---|
| `W_TIMELINE_DISCARDED` | a dispatch's counters lost their start counts (another hardware context ran); upstream discarded it |
| `W_TIMELINE_NO_SAMPLES` | every dispatch of that kind was discarded, or none ran |
| `W_TIMELINE_FEW_SAMPLES` | one sample: the "median" is that dispatch, not a steady state |
| `W_TIMELINE_CLOCK` | the classes' cycles disagree with the dispatch span by more than 5 % of the configured clock |
| `I_TIMELINE_SKIP` | warmup dispatches were skipped (`--skip`) |

## What upstream already answers, and what this project adds

Upstream supersedes our overlay counter/phases/dispatch views and our traffic measurements as
a *primary* source (see `docs/internal/upstream-timeline.md`). What it does not have, and this
project keeps:

- **the static layer**: `xdna-sched schedule/analyze/asm/buffers` — II/NS/ZOL, bundle and slot
  occupancy, FIFO-depth Little's law, SOL/roofline against pinned machine constants;
- **per-call waveforms**: `xdna-prof trace` reports each kernel call's duration distribution
  (min/median/max) and the DMA/vector/stall lanes, which upstream aggregates per class;
- **the contract**: schemas + validator, determinism and audit gates, recorded fixtures;
- **the chart pipeline**: `xdna.viz/v1` and the dashboard;
- **an independent byte check**: the shim/memtile *counters* measure bytes a second way, and
  `traffic-split` compares them with the transaction-derived figures.

## Notes

- The reader is offline and has no artlite dependency; only the device run needs artlite at or
  after `865b3b19`. A checkout older than that has no `artlite.timeline`, so the device command
  fails there while `xdna-prof timeline` still validates whatever JSON it is given.
- Class medians are over sampled dispatches (`--skip` drops warmup). A class marked
  `shared_slot` past the counter slots reports `ms: null`: its time is shared with other
  classes and cannot be attributed.
