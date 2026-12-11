# Where the instrumentation sits

`xdna-prof` observes an artlite build/run at six stages. The point of this page is that
"instrumentation" is not one hook: some of it is **compile-time text** (a jinja template
emitting `event0()/event1()`), some is **MLIR injected before aiecc**, some is **lowered by
aiecc into control code**, and some is **host code around the ioctl**. The ids `I1..I18`
below are used consistently in issues and commit messages.

```
════════════════════════════════════════════════════════════════════════════════════════
 P0  Python operator declaration          src/artlite/operators/**, src/models/*/
════════════════════════════════════════════════════════════════════════════════════════
   ArtcOperator / FusedElf
     ├─ kernel_source()   which jinja template, with which parameters
     ├─ get_arg_spec()    the runtime sequence's argument list
     ├─ mlir_text()       where the design comes from
     └─ knobs: win= / paged= / num_columns / transport ...
              │
              │  I1  decides whether there are windows at all and which region they cover:
              │      win= becomes the template constant WIN
              │      (DecodeOverlayOperator.__init__ <- settings.PROFILE_WIN)
              ▼
════════════════════════════════════════════════════════════════════════════════════════
 P1  kernel generation: jinja -> C++ -> Peano/llvm-aie -> kernel.o        (build time)
════════════════════════════════════════════════════════════════════════════════════════
   src/artlite/**/*.cc.jinja
        │  jinja2 render
        ▼
   work_dir/kernel.cc ──── clang (Peano) ────► kernel.o + kernel.su (stack info)
        │                                        │
        │  I2  the template's {p}_Win<K> RAII object:
        │      the constructor calls event0(), the destructor event1(); the body is
        │      compiled in only when K == WIN  =>  this is the *only* source of windows,
        │      and it lives in generated C++, not in the runtime
        │                                        │
        │                                        └─ I3  measure_ii reads the asm:
        │                                               II / NS / ZOL / bundles / slots
        │                                               -> xdna.sched/v1 (static, no device)
        ▼
════════════════════════════════════════════════════════════════════════════════════════
 P2  design MLIR: iron/aie dialect -> design.mlir                  (in memory, build time)
════════════════════════════════════════════════════════════════════════════════════════
   aie.iron.Program.resolve_program()
        │  I4  profiling.install_iron_hook() patches this call: in trace mode it calls
        │      program.enable_trace(...), which inserts into the MLIR
        │         aie.trace @trace_core_N { mode / packet / event... / port / start / stop }
        │      one op per traced tile; packet ids and the egress port are declared here
        ▼
   design.mlir (objectfifos, packet flows, runtime_sequence)
        │
        │  I5  the runtime_sequence is the "the device configures itself" block:
        │      counter control writes and the trace BD / start broadcast all land in it
        ▼
════════════════════════════════════════════════════════════════════════════════════════
 P3  design transforms (before the file is written)      operators/build.py::_write_design
════════════════════════════════════════════════════════════════════════════════════════
   RTC designs:
     counters mode ──► inject_perf_counters(design.mlir, specs)
                       ├─ aie-place-tiles                (physical col,row)
                       ├─ instrumented_tiles_of()        (which tiles of core / mt / sh)
                       └─ inserts aiex.npu.write32(col,row,ctrl,word) at the top of the
                          runtime sequence  =>  the design programs its own counters   I6
     trace mode    ──► pre_lower_trace()   (aie-opt pipeline for lateral/distribute)
     other         ──► share_shim_s2mm()   (frees an S2MM channel for the trace)        I7
   FUSED designs: written **as is** (no injection; trace is therefore unsupported)
        │
        │  I8  the build cache key includes the counters/trace parameters (separate dirs);
        │      the render cache must be invalidated in step or a stale design is reused
        ▼
════════════════════════════════════════════════════════════════════════════════════════
 P4  aiecc: design.mlir + kernel.o -> PDI / insts.bin / full ELF     (build time, CPU)
════════════════════════════════════════════════════════════════════════════════════════
   aiecc --unified --peano=... design.mlir --await-link-files
        │  internal passes: place -> aie-insert-trace-flows -> aie-trace-to-config
        │                   -> aie-trace-pack-reg-writes -> aie-inline-trace-config
        │  outputs: main.pdi + insts.bin (rtc) or <name>.elf (fused);
        │           design.mlir.prj/ keeps input_with_addresses.mlir and friends
        │
        │  I9  the trace *wiring* is finalized here: the cores' Trace_Control writes, the
        │      shim egress BD + queue push and the start/stop broadcast become part of the
        │      control flow. This is also where the shim S2MM channel requirement is
        │      enforced (and where "no S2MM channels available" is raised)
        ▼
════════════════════════════════════════════════════════════════════════════════════════
 P5  attach: bind the artifacts, build the profiling objects      operators/base.py::_attach
════════════════════════════════════════════════════════════════════════════════════════
   Program(pdi_path, insts_path, arg_specs)
        ├─ I10 profiling_attach(): tile classes, work_dir, trace BD length
        ├─ I11 txn_setup(design.mlir): pulls the three kinds of thing I5/I6 put in the
        │        sequence, so an overlay can replay them in host-built transactions
        │          head  per-transaction register writes (counters / trace start)
        │          arm   the trace BD write + queue push (once)
        │          tail  the stop write
        └─ I12 on the first dispatch: allocate the trace BO, create one
                 _native.Profiler per tile class
        ▼
════════════════════════════════════════════════════════════════════════════════════════
 P6  runtime dispatch: run and sample                                    (device)
════════════════════════════════════════════════════════════════════════════════════════
   three paths:
   (a) Program.dispatch()          runs the design's insts.bin (the sequence executes)
   (b) overlay Sequence.dispatch() host-built transaction (sequence does NOT execute:
                                   I11 replays it)
   (c) Kernel.dispatch_elf()       a fused full ELF

   wrappers:
     _TraceKernel    I13 appends the trace BO to the argument list; trace_pre before and
                         trace_post after: 64 B run header -> dump .ttbin -> meta
                         (t0/t1/busy, trace_bytes, trace_windows, windows_total)
     _ProfiledKernel I14 sample() after the dispatch returns (counters are read between
                         dispatches)
     phases patches  I15 patches Kernel.dispatch/_async/_wait/_elf/_elf_async and
                         Buffer.sync_to_device/from_device/sync_lines
                         -> h2d / submit / wait / d2h host segments
     OverlayDevice._arm_trace  I16 sends the arm (BD + push) once, before the first
                         dispatch
        ▼
════════════════════════════════════════════════════════════════════════════════════════
 P7  finalize: convert and assemble reports                       (process exit / CLI)
════════════════════════════════════════════════════════════════════════════════════════
   atexit: convert_trace_dump()  I17  mlir-aie parse_trace(.ttbin, input_with_addresses.mlir)
                                      -> Chromium JSON (+ synthesized kernel windows)
   xdna-prof: trace.report / metrics.report / dispatch.analyze / viz export
                                 I18  windows -> kernels table (COUNT_WINDOWS delta),
                                      host spans, coverage / lanes / activity,
                                      xdna.dispatch panorama
```

## What each stage contributes

| Stage | Hook | Changed object | Product |
|---|---|---|---|
| P1 | **I2 windows** | `*.cc.jinja` (`{p}_Win<K>`) | `event0/event1` in the generated `kernel.cc`; `WIN` is a compile-time constant |
| P1 | I3 static | `measure_ii` over the asm | `xdna.sched/v1` (II/NS/ZOL/slots/bundles) |
| P2 | **I4 trace ops** | patch on `aie.iron.Program.resolve_program` -> `enable_trace` | `aie.trace @trace_core_N` in `design.mlir` |
| P3 | **I6 counter setup** | `inject_perf_counters()` (place + `write32` into the runtime sequence) | the design programs its own counters |
| P3 | I7 channel sharing | `share_shim_s2mm()` | frees the trace egress channel |
| P4 | **I9 trace wiring** | aiecc's trace pass chain | Trace_Control writes, shim BD + push, start/stop in the control flow |
| P5 | I11 overlay replay | `txn_setup(design.mlir)` -> `Sequence` head/arm/tail | makes P3/P4 visible on the overlay path |
| P6 | **I13 trace capture** | `_TraceKernel` + `trace_pre/post` | `.ttbin` + meta (anchor, byte and window counts) |
| P6 | **I14 counter readback** | `_ProfiledKernel.sample()` | `*_counters.json` (Chromium format) |
| P6 | **I15 host phases** | patches on `Kernel` / `Buffer` | `xdna.phases/v1` (h2d/submit/wait/d2h) |
| P7 | I17/I18 convert and aggregate | `parse_trace` -> `trace.report` | `xdna.trace/v1`, `kernels`, panorama, viz |

## Three words that are easy to confuse

1. **build (P1–P4)** — jinja renders `kernel.cc`, Peano compiles it to `kernel.o`; the MLIR is
   generated in memory (I4 inserts the trace ops), transformed before it is written (I6/I7),
   then handed to aiecc (I9 turns the trace into real control flow). **Windows come from P1;
   trace and its wiring come from P2–P4.**
2. **setup (I11 inside P5)** — an overlay never executes the design's runtime sequence, so the
   three kinds of operation that I5/I6 put there (register writes / BD + push / stop) are
   parsed out of `design.mlir` and replayed while the host builds its transaction. That is the
   only reason counters and trace work on the overlay path.
3. **attach (I10–I12, P5)** — records which tiles carry counters, how long the trace BD is and
   where the work directory is; the trace BO and the `Profiler` objects are created on the
   first dispatch, not at attach time.

## Trace cost

Measured on the reference host (Qwen3-0.6B decode, 6.6 ms per dispatch, `win=tile`,
`ARTLITE_PROFILE_EVENTS=INSTR_EVENT_0,INSTR_EVENT_1`):

| trace buffer | dispatch | effect |
|---|---:|---|
| none (baseline) | 6.6 ms | — |
| 1 MB | 7.1–7.3 ms | +0.6 ms (+9 %) |
| 2 MB | 7.3–7.8 ms | +0.9 ms (+13 %) |
| 8 MB | 8.3–8.4 ms | +1.7 ms (+26 %) |

The cost is the per-dispatch device→host dump of the whole buffer (~0.2 ms/MB), not the
trace itself. A full host-side scan of the region (for the exact per-dispatch split) used
to add about 2 ms/MB; it is now gated behind `ARTLITE_PROFILE_COUNT_WINDOWS`.

## Paths that bypass I13 (and why)

| Path | I13 applies? | Consequence |
|---|---|---|
| `Program.dispatch` (rtc) | yes | full trace support |
| overlay `Sequence.dispatch` | yes (via the same `_TraceKernel`) | full trace support for models |
| `Kernel.dispatch_elf` (fused full ELF) | **no** | the full ELF is built after lowering, so no trace ops can be inserted; counters only |
| a raw `OverlayDevice.dispatch(Transaction)` (the paging probe) | **yes**, since the trace flows are always pre-lowered and the arming transaction carries the head writes | the probe's `event0/event1` become one window per page load (220 windows, median 14,897 cycles on the reference probe) |
