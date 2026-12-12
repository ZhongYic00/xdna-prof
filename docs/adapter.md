# Profiling artlite without patching it

`xdna-prof ext` runs a command with an external adapter installed. artlite's own source is
untouched: every hook is a monkeypatch of a Python attribute, installed before artlite is
imported (through a `sitecustomize` file on `PYTHONPATH`, so interpreters artlite starts
itself get the same patches).

## Why an adapter is enough

artlite already ships the instrumentation surface -- `ARTLITE_PROFILE=counters|trace`,
`ARTLITE_PROFILE_TILES/EVENTS/TRACE_SIZE/SAMPLE_EVERY`, the `win=` event windows and the
`WINS` name table, `inject_perf_counters`, `pre_lower_trace`, `install_iron_hook`. What it
does not do is drive that surface for an **overlay** design: an overlay runs host-built
transactions, so the design's runtime sequence (counter programming, trace BD and start
broadcast) never executes and the trace buffer is never appended to the dispatch.

| hook | what it restores |
|---|---|
| `operators.build._write_design` | run the trace flow insertion (artlite only does it for its optional egress flags) and point the egress at a column |
| `operators.render_cache._key` | keep the profile configuration in the render cache key (otherwise a render made without profiling is reused) |
| `operators.base.ArtcOperator._attach` | parse `design.mlir` into the replayable setup (head / arm / tail writes, trace BD, task push) |
| `overlay.Sequence.__init__` | emit the per-transaction head writes (counter programming, trace start) |
| `_native.Kernel.dispatch`, `dispatch_async`, `dispatch_wait` | arm the sink, append the trace buffer, dump after each dispatch, sample the counters, time the host phases |
| `_native.Buffer.sync_to_device`, `sync_from_device`, `sync_lines` | the h2d / d2h parts of the phase accounting |
| `decode.protocol.WINS` | let `XDNA_PROFILE_WIN` choose the window of models whose `win` argument is empty |

`install()` returns a self-check: every hook is verified present and wrapped, because a
silently missed hook would read as "no data" rather than as an error.

## Usage

```bash
# counters (no device channel needed)
xdna-prof ext --mode counters --counters 33:34 --win tile --tiles first:8 --sample-every 1 \
    --dir out/ -- artlite-cli -m model.gguf -p Hi -n 4 --greedy

# trace (needs a free shim S2MM channel, see the limitation below)
xdna-prof ext --mode trace --win tile --size 2097152 --tiles "0,4;1,4" \
    --events "INSTR_EVENT_0,INSTR_EVENT_1" --dir out/ -- artlite-cli -m model.gguf -p Hi -n 4
```

Outputs, all generic (nothing is model- or run-specific):

- `out/<program>_<hash>_counters.json` -- artlite's own Chromium-format counters
- `out/phases.json` -- `xdna.phases/v1`: one row per dispatch (wall, device busy, host tax, bytes synced)
- `out/<program>.ttbin` + `<program>.json` -- the trace dump and its conversion (trace mode)
- `out/trace_meta.json` -- per-dump window totals when `--count-windows` is on

Then `xdna-prof trace`, `xdna-prof dispatch` and `xdna-prof viz` consume those files as
usual. For weight traffic on the overlay path, use
`--mode counters --counters mt:25:25 --sample-every 1` and then
`xdna-prof memtile out/*_mt_counters.json --object-bytes 9280 --necessary 4597088256`;
this is the path that measured Qwen3.5-9B decode at A=1.0001.

## Measured on stock artlite (2026-12-11 upstream)

Qwen3-0.6B Q4_1, 4 tokens, `--mode counters --counters 33:34 --win tile`:

| dispatch | wall (us) | device busy (us) | host tax (us) |
|---|---:|---:|---:|
| 2 | 2778.8 | 2688.9 | 89.9 |
| 3 | 6790.2 | 6630.9 | 159.4 |
| 4 | 6326.0 | 6244.8 | 81.1 |
| 5 | 6304.5 | 6255.0 | 49.4 |

The window counter pair reports 1,149,792 cycles per sample (8 tiles, `win=tile`), i.e. the
aggregate of that dispatch's ~1k-cycle kernel windows -- the same shape the in-tree
instrumentation produced.

## Generality check (4 models, same command, no model-specific code)

The adapter names no model, architecture or shape: it reads `design.mlir`, artlite's profile
configuration and the instrumented run. Four decoders were profiled with identical options
(`--mode counters --counters 33:34 --win tile --tiles first:8 --sample-every 1`):

| model | format | operators | dispatches | wall (us) | device busy (us) | host tax (us) | counters |
|---|---|---|---:|---:|---:|---:|---|
| Qwen3-0.6B | Q4_1 | `LlamaDecodeOperator` | 4 | 2778.8 / 6790.2 / 6326.0 / 6304.5 | 2688.9 / 6630.9 / 6244.8 / 6255.0 | 50-159 | sampled |
| Qwen3-0.6B | Q8_0 | `LlamaDecodeOperator` (other quant) | 2 | 4763.5 / 12277.5 | 4570.6 / 12177.0 | 101-193 | sampled |
| Qwen3.5-9B | Q4_K_M | `QwenDecodeOperator` | 2 | 8328.8 / 85298.8 | 8291.7 / 85177.5 | 37-121 | sampled |
| LFM3-1.7B | QAD-Q4_0 | `LfmDecodeOperator` | 2 | 5760.7 / 19266.0 | 5675.7 / 19196.0 | 70-85 | sampled |

What the check establishes: the same build hook, attach hook, sequence hook, kernel hooks and
window injection work for a second quantisation of one model, for a 4-format model 15x
larger, and for a different architecture family -- including the async `submit`/`wait`
dispatch path (the 9B and LFM3 runs would report no rows if only `dispatch` were hooked).

## Known limitation: trace needs a free shim S2MM channel

`aie-insert-trace-flows` routes the trace to a shim column's S2MM channel and refuses when
both channels of every column are taken:

```
error: no S2MM channels available on shim tile at column 0 (both channels in use by
existing flows or objectFifos); set egress_shim_col to a column with a free channel, or
enable lateral-routing to redirect to a spare column
```

The in-tree profiling freed a channel by rewriting the design's object FIFOs (unpinning the
S2MM ends and giving each pair `aie.shareable_with`). Upstream changed the representation
twice: object FIFOs are now `aie.objectfifo.pool` + segments, and the shim ends are
`aie.route_endpoint @name(%shim_noc_tile_C_0) DMA {channelIndex = i, ...}`.

What the adapter can do now (`--share-endpoints`): move each shim tile's two S2MM ends onto
channel 0 and give them mutual `aie.shareable_with` -- the dialect documents that list as the
author's explicit permission, overriding its lifetime analysis. With that, the **trace
lowering succeeds** (the sequence gets its BD + task push). What still blocks is aiecc's own
verifier:

```
error: 'aie.route_endpoint' op pinned S2MM DMA channel 0 is out of range or already in use
on this tile
```

i.e. two ends explicitly pinned to one channel are refused, `aie.shareable_with` or not. The
next step is to leave the pairing to the allocation passes
(`aie-objectfifo-allocate`, `aie-substitute-shim-dma-allocations`) instead of pinning in the
text; `aie-annotate-shim-sharing` on these designs produces only empty lists, so its lifetime
analysis would not grant the share on its own.
