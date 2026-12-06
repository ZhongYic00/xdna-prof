# 模型推理能否直接用 xdna-prof？（2026-12-05）

## 实测

用本机已有 GGUF（不下载）跑 Qwen3-0.6B Q4_1：

```bash
artlite-cli -m ~/.artlite/models/unsloth/Qwen3-0.6B-GGUF/Qwen3-0.6B-Q4_1.gguf \
  -p "Hello" -n 16 --greedy
```

基线：13 prompt tokens，生成 10 tokens，**145 tok/s**，`9 dispatches of 7.3 ms`，
host inputs 0.0 ms；加载 17.1 s。

## 工具直接套用的结果

| 命令 | 结果 |
|---|---|
| `xdna-prof counters --section window --tiles 32 ... -- artlite-cli ...` | **0 samples / 0 files**（`W_NO_FILES`） |
| `xdna-prof trace --size 4MB ... -- artlite-cli ...` | **0 windows / 0 JSON**（`W_NO_TRACE`） |

原因：artlite 的模型推理走 **fused operator / decode overlay / library** 路径，
`ARTLITE_PROFILE` 的 hook 只 patch `aie.iron.Program.resolve_program`（编译期算子）；
fused/overlay 不经过它，所以 Profiler/trace 都不会挂上。这不是测量失败，是**缺少 adapter**。

## 即使挂上，也有采样预算问题

0.6B decode 一个 dispatch ≈ **7.3 ms**。若 32 tiles、2 pairs、每次采样：

```
32 × 2 × 20 us = 1.28 ms 回读
+ 3.7 ms H-clock 宿主轨（--no-host-tracks 可关）
≈ 4.98 ms/sample
```

相对 7.3 ms 的 dispatch 是 **+68%**。必须：
- `--no-host-tracks`；
- `SAMPLE_EVERY >= 5`（甚至 10）；
- 否则测到的“推理变慢”是观测税，不是真实性能。

## 要支持模型，需要什么

1. **overlay / fused adapter**：artlite 已有 `overlay.Sequence.TILE_WRITES` 与
   `fused.Library` 的逐 item 循环；在这两处插 counter 配置/回读，等价于 skill 里
   “program the same counters by hand”。
2. **trace hook for fused**：在 `FusedOperator` 的 Program 上调用 `enable_trace`，
   或给 library 的每个 item 包 window。
3. **host 侧**：CLI 已输出每 dispatch 的 wall/busy/host inputs；可直接做 host-only
   timeline，不依赖 tile trace。
4. **采样策略**：模型级别默认 `SAMPLE_EVERY=10`，host tracks 关闭；只在
   `--deep` 时全采。

## 观测税实测（GELU 1 列，20 次 median，per dispatch call）

| 配置 | median µs | 相对 baseline |
|---|---:|---:|
| 无 profiling | **166.7** | 1.00× |
| `counters` + host tracks（默认） | **3008.5** | **18.0×** |
| `counters --no-host-tracks` | **286.6** | 1.72× |
| `trace` | **285.2** | 1.71× |

**host tracks 是主要税源**：每次采样额外调 `Device.clocks()`（≈3.7 ms/query）。
关掉后 counters/trace 都只剩 **+120 µs/采样**（≈2 次回读 × 24.7 µs + start/stop）。
⇒ 大设计必须 `--no-host-tracks`，并按 tile 数 × pair 数摊薄（32 tiles × 2 pairs ≈ 1.28 ms）。

### `--no-host-tracks` 是什么

默认 counters 每次采样会额外读一次主机侧时钟/队列轨道（`Device.clocks()`），
把 host 侧时间点放进同一时间线。它**不是必需数据**：kernel 窗口、DMA/vector/stall 全来自 tile 侧 trace；
host 对齐用 per-dispatch 的 `t0_ns/t1_ns`（µs 级，几乎免费）。所以：

- 要做 **host/device 统一时间线** → 用 trace 的 sidecar/BO header 锚点，**不需要** host tracks；
- host tracks 只提供更密的 host 采样，代价是 3.7 ms/sample，性价比极低。
- 结论：**host 侧开销大且可完全替代**，不是“无法优化”，而是“有更便宜的等价物”。

## 结论

- **能测**：单算子/普通 `Program`（GELU 等）已经全链路可用。
- **不能直接测**：模型推理的 fused/overlay 路径，当前 0 数据；需要 artlite adapter。
- host/device 的“85×”不是纯 host 税：当前 host span 是 submit→dispatch return，
  第一个 dispatch 还含 context/PDI 建立，且包含 device wait；真正的 host tax 要用
  `wall - device_busy(fdinfo)` 再扣 warmup。
