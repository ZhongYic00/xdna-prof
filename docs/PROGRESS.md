# xdna-prof 进度与演示

> 2026-12-05 · 工具仓库 `~/Github/xdna-prof`
> 一页图：[dashboard.png](figures/dashboard.png)

## 进度

| 里程碑 | 状态 | 证据 |
|---|---|---|
| **M0 静态** | PASS | `xdna-sched schedule/analyze/txn/asm/machine`；同输入逐字节一致；36 个 pytest |
| **M1 计数器** | PASS | 真机 64 windows、333.8 cycles/call；回读 18.6–31 µs/read；`verify_m1.sh` |
| **M2 trace** | PASS* | 1/2 worker 完整；4 worker 97% 捕获；8 worker 用 `--rotate 2 --worker-count 8 --lateral` 得 494–508/512；`verify_m2.sh` |
| **pkexec turbo** | PASS | 841→1786 MHz，wall 118.6→91.2 µs，cycles 不变 |
| **交叉验证** | PASS | 上游 test_profiling / schedule_ledger / artlite-probe 均对上 |
| **模型推理 profiling** | 已交付 | counters ✅（samples=4/metrics=192）、phases ✅、静态 bundles ✅、trace ❌ |
| **深度分析层** | 已交付 | SOL（compute/memory/issue，latency-bound 判定）、roofline（0.231 ops/B、1.42 ops/cyc、距顶 4.5×）、DMA/vector 重叠 16.5% |
| **视觉接口 + Web** | 已交付 | `xdna.viz/v1` **20 份数据**；离线 Web 16 段：timeline/hierarchy/host-device/**VLIW-bundles(GELU+模型)**/launches/lanes/estimated-bandwidth/SOL/roofline/latency/bubble/bars/line/hist/data |

M2 的硬边界：单次 8-worker trace 只有 23%（≤4 南下流），4-worker clean 配对低（marker 丢失）；rotate 是当前唯一可行解。

## 怎么看

```bash
cd ~/Github/xdna-prof
# 1) 复跑门禁
scripts/verify_m0.sh
XDNA_HW=1 scripts/verify_m1.sh
XDNA_HW=1 XDNA_HW2=1 XDNA_HW_ROTATE=1 scripts/verify_m2.sh
# 2) 重画全部图（PIL，无 matplotlib）
scripts/plot_results.py --out docs/figures
python3 scripts/dashboard.py
# 3) 看单图
ls docs/figures
```

| 图 | 说明 |
|---|---|
| `dashboard.png` | 一页总览：静态 vs 实测、回读、trace 覆盖、pmode |
| `overhead_scaling.png` | 8 核回读 vs 读次数 + 拟合 |
| `pmode_ab.png` | default/turbo：H clock、wall、cycles |
| `static_vs_measured.png` | 1/8/16 核的 314 静态 vs 329–334 实测 |
| `vliw_slots.png` | GELU 两循环的 slot mix |
| `trace_coverage.png` | 1/2/4/8/rotate 捕获数 |
| `trace_timeline.png` / `trace_flame.png` / `window_hist.png` | 1 核 trace 的轨迹/层级/分布 |
| `web_dashboard.png` / `web_insight.png` | 离线 Web 面板全页 / SOL+roofline+latency 段截图 |

## 工具产物

- 报告：`xdna.sched/v1`、`xdna.analysis/v1`、`xdna.prof/v1`、`xdna.trace/v1` —— 都是 JSON，schema 在 `src/xdna_prof/schemas/`。
- 图数据接口：`xdna.viz/v1`（`docs/viz/README.md`），示例 `docs/viz/data/`，导出脚本 `scripts/export_viz.py`；Web 页面由队友在 `docs/viz/web/` 实现。
- 详细实测：[2026-12-05-xdna-prof-validation.md](../../docs/notes/2026-12-05-xdna-prof-validation.md)（工作区笔记）。
- 计划与落地状态：[2026-12-04-xdna-profiling-tooling-plan.md](../../docs/notes/2026-12-04-xdna-profiling-tooling-plan.md)。

## 模型推理探测

0.6B Q4_1 基线 145 tok/s、9 dispatch × 7.3 ms；但 counters/trace 均为 0 数据：
原先 counters 为 0 的三个原因（fused 跳过 counter 注入、core 计数按 op 数校验、采样点绕过 overlay）已修；
现在 `xdna-prof counters` 与 `xdna-prof phases` 都能跑模型。观测税：baseline 166.7 µs → host tracks 3008.5 µs（18×）→
默认关闭 host tracks 后 286.6 µs（1.72×）。详见 [MODEL-PROBING.md](MODEL-PROBING.md)。

## 一致性审计

`scripts/audit_viz.py`：**63 项通过、0 失败**（trace↔counters 42731、static 314 vs measured 333、
SOL/roofline 公式、lanes↔coverage、launches、bubble 47/267、pmode、readback）。
详见 [AUDIT.md](AUDIT.md)。

## 已知限制

- trace 的 `col,row` 是 mlir-aie packet id，不是物理 tile 坐标。
- 单次 8-worker trace 丢包严重；4-worker clean 配对低。工具会报 `W_TRACE_IMBALANCE` / `W_SUSPECT_PAIRING`，并把 suspect 窗口排除出 `median_clean`。
- run header 在 trace BO 的 `trace_size` 偏移（64 B），converter 扫最后一页剥离；不是 DMA 起始处。
- 回读常数 20 µs 是文档值；本机 8 核拟合 24.7 µs/read，`--read-us` 可覆盖。
