# 可视化数据一致性审计（2026-12-05）

复跑：

```bash
cd ~/Github/xdna-prof
PYTHONPATH=src ~/Github/artlite/.venv/bin/python scripts/audit_viz.py
# 65 passed, 0 failed
```

审计只读 `docs/viz/data/`（含 `gelu_sched.json` 的调度快照），重算派生量并对照已知实测/实验细节；
不依赖 `/tmp` 或设备。

## 通过项（65）

| 组 | 检查 | 结果 |
|---|---|---|
| 静态 | 47 + 267 = **314 cycles/call** | PASS |
| 静态 | slot ops = **473**；GELU 512 bf16 = **2048 B/call** | PASS |
| SOL | compute 41.6%、memory 22.2%、issue 20.2% 的公式重算 | PASS |
| Roofline | intensity 0.231、throughput 1.416、roof 6.374、distance 4.50 | PASS |
| 对账 | trace 总周期 **42731** = counters 42731；median_clean 333 | PASS |
| 对账 | measured 333 − static 314 ≈ **20 cycles/call**（事件对+call/return） | PASS |
| 覆盖 | overlap 16.48 ≤ min(DMA 36.44, vector 47.68)；DMA 掩盖率 45.2% | PASS |
| Lanes | 每 512-cycle bin 的均值 = coverage（windows/DMA/vector/stalls，误差 ≤0.01） | PASS |
| Lanes | bins = ceil(23760/512) = **47** | PASS |
| Launches | 2 dispatch、64+64 windows、span 13.127 µs、DMA/overlap 与 coverage 一致 | PASS |
| Hierarchy | 有 windows 行、所有 class 行有 parent、原始区间 **12120** | PASS |
| Bubble | 47 / 267，steady+gap+ramp 不再重复计数 | PASS |
| pmode | H clock 841→1786 MHz；wall 118.576→91.237 µs | PASS |
| Readback | 点 298/744/728 µs；拟合 **24.73 µs/read** | PASS |
| Host/device | host wall d0 **660.8 µs**（tax 473.8 + busy 187.0）vs device **13.127 µs**；d1 tax 126.0；gap 635.7 µs | PASS |
| 语义 | `mem_stall` 的 category 是 `mem_stall`，不再误标 `suspect` | PASS |
| 带宽 lane | peak 14.48 GB/s；均值 10.00 ≈ 逻辑字节/时间 9.98 | PASS |
| VLIW bundles | 2 loops（II=2/14），bundle 数与 body 一致，slot 总和与循环统计一致 | PASS |
| 模型 bundles | Qwen3-0.6B fused kernel 8 loops / 372 bundles（II 1–124） | PASS |
| 程序序 stream | 模型 1038 bundles / 13 functions，索引连续；`gqd_mm` II=32 ×31 | PASS |
| slot lanes | `slot_lanes[s]` 恰好是 `slots[s]` 非零的 bundle 索引 | PASS |
| CFG | 18 nodes，含 `next` 与 `loop` 边 | PASS |
| GELU stream | 145 bundles，II 2 与 14 | PASS |
| host phases | submit 11.2 µs/dispatch、wait 5281.7 µs/dispatch、h2d 3848.7 µs（加载）、d2h 65.0 µs | PASS |
| 带宽口径 | basis 明确 "not a DRAM counter"；窗口 × 2048 B/call | PASS |

## 这些检查说明了什么 / 没说明什么

**说明：**

- 同一事实在多个产物里一致：trace ↔ counters（42731）、launches ↔ coverage、lanes 均值 ↔ coverage、
  bubble ↔ 静态 cycles、roofline ↔ SOL 公式。
- 已知 GELU 实验细节参与了对账：314/333/42731、2048 B、473 ops、pmode 841/1786、回读 24.7。
- 之前发现并修掉的两个数据错误已被覆盖：bubble 的 `steady+gap` 重复计数、activity 的二次偏移。

**没说明：**

- 这是**自洽性 + 已知 fixture 常数**的审计，不是独立第三方 oracle；它不能证明模型口径本身正确。
- SOL/Roofline 的常数（7 个发射槽、27.6 B/cyc DDR 上限）来自文档/实测标定，不是本次重新测的。
- 带宽 lane 是**逻辑流量估算**（窗口 × 2048 B/call），不是 DRAM 计数器；host 时间线是 dispatch 级，
  不是 API/CUPTI 级。
- 只覆盖 GELU 1-core fixture；多 worker/rotate 的覆盖数另有审计（`W_TRACE_IMBALANCE` 等），但不在本脚本。
- `activities` 是 merged busy intervals，不是逐事件原始流；`hierarchy` 渲染还会合并 ≤4 ns 的亚像素间隙。
