# `xdna-prof traffic-split`: one table for the array's memory edge

Two counter modules answer different halves of the same question, and neither is enough
alone. The shim counters say *which stream* a DDR-facing channel carried (from the design's
`aie.route_endpoint ... {channelIndex}` map) but their MM2S side counts descriptor tasks, not
bytes. The memtile counters are byte-accurate for the input streams but cannot say which of
two input streams a count belongs to. `traffic-split` joins them.

```bash
xdna-prof ext --mode counters --counters "sh:20:20,mt:25:25" --tiles first:8 --sample-every 1 \
    --dir out/ -- artlite-cli -m model.gguf -p Hi -n 2 --greedy

xdna-prof traffic-split --shim out/*_sh_counters.json --memtile out/*_mt_counters.json \
    --design <rtc_*>/design.mlir --necessary A=4597608960 --memtile-stream A --skip-first 1
```

## One command

`--run` profiles the command after `--`, then analyzes what the run left: the counters from
the output directory and the design from the `adapter_sources.json` manifest the adapter
writes, so neither `--shim` nor `--design` has to be passed by hand.

```bash
xdna-prof traffic-split --run --counters "sh:20:20,mt:25:25" --tiles first:8 --sample-every 1 \
    --dir out/ --necessary A=4597608960 --memtile-stream A --skip-first 1 \
    --viz out/traffic.json -- artlite-cli -m model.gguf -p Hi -n 2 --greedy
```

`--viz` also writes the `xdna.viz/v1` bars envelope (payload: categories = stream/channel,
series = measured bytes and descriptor events per dispatch), which is the shape the dashboard
consumes.

Nothing in the command names a model: streams are letters taken from the design's own names
(`q35m_A0__prod__dma` -> `A`), object sizes come from its object FIFO pools
(`memref<9280xui8>` -> 9,280 B), and `--memtile-stream` only says which input stream the
memtile's objects belong to.

## Output

One row per stream:

| column | meaning |
|---|---|
| `stream` | the design's stream letter (A/X/C/D ...) |
| `dir`, `ch` | shim direction and channel number |
| `granular` | `task` (MM2S: descriptor completions) or `object` (S2MM: one per object) |
| `shim events/dispatch` | descriptor completions per dispatch, wrap samples excluded |
| `bytes/dispatch` | measured bytes where a counter is byte-accurate |
| `necessary` | what the work needed (`--necessary`) |
| `amp` | `bytes / necessary` |
| `source` | `measured` (object counter), `measured (memtile)`, `calibrated`, or `-` |

Warnings travel with the table: `I_GRANULARITY` (which side is byte-accurate and why),
`I_CALIBRATED` (a byte total was supplied), `W_COUNTER_WRAP` (samples above the threshold
dropped), `W_MIRRORED` (two channels report one transfer stream), `W_INPUT_SPLIT` (the memtile
counts several input streams and no `--memtile-stream` was given), `W_DUPLICATE_CHANNEL`.

## Measured tables

Qwen3-0.6B Q4_1, `-p Hi -n 4`, steady dispatches (warmup dropped):

| stream | dir:ch | granular | shim events/dispatch | bytes/dispatch | necessary | amp | source |
|---|---|---|---:|---:|---:|---:|---|
| A | MM2S:0 | task | 680 | 341,032,960 | 330,000,000 | 1.0334 | measured (memtile) |
| C | S2MM:0 | object | 2,696 | 345,088 | - | - | measured |
| D | S2MM:1 | object | 896 | 114,688 | - | - | measured |
| X | MM2S:1 | task | 1,144 | - | - | - | - |

Qwen3.5-9B Q4_K_M, `-p Hi -n 2`:

| stream | dir:ch | granular | shim events/dispatch | bytes/dispatch | necessary | amp | source |
|---|---|---|---:|---:|---:|---:|---|
| A | MM2S:0 | task | 240 | 4,597,608,960 | 4,597,608,960 | 1.0000 | measured (memtile) |
| C | S2MM:0 | object | 10,600 | 1,356,800 | - | - | measured |

The `D` row of the 0.6B table is the cross-check that makes the object side trustworthy:
896 x 128 B = 114,688 B per token is exactly the model's KV cache (28 layers x 2 x 8 heads x
128 dim x 2 B).

## Offline regression

`tests/fixtures/traffic/` holds one recorded run (0.6B Q4_1: shim S2MM counters, memtile
counters, and the design's route endpoints and pools), and
`tests/test_split.py::test_reproduces_a_recorded_run` re-derives the table from it without a
device: A/MM2S:0 = 341,032,960 B (1.0334x), C/S2MM:0 = 345,088 B, D/S2MM:1 = 114,688 B. The
fixture also covers the unsampled-stream case: the run's two shim counters only watched S2MM,
so the table still lists A and X with `I_UNSAMPLED` and takes A's bytes from the memtile.

## The boundary: X bytes

The MM2S side counts descriptor completions, and a controlled run shows it is not
data-proportional: with the same decode dispatch, a 63-token prompt and a 512-token KV depth
leave both counters unchanged. So X's bytes cannot come from this counter, and the memtile
cannot split A from X (its two S2MM channels report one mirrored count). Getting X bytes
needs a design that puts the two input streams on separate memtile channels; until then the
table reports its events and leaves the byte column empty.
