# Shim-level traffic split

The shim tile is the array's only view of memory: per column it has one MM2S channel per
input stream and one S2MM channel per output stream. `xdna-prof shim` reports, per channel,
which stream the design put there and how many descriptors that channel completed per
dispatch — the finest split the hardware can give without a byte counter.

```bash
# one run with both counter modules (the shim has 2 counters, the memtile 4)
xdna-prof ext --mode counters --counters "sh:20:20,mt:25:25" --tiles first:8 \
    --sample-every 1 --dir out/ -- artlite-cli -m model.gguf -p Hi -n 2 --greedy

xdna-prof shim --counters out/*_sh_counters.json --design <build>/design.mlir
```

```
  dir  ch  stream dispatches  tiles  events/dispatch
 MM2S   0       A          2      8           8, 240
 S2MM   0       C          2      8         8, 10600
32 shim endpoint(s) in the design: A@MM2S:0, C@S2MM:0, D@S2MM:1, X@MM2S:1
```

The channel → stream map comes from the design's own `aie.route_endpoint ... DMA
{channelIndex = i}` ops, so nothing about the model is assumed: a design that puts its
weight stream on channel 1 simply reports it there.

## What the counters mean (measured, not assumed)

`DMA_*_FINISHED_BD` counts **descriptor completions at the shim's own granularity**, and a
shim descriptor can be re-armed by the tile it feeds, so it is *not* one object:

| model | shim MM2S 0 (weights) events / dispatch | memtile S2MM SEL0 BDs / dispatch | objects per shim completion |
|---|---:|---:|---:|
| Qwen3-0.6B Q4_1 | 680 (85 / column, ~3 per layer) | 33,304 | 49 |
| Qwen3.5-9B Q4_K_M | 240 (30 / column, ~1 per layer) | 495,432 | 2,064 |

The two designs differ by 40x in objects per completion, so a single "bytes per BD" constant
cannot be derived from the counter alone. `--bd-bytes A=9280` still prints a byte column, and
it carries `I_BD_BYTES` to say the figure is only the transfer size when one completion moves
one object.

## The two sides count different things (measured)

The shim's **S2MM** side (into DDR) counts one completion per object the core pushes, so its
bytes are exact: `events x object size`, with the object size read from the design's own
`aie.objectfifo.pool ... : memref<NxT>` declaration. The check is a known quantity — Qwen3-0.6B's
`D` stream reports 896 completions per token of a 128 B object:

```
896 x 128 B = 114,688 B per token
28 layers x 2(K,V) x 8 heads x 128 dim x 2 B = 114,688 B   <- the model's KV cache, exactly
```

The first dispatch of a run is a warmup whose streams differ, so pass `--skip-first 1` when
you want steady-state rows: the report keeps the per-dispatch lists, and a warmup sample would
otherwise drag the median down.

The **MM2S** side (out of DDR) does not: its descriptor is re-armed by the tile it feeds, so one
completion covers many objects (2,064 on Qwen3.5-9B's weight stream, 49 on Qwen3-0.6B's). Its
bytes therefore need `--calibrate` or the memtile counters; the report marks it `granularity
task` and leaves `bytes` empty rather than inventing a number.

| model | stream | direction | granularity | events/dispatch | bytes/dispatch |
|---|---|---|---:|---:|---:|
| 0.6B | C | S2MM 0 | object | 2,696 | 345,088 B |
| 0.6B | D | S2MM 1 | object | 896 | 114,688 B (KV) |
| 0.6B | A | MM2S 0 | task | 680 | 341 MB (memtile) |
| 0.6B | X | MM2S 1 | task | 1,144 | - (task granular) |
| 9B | C | S2MM 0 | object | 10,600 | 1,356,800 B |
| 9B | A | MM2S 0 | task | 240 | 4.598 GB (memtile) |

### Confirming that the MM2S counter is not data-proportional

Two controlled runs on Qwen3-0.6B, same decode dispatch, different data volume:

| run | per-dispatch MM2S 0 (weights) | per-dispatch MM2S 1 (activations) |
|---|---:|---:|
| `-p Hi -n 4` (13-token prompt, empty KV) | 680 | 1,144 |
| `-p` 63-token prompt | 680 | 1,144 |
| `-p 64, -d 512` (attention over 512 KV entries) | 680 | 1,144 |

The third run's attention reads several hundred times more data through the same streams and
the counters do not move, so they count descriptor completions, not bytes. Only the S2MM side
is object-granular.

### Counter wrap during a large transfer

The same run exposed a wrap: the dispatch that streamed the prompt reported
`34,359,737,688 = 2^35 - 680` on MM2S 0. Any sample above 2^31 is now reported as
`W_COUNTER_WRAP` and excluded from the medians, instead of skewing a table.

### Why the static design cannot settle it

The runtime sequence programs one descriptor per shim stream (`aie.dma_bd(len = 4640
sizes = [1, 1, 1, 4640])` for Qwen3.5-9B → 4,640 elements = 9,280 B), yet the counter completes
once per **layer segment**: 30 completions per column over 32 layers, each covering
19.16 MB = 2,064 objects. The descriptor the hardware runs is re-programmed per layer by the
tile the stream feeds, so the completion size is a run-time property, not a design constant.

What that leaves is measurement, and the tool models it as such:
`--calibrate A=4597608960` divides a known byte total (the memtile-side measurement, or the
model's own byte count) by the observed completions:

```
  dir  ch  stream  events/dispatch   bytes/completion
 MM2S   0       A          680              501,470.6      (0.6B: 49 x 10,240 B)
```

with `I_CALIBRATED` in the warnings, so the number never travels without its provenance.

## Where the bytes come from instead

The per-object ring lives on the memtile, whose counter is per object. Pairing both modules in
one run gives the split *and* the bytes:

| model | stream (channel) | shim events / dispatch | bytes / dispatch (memtile) | necessary | amplification |
|---|---|---:|---:|---:|---:|
| Qwen3-0.6B Q4_1 | A (MM2S 0) | 680 | 341.0 MB (33,304 x 10,240 B) | 330 MB | **1.033** |
| Qwen3.5-9B Q4_K_M | A (MM2S 0) | 240 | 4.598 GB (495,432 x 9,280 B) | 4.597 GB | **1.0001** |

Output streams (`C`, `D`) are DDR-facing on the shim, so their counts are reported (2,696 and
1,329 per dispatch for the two models) but their byte size is not claimed here: their
descriptors are 128 B and 4,096 B, and the completion granularity check above says the count
is not a per-object one.

## Reproducing

```bash
xdna-prof shim --counters out/*_sh_counters.json --design <build>/design.mlir [--bd-bytes A=9280,C=128]
```

`<build>` is the `rtc_<hash>` directory the run used (printed by artlite, under
`~/.cache/artlite/tc-*/`); the design there is the pre-placement text, which is what carries
the route endpoints.
