# Status of the three follow-ups (2026-12-09)

## 1. mem/mt/sh counters on the overlay (model) path

| module | works on a model? | evidence |
|---|---|---|
| core (window cycles, event pairs) | yes | 9B/0.6B counter files carry values |
| mem (core L1 DM bank conflicts) | **yes** | 0.6B: `CONFLICT_DM_BANK_0` 352,751; `BANK_2` 2,541,312 |
| mt (memtile = the "L2" analogue) | **yes** | 0.6B: bank conflicts 38,888 / 38,890 / 41,374 / 38,939; DMA `S2MM_SEL0_FINISHED_BD` 104,992 |
| sh (shim, the DRAM egress) | **no, reads 0** | the design holds the 8 head writes and `txn_setup` extracts them (`('write', 0, 0, 200704, 336859666)`), core/mem/mt prove the head path works, but row-0 shim counters stay 0 |

Diagnosing the shim needs a PM read while the array runs, which is the 2026-11-27
firmware-hang red line, so it stays open. Workaround: measure DRAM-side traffic one hop
in, at the memtile (`traffic_mt` section).

## 2. Traffic amplification for a model

Measured in one run (phase accounting + memtile counters, `--sample-every 1`):

| dispatch | wall µs | S2MM SEL0 BDs |
|---|---:|---:|
| 2 | 1,029 | 5,080 |
| 3–5 | 5,398 / 6,314 / 6,061 | 33,304 (steady) |

**33,304 BD/dispatch x 10,240 B (the A/weight object) = 341.0 MB** against the 0.6B
weights' **330 MB** => **amplification 1.033x**. No meaningful amplification, consistent
with the dispatch time already sitting on the DRAM roof.

Tool: `xdna-sched traffic DESIGN.mlir COUNTERS --bds-per-dispatch 33304 --object-bytes
10240 --necessary 330000000`.

Two traps: `S2MM_SEL0` and `SEL1` report the *same* count (mirrored — do not add them),
and a static BD `len` is not the bytes a finished BD moves across kernel iterations.

## 3. Kernel-level dispatch split

Done without a marker BD and without kernel changes: the trace buffer is cumulative, so
parsing each dump after its dispatch and counting the windows gives an exact per-dispatch
count (`ARTLITE_PROFILE_COUNT_WINDOWS=1`, opt-in, ~1 s of CPU per dispatch, no device cost).

0.6B, `-n 4`, `tiles=0,4;1,4`, `win=tile`:

| dispatch | windows | tiles | median cycles |
|---|---:|---|---:|
| 2 | 1,230 | 2 | 1,496 |
| 3 | 7,992 | 2 | 1,000 |
| 4 | 8,007 | 2 | 998 |
| 5 | 7,995 | 2 | 999 |

`dispatch_source = meta_windows_total`, `W_DISPATCH_GUESS` gone. With that, the
per-dispatch panorama (`xdna-prof dispatch`) puts host wall/tax next to the window counts:
median wall 6.61 ms, host tax 445 us (6.7 %), ~7,981 windows per dispatch.

Three traps: `parse_trace` emits each marker as a B **and** an E event (count only `B`);
leading runs have no count yet (carry the previous value); packet counts are not window
counts (~10 events per 32 B packet).
