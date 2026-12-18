# AGENTS.md — how this repository wants work done

`xdna-prof` / `xdna-sched` observe an AMD XDNA (aie2p) array: what a kernel *should* do, what
it *did* on the device, and what the reports may therefore claim. Most of the rules below
exist because a violation produced a wrong number that looked right.

## 1. Layers, and what each may say

| layer | module | may claim |
|---|---|---|
| static | `src/xdna_prof/` (`sched`, `analysis`, `asm`, `buffers`, `traffic`) | what the compiler produced and the design configures — exact for a given toolchain |
| measured | `src/xdna_pti/` (`counters`, `trace`, `phases`, `memtile`, `shim`, `split`) | what the hardware counters and trace packets reported for this run |
| contract | `src/xdna_prof/schemas/`, `xdna.viz/v1` | the shapes other tools (and the dashboard) may depend on |

A number never moves between layers without saying so.

## 2. Measurement rules

- **Provenance first.** Every figure declares how it was obtained: measured, calibrated
  against a known total, static, or inferred. Reports carry codes: `I_*` is context, `W_*` is
  actionable. An inferred number is never presented as measured. Examples already in the tree:
  `I_GRANULARITY` (which counter is byte-accurate and why), `I_CALIBRATED` (a byte total was
  supplied), `I_UNSAMPLED` (a stream the counters did not watch), `I_BD_BYTES` (bytes taken
  from a descriptor size).
- **Verify a counter's semantics before using it.** Three independent ways, in this order: an
  independent counter that measures the same bytes, an invariance experiment (change the data
  volume, see whether the count moves), and a known-quantity cross-check (e.g. `D`'s 896 ×
  128 B = 114,688 B equals the model's KV bytes). Documented outcomes beat plausible stories:
  the shim's MM2S counter counts descriptor tasks, its S2MM counter counts objects.
- **Do not guess when the hardware is silent.** Leave the field empty and warn. The correct
  answer to "what are X's bytes" is `null` plus a note, not a plausible estimate.
- **Say what cannot be measured.** The README's "Not measured at all" list is part of the
  contract; a new feature either fills a gap there or explains why the gap stays.
- **Warmup is not steady state.** The first dispatch of a run moves a different amount; keep
  per-dispatch lists, offer `--skip-first`, and never let one sample silently set a median.
- **Guard counter artefacts.** Samples above `WRAP_THRESHOLD` are wraps (`W_COUNTER_WRAP`),
  excluded from medians and reported. Mirrored channels (`W_MIRRORED`) are one stream, never
  summed. Mismatched builds (`W_PROGRAM_MISMATCH`) are shown but labelled.

## 3. Genericity rules

- **No model names, shapes or run results in code, docs or dashboards.** Streams are letters
  taken from the design's own endpoint names (`<prefix>_A0__prod__dma` → `A`); object sizes
  come from the design's `aie.objectfifo.pool ... : memref<NxT>`; build identity comes from
  the eight-hex hash in the counters file name and design directory.
- CLI takes **files** (counters, design, trace), never a model id. If a value must come from
  the caller, it is a flag with a stated assumption (`--memtile-stream`, `--necessary`,
  `--calibrate`).
- Dashboard cards are **derived from the dataset payload** — a re-export updates the numbers
  without touching the renderer.
- Fixtures are recorded runs, not hand-written numbers: `tests/fixtures/traffic/` holds one
  run (0.6B Q4_1) and `test_reproduces_a_recorded_run` re-derives its table offline.

## 4. Data contract

- Every report has an `xdna.<name>/v1` schema in `src/xdna_prof/schemas/`, validated with
  `xdna_prof.schema` (a deliberately small subset validator: the artlite venv has no
  `jsonschema`). The CLI validates before printing and exits 5 on a violation.
- **A report must satisfy its own schema**, including nullability: `bound`, `nop_density` and
  `cycles` are `integer|null` because a loop without a stated bound is legitimate.
- Charts go through `xdna.viz/v1` (`timeline`, `flame`, `bars`, `line`, `histogram`). Renderers
  read the envelope only; they never reach into a raw report.
- Field names carry units where they would otherwise be guessed (`wall_us`, `bytes_median`,
  `cycles`).

## 5. Tests and gates

- `pytest tests -q` green; `scripts/verify_m0.sh` (static, no device), `verify_m1.sh`,
  `verify_m2.sh`; `scripts/audit_viz.py` (recomputes derived numbers from checked-in
  artifacts); `docs/viz/web/build.py --check` (deterministic dashboard build).
- **Determinism**: the same input produces the same bytes — no timestamps in static reports,
  no dict-order dependence in exports.
- New load-bearing measurement → a recorded fixture that reproduces its number offline, plus
  unit tests for the arithmetic (medians, warmup, wrap, mirrored, unsampled).

## 6. Adapter rules (profiling artlite without patching it)

- artlite is **not edited**. Everything goes through `src/xdna_pti/adapter.py`: monkeypatched
  Python attributes, installed via a generated `sitecustomize.py` so child interpreters get
  the same hooks.
- `install()` returns a **self-check** for every hook (present + wrapped). A silently missed
  hook reads as "no data", which is worse than an error — keep that property.
- Keep the weak points visible: private attribute names, build-cache keys (the adapter adds
  the profile configuration to the render cache key), and the pinned-channel verifier that
  blocks sharing a shim S2MM channel (`docs/adapter.md`).

## 7. Environment safety

- Counters are **read-only**; the array's program memory is never read or written while cores
  run (the 2026-11-27 firmware-hang red line).
- Take the NPU lock (`~/Packages/NPU/tools/npu_lock.sh acquire`), release it, and verify
  `xrt-smi examine -r aie-partitions` ends with `No hardware contexts running`.
- Never run two model instances in one process.
- Build caches are keyed by artlite version: a cache produced by another branch fails loudly
  (`M0` clang errors). Clear `~/.cache/artlite/tc-*/{rtc_*,fused_*,pch}` rather than debugging
  a mismatched kernel.

## 8. Documentation map

| file | holds |
|---|---|
| `README.md` | overview, command reference, what is measured and what is not |
| `docs/architecture.md` | the six build/run stages and the 18 instrumentation points |
| `docs/adapter.md` | profiling unpatched artlite, its hooks, generality check and limits |
| `docs/shim.md` | shim counters: streams, granularity, wrap, the input-side boundary |
| `docs/traffic-split.md` | the joined traffic table, its provenance, the offline regression |
| `docs/timeline.md` | reading upstream `artlite.timeline` into `xdna.timeline/v1`, and what stays ours |
| `docs/internal/` | working notes and status (not part of the public story); `upstream-timeline.md` records what upstream `artlite.timeline` supersedes here |
| `docs/viz/web/README.md` | dashboard build, datasets, validation |

English-first in public docs; no internal narrative outside `docs/internal/`.

## 9. Prefer upstream over re-implementing

Before extending the measured layer, check whether artlite itself now answers the question.
`python -m artlite.timeline` (`865b3b19`) already reports, per overlay dispatch, time/issue/wait
per class of segments, the bytes each segment pushed (from the transaction's own BDs plus the
array's control packets) and optional per-core stalled/PC/call counters — i.e. it supersedes
our overlay counter/phases/dispatch views and our traffic measurements as a *primary* source.
`docs/internal/upstream-timeline.md` holds the full matrix. What stays here is the static
layer, the per-call trace, the schema/provenance contract, the dashboard, and the independent
hardware-counter cross-check of upstream's byte figures.

## 10. Checklist for a new analysis

1. Static or measured? Name the provenance and the counter/tool it rests on.
2. Verify the counter's semantics (§2) before it becomes load-bearing.
3. Schema in `src/xdna_prof/schemas/`, validated by the CLI; nullability declared.
4. A warning for every assumption the number depends on.
5. A recorded fixture reproducing a real number, plus unit tests for the arithmetic.
6. `grep` for model names/shapes before committing (§3).
7. Docs: README row + a section where the evidence lives; dashboard dataset if it has a
   chart shape, with cards derived from the payload.
8. Gates: `pytest`, M0/M1/M2, `audit_viz.py`, `build.py --check`.
