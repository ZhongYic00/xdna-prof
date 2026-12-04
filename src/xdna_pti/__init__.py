"""``xdna_pti`` -- the CUPTI-like instrumentation layer for AMD XDNA.

M1 implements the **metrics** side only:

* named counter sections (data, not policy): ``window``, ``stalls``, ``banks``
* a planner that allocates the 4 core + 2 memory counters and prices the readback
* an artlite adapter: set the documented ``ARTLITE_PROFILE_*`` environment and
  parse the Chromium JSON the runtime writes
* a deterministic ``xdna.prof/v1`` report

Trace, PC sampling and the clock model are M2/M4 work; see
``~/Packages/NPU/docs/notes/2026-12-04-xdna-profiling-tooling-plan.md``.
"""

__version__ = "0.1.0"
