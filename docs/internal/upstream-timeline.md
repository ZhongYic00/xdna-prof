# Upstream `artlite.timeline` vs this project's measured layer

Upstream added `python -m artlite.timeline` (`865b3b19`, 2026-12-16, `src/artlite/timeline.py`,
1,187 lines + 304 lines of tests). This note records what it does, which of our features it
**supersedes**, which stay ours, and how the two compose. Evidence is the upstream source and
commit message, not a run: the checkout here is `cae743e7`, an ancestor of that commit, so
`src/artlite/timeline.py` is not on disk — adopting it needs an artlite update first.

## Scope: how much of this project needs artlite at all

| layer | needs artlite? | evidence |
|---|---|---|
| `xdna-sched buffers` | no — any **mlir-aie** design text | ran it on an IRON build (`iron-contrib/iron/applications/qwen3_0.6b/build/mha_16q_p1_fused.mlir`): 13 object FIFOs, per-column Little's law |
| `xdna-sched traffic` (design descriptors) | no — same | `design_bds` found 128 BDs (`inQ` 16 KiB, `inK`/`inV` 512 KiB, `memO` 16 KiB) in the same IRON design |
| `xdna-sched schedule/asm` | **yes**, as compiler front-end | they wrap `artlite.measure_ii` for II/NS/ZOL and the slot/port tables; the compiler itself is Peano through artlite |
| `xdna-prof` measured layer (counters/phases/trace/ext) | **yes** | `adapter.py` patches artlite's Python surface; counters are `ARTLITE_PROFILE_*` + `_native.Profiler`; trace needs artlite's overlay dispatch and `design.mlir.prj` |
| `shim`/`split`/`viz`/`dispatch` | no | they read counters JSON, a trace report and a design: pure data |
| upstream `artlite.timeline` | **yes** | it instruments artlite's own sequencers |

So the static parsers are mlir-aie tools, the schedule wrapper is an artlite wrapper, and the
measured layer is artlite-only today. An IRON/other-runtime adapter would have to replace the
driver (its own trace env and counter API), not the parsers or the reports.

## What it does

`python -m artlite.timeline [options] -- COMMAND` wraps the sequencers in-process
(`overlay.Sequence`, `vision.seq.Seq`, `dit.device.Dispatch`, `txn.Txn`,
`overlay.Transaction`/`Streamed`, `overlay.OverlayDevice`) and prints, per **kind of dispatch**,
one row per **class of segments** — a segment being the work between two `sync`s (decode
overlays) or one vision/DiT op, named by the innermost caller outside the sequencer
(`QwenOverlay._phase(gdn_out)#0`, `_program:gemm 3072x16384`).

Per class it reports: time, firmware issue time, waits, bytes read/written (from the
transaction's own BDs, re-read after each dispatch, plus the array's own control-packet pushes),
port time at a rate, and "over" (time the bytes do not explain). Core counters are opt-in:
`--cores` (lock/stream/memory stalls), `--pc` (cycles in a function), `--calls` (calls of
functions), `--counters ROW:PAIRS` (any event pairs, including the `m:` memory module and bank
conflicts), `--shim STREAM` (a stream's channel stalls), with `--gate` to count only inside
named classes. Counters are zeroed per dispatch at a class's first segment and read right after
the dispatch; a dispatch whose start counts do not match is discarded (a second hardware context
cannot poison a sample). `--skip` drops warmup dispatches, `--json` writes the whole summary.

Coverage: the **overlay** designers (decode), vision (LFM3-VL/moss) and DiT/VAE. **Not the fused
library path** (prefill) — no mention of `operators/fused` in the module.

## Superseded by it

| our feature | verdict | why the upstream tool is at least as good |
|---|---|---|
| `xdna-prof ext --mode counters` on overlay (adapter replays the sequence's counter writes) | **superseded** | the tool programs and reads the counters itself, per class, with start-count verification and `--gate`; no monkeypatch of build/attach/sequence needed |
| `xdna-prof phases` (host h2d/submit/wait/d2h) | **superseded** | it splits time into segment / issue / wait *on the firmware's own timeline*, which host spans cannot see |
| `xdna-prof dispatch` (host wall + fdinfo busy + window counts per dispatch) | **superseded for overlays** | same question answered from inside; per class instead of per dispatch |
| `xdna-prof memtile` / `traffic-split` *as the primary byte source* | **superseded** | bytes come from the transaction's BDs (as patched per step) plus the array's control-packet pushes, with an exact dispatch total; our memtile route is an aggregate over one counter |
| `xdna-prof shim` (channel→stream descriptor counts) | **superseded for the split** | attribution is by segment/push (what code pushed what), not by channel |
| `counters --section banks|memtile|stalls|traffic` | **superseded as presets** | `--counters ROW:33:34,ROW:m:77:77` expresses the same events with gating; our sections stay as shorthand |

## Still ours (complementary)

- **Static layer**: `xdna-sched schedule/analyze/asm/buffers/machine/schema` — II/NS/ZOL,
  bundle/slot occupancy, FIFO-depth Little's law, SOL/roofline, pinned machine constants. The
  timeline has no compiler-side view.
- **Trace** (`xdna-prof trace`): per-kernel-call windows (~1k cycles), DMA/vector/stall lanes,
  coverage and latency-hiding overlap, packet-loss accounting. The timeline gives per-class
  aggregates (`--calls`/`--pc` approximate the call view but not per-call windows).
- **The contract and its guards**: `xdna.<name>/v1` schemas, the subset validator,
  determinism/audit gates, recorded fixtures, `W_*`/`I_*` provenance vocabulary.
- **Dashboard** (`xdna.viz/v1`, tabs, datasets): the timeline prints text and a JSON summary; it
  has no chart pipeline.
- **Hardware-counter cross-check of bytes**: our per-object counter measurement is independent
  of the transaction-derived byte count — the two agreeing is the check; the timeline cannot do
  it by itself.
- `txn` build diff, `pmode`, the fused-path adapter (timeline does not cover fused; our counters
  never worked there either, so nothing of value is lost).

## How they compose

1. Run `python -m artlite.timeline --skip 1 --json out/timeline.json -- artlite-cli ...`.
2. A reader in `xdna_pti` maps its `{"kinds": [...]}` summary to an `xdna.timeline/v1` report:
   per kind, per class: `ms`, `issue_us`, `wait_us`, `read_mb`, `write_mb`, `port_ms`,
   `over_ms`, `n`, plus core rows (`--cores`) when requested.
3. The dashboard gets a `Timeline (upstream)` dataset; the traffic numbers then have two
   sources (transaction bytes vs counters) that the report can compare, which is exactly the
   provenance discipline this project already applies.

## Deprecation plan

| step | state |
|---|---|
| reader `xdna-prof timeline` -> `xdna.timeline/v1`, warnings, chart, tests | **done** (`1c8314d`), offline |
| validate against a real `--json` run, then add a `Timeline (upstream)` dashboard dataset | blocked on a free NPU + artlite at or after `865b3b19` |
| mark `ext --mode counters`, `phases`, `dispatch`, `counters --section` as legacy in README/CLI | **done** — they stay as the fallback for artlite older than the timeline feature and for trace-only views |
| retire them | after the real-run validation; keep `split`/`shim` as the independent counter cross-check |

Adopting it needs artlite at or after `865b3b19`; this checkout is `cae743e7` and its working
tree carries unrelated local edits, so the update is the user's call, not a silent one here.
