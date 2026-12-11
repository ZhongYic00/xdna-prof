# 模型推理能否直接用 xdna-prof？（2026-12-05）

## 2026-12-08 更新：counters 与 phases 已支持模型，trace 仍不支持

| 能力 | 模型推理 | 命令 |
|---|---|---|
| **counters** | ✅ decode 128/480 非零（090 修复后）；prefill(fused) 仍全 0 | `ARTLITE_PROFILE=counters ARTLITE_PROFILE_WIN=tile xdna-prof counters -- <model cmd>` |
| **phases**（host 分解） | ✅ 可用 | `xdna-prof phases -- <model cmd>` |
| **静态 VLIW bundles** | ✅ 可用（对 fused kernel.cc） | `xdna-sched schedule <fused>/kernel.cc --bundles` |
| **trace** | ✅ decode 可用（2 tiles / 57156 windows / confidence=high） | `ARTLITE_SHARE_S2MM_COL=0 ARTLITE_PROFILE=trace ARTLITE_PROFILE_WIN=tile ARTLITE_PROFILE_TILES="0,4;1,4" ARTLITE_PROFILE_EVENTS="INSTR_EVENT_0,INSTR_EVENT_1" xdna-prof trace -- <model cmd>` |

### 为什么 counters 之前是 0，现在可以

两处真问题，都已修：

1. `_write_design()` 对 `BuildKind.FUSED` **直接跳过** counter 注入（只写 spec.mlir）。现在 fused 也走
   `inject_perf_counters()`。
2. `inject_perf_counters()` 用「`aie.core` op 数 == tile 数」做校验；fused design 每个 tile 上每个 operator
   都有一个 `aie.core`（实测 **1016 个 op / 32 个 tile**），于是直接 raise。改成按 **unique (col,row)** 计数。
3. 采样点原本只在 `Program.dispatch` 里；模型走 overlay 的 `dispatch_async`+`dispatch_wait`，绕过了它。
   现在采样点放在 **Kernel 包装器**（`profiled_kernel` / `_ProfiledKernel`），fused 与 overlay 都覆盖。

### trace：环境层已打通，卡在 shim 通道被占满（2026-12-08 更新）

**环境层 trace buffer 已完成**（不需要改任何模型入口）：

- `Program` 把 trace BO 作为「运行时序列的最后一个参数」暴露成 `trace_args()`；
- 新增 `_TraceKernel` 包装器，在 `dispatch` / `dispatch_async`+`dispatch_wait` 时自动 append 并把
  `trace_pre`/`trace_post`（写 header、dump `.ttbin`、写 meta）挂上去；
- 模型走 overlay 的 `Sequence.dispatch` 时同样经过它——**这正是之前 0 数据的原因**（原来只有
  `Program.dispatch` 会 append）。

`ARTLITE_PROFILE=trace` 跑 0.6B 已经能走到「trace op 注入 + 预 lowering」，但**构建失败**：

```
error: no S2MM channels available on shim tile at column 0
       (both channels in use by existing flows or objectFifos);
       set egress_shim_col ..., or enable lateral-routing
```

试过的组合：`lateral-routing=1`、`lateral-target-col=3/5/7`、`tiles=first:4` —— 都报同一错误。
原因不是代码：**0.6B decode 的设计把 shim S2MM 通道用满了**，trace 需要独占一条 egress 通道，
和之前发现的「≤4 南下流」是同一类硬件资源墙。

**trace 到底要预留多少通道？**（实测，2026-12-08，两轮）

答案：**全芯片一条 shim S2MM 通道就够**，不是每 core 一条，也不需要每列一条。

依据：

1. `aie-insert-trace-flows` 的参数是 **一个** `egress_shim_col`：所有被 trace 的 tile 的包都导到**同一条出口**；
   `lateral-routing` 就是把这条出口挪到某个有空闲通道的列。
2. 8-worker 实测（8 个列各 1 核，`--lateral`）确实只有**一条** trace 流，`.ttbin` 里 8 个 tile 的包混在一起、
   靠**包头里的 tile 坐标**区分——这就是用户说的「采样其实是时分复用」，硬件不做 demux，只是把包追加到同一个 BD，
   由软件按 header 分拣。覆盖只有 23% 是因为单通道带宽不够，不是不能共用。
3. **不能共用的方向是「trace + 数据流」**：把某列的 S2MM 用 `aie.shareable_with` 强制与数据流共享，离线能构建
   （`aie-opt` exit 0），但**上设备第一个 dispatch 就 TDR 超时挂死**。mlir-aie 的
   `ObjectFifoCreateOp::sharedReceiveRefusal(shim=true)` 对此是无条件拒绝，理由是
   "a shim's receiving channel writes into the runtime's tasks, which no object header picks"——shim 接收侧
   没有「按包头选 BD」的能力，所以作者担保也救不了。

0.6B 的现状因此是：16 条 shim S2MM（8 列 × 2）全被数据流占用 ⇒ **连 1 条都腾不出**。要 trace 0.6B，
只需在**任意一列腾出 1 条** S2MM（例如把该列两路输入合并成一个 objectfifo，或用 `packet-sw-objFifos` 让它们
共享发送侧通道），然后 `egress_shim_col` 指到那一列即可覆盖所有列的核。

fused/full-ELF 路径仍然不支持 trace（ELF 已 lower 完，没有可改的 trace 占位）。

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
| `xdna-prof counters ... -- artlite-cli ...`（2026-12-08 之前） | **0 samples / 0 files**（`W_NO_FILES`） |
| `xdna-prof trace --size 4MB ... -- artlite-cli ...` | **0 windows / 0 JSON**（`W_NO_TRACE`），仍未支持 |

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

## 2026-12-08 晚：合并通道成功，但 trace/counters 的 setup 没被执行

**设计侧合并（已完成、已验证）**：`ARTLITE_SHARE_S2MM_COL=0` 让列 0 的 `C`/`D` 共用一条 S2MM，腾出另一条给 trace。

- `insts.bin` 33 条 shim queue push = 32 条数据流 + 1 条 trace；`l3d_C0`/`l3d_D0` 都在 `S2MM ch0`，trace 用 ch1。
- host 侧通道改为从 `insts.bin` 读回（原 `ENDPOINTS` 断言是上一轮挂死的直接原因）。
- **token 完全一致**（baseline / merged / merged+trace 都是 `Hello! How can I assist you today`）；
  合并本身零成本，trace 版约 **+0.4 ms/token（−4.5% tok/s）**。

**但 trace 仍然 0 包**，而且是新的、结构性的原因：

> overlay 的 dispatch 只执行 host 拼出来的 transaction words；设计自己的 `insts.bin` runtime sequence
> **在 overlay 路径上从不 dispatch**。而 trace 的全部布线（core Trace_Control0/1、shim BD15 + 队列 push、
> start/stop 广播）都写在那条 sequence 里 → trace 从未被 arm、也没 start。

**同一个根因下，decode 的 counters 值也全是 0**（864 个事件、nonzero=0）；prefill（fused）同样全 0。
也就是说上一轮说「模型 counters 可用（samples=4 metrics=192）」**只统计了事件条数，没有校验数值**——这条要撤回：
**目前模型级只有 phases 的数值是真实可信的**。

**这一步已经完成（提交 `36abf2cb`）**：把 setup 搬进 host transaction，decode 的 trace 与 counters 都出数据了。

### 实测（0.6B Q4_1，8 token，同轮同锁）

| 配置 | 文本 | dispatch | tok/s |
|---|---|---|---|
| baseline | `Hello! How can I assist you today` | 6.8 ms | 160.8–161.2 |
| trace（share col0 + win=tile + markers） | **同上，逐字一致** | 7.1–7.2 ms | 152.7–153.7（−4.4 %） |

trace 产物：`.ttbin` 2,101,248 B，trace 区非零 **366,592 B**、**11,456 个 32 B 包**，覆盖 **2 个 tile**；
`xdna-prof trace` → `runs=1 tiles=2 windows=57156 median=1000.0 cycles`、`confidence=high`、
warnings 仅 `I_CLOCK_ANCHOR` / `W_SUSPECT_PAIRING (2/57156)` / `W_TRACE_TILE_LABELS`。

counters（decode）：480 事件、**128 非零**（修复前 480 全 0）；代表值
`INSTR_EVENT_0->INSTR_EVENT_1 cycles = 951,385`。

两个坑（都在提交里修了）：
1. **DDR aperture offset**：`paddr_in()` 少了 `+0x80000000`，BD 指到 BO 外 → 配置全生效但 trace 恒 0；
   改用 `txn.device_address()`。
2. **事件窗**：没有 `event0/event1` 就没有 `INSTR_EVENT_0/1` → windows/counters 都是 0；用
   `ARTLITE_PROFILE_WIN=tile` 的 stats build 解决。

### 其它模型实测（2026-12-08 晚）

| 模型 | 结果 | 数字 |
|---|---|---|
| **Qwen3.5-9B Q4_K_M**（`qwen35`，GDN + full attention） | **counters ✅ / trace ✅** | decode counters 32/128 非零（最大 2.14e8 cycles）；trace 2 tiles / **58,053 windows** / confidence high；d1 wall 153.0 µs（host tax 78.6 µs）；3 dispatch × 91.4 ms，13.8 tok/s |
| **MOSS-Image-SFT（DiT）** | **❌ 不支持** | `artlite-cli: pipeline 'MOSSImagePipeline' is not supported (supported: StableDiffusionPipeline)`；artlite 的图像路径只有 SD 1.5（并断言 `block_out_channels == [320,640,1280,1280]`），MOSS 是另一套 `MOSSImageTransformer`（dim 3072、42 层） |
| Qwen3.5-9B 的 prefill（GDN：`GdnPrep/GdnScan/GdnOut`） | ⚠️ counters 0、trace 不支持 | 与 0.6B 的 fused prefill 同因 |

### kernel 级：已做到什么、还差什么（2026-12-08 深夜）

**已经能给的**：`ARTLITE_PROFILE_WIN=tile` 的每个 window 就是**一次 `_tile` kernel 调用**的时长
（实测 961–3365 cycles，median ≈ 999），所以「单次调用多慢」已有数据。

**还差的是「按 dispatch 分组」**：模型 trace 的 window 数是 4 万级，而下面的分组手段都不够可靠：

| 手段 | 结果 |
|---|---|
| 按 cycle 间隙切分 | 不行：dispatch 内部各 phase 之间的间隙（~58k cycles）与 dispatch 之间的间隙同量级，切出 1577 个伪 dispatch |
| meta 记录每个 dispatch 结束时的 trace 字节数（本轮实现 `trace_bytes`） | 部分可行：单 tile、buffer 不溢出时 `sum(bytes)/64 == windows`；但 **2 个 tile 各有自己的 BD 窗口**，字节数只反映最大偏移，所以模型上对不上（41186 windows vs 4216），`segment_by_meta` 会拒绝并回落到间隙猜测，同时发 `W_DISPATCH_GUESS` |

**下一步的正确做法**：host 侧在每次 dispatch 前**写一个 marker 包**（或读各 BD 的写指针），让 dispatch 边界进 trace 数据本身，
而不是事后猜。这需要 trace BO 里预留 marker 段 + overlay 的 transaction 里加一条写，估计半天。

### 已知口径问题（重要）

「kernel 级」= 一次 kernel 调用的时长（Nsight 里一个 GPU kernel 一行那种）。
`ARTLITE_PROFILE_WIN=tile` 的窗口是**每 ~1000 cycle 一个的固定切片**，不是 kernel 调用时长——
所以 median 恒为 1000 cycles，而且 57k 个窗口会把「按 cycle 间隙切 dispatch」的启发式打散成 1690 个伪
dispatch。因此当前只导出 host / tiles / diagnostics 三个视图；**kernel 级时长需要另一个窗口**
（`pre` 等）或让 trace 按 dispatch 分段（用 meta 的 t0 锚点代替间隙启发式），这是下一步。

fused（prefill）的 counters 仍是 0：它走另一条 dispatch 路径，未在本次范围内。

### 合并通道稳定性矩阵（2026-12-08，已跑）

| prompt | n | baseline 文本 | merged 文本 | dispatch | tok/s |
|---|---|---|---|---|---|
| `Hi` | 8 | `Hello! How can I assist you today` | 同 | 6.7 vs 6.7 ms | 164–166 vs 163–165 |
| `Explain the history of computing in detail.` | 24 | `Computing has evolved from a niche field …` | 同 | 7.1 vs 7.0–7.1 ms | 142 vs 141–143 |

各 2 次重复，文本逐字一致，计时在噪声内。合并开关本身不改默认行为（unset = 关闭）。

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

## 观测口径（0.6B 具体走了哪条路）

`artlite-cli` 跑 Qwen3-0.6B Q4_1 时，算子不是 fused，而是 **ArtcOperator/Program** 路径：

| 算子 | 类 | core tiles | counters |
|---|---|---|---|
| decode | `LlamaDecodeOperator`（`decode/attn_operator.py`） | 24 | 每 tile 4 个指标 |
| prefill | `llama_prefill`（`models/llama/prefill.py`） | 32 | 每 tile 4 个指标 |

之前 0 采样的真因：模型经 overlay 的 `Sequence.dispatch` → `kern.dispatch_async`/`dispatch_wait`，
**绕过了 `Program.dispatch`**，而采样点原来只在 `Program.dispatch`。修法 = 采样点下移到 Kernel 包装器。

⚠️ 因此 **fused 注入的两处修改（`_write_design` + core 计数）对 0.6B 不生效**——那是给 `gemm_qd` 那类
fused GEMM 用的（`gqd_*` 内核），本轮只做了静态分析验证。

## 观测税（同 shell 交错 A/B，64 token，3 次）

| 臂 | tok/s |
|---|---:|
| baseline | 144.32 / 146.16 / 143.26（median **144.32**） |
| counters（SAMPLE_EVERY=2, host tracks off） | 144.10 / 144.78 / 140.31（median **144.10**） |

**<1%，在噪声内**。此前说的「142→129 tok/s（+12%）」是错的：那是 `-n 16` 与 `-n 8` 两次不同
配置且含重建的对比，不是同轮 A/B。

## Host 分解实测（0.6B，phases，9 dispatch，排除 1 个 warmup）

| 阶段 | 总量 | 每个 dispatch | 说明 |
|---|---:|---:|---|
| `h2d`（数据同步 H2D） | **3848.7 µs** | — | 543 次调用 / 383 MB，主要是加载期权重上传 |
| `submit`（控制同步 ioctl） | 140.5 µs | **11.2 µs** | 提交本身极便宜 |
| `wait`（设备完成等待） | 48641.9 µs | **5281.7 µs** | 主导项，是 device 时间不是 host 税 |
| `d2h`（数据同步 D2H） | 65.0 µs | — | 21 次 / 4 MB |
| 合计 accounted | 52702.2 µs | | 剩余 = 分词/采样/编排等 host 其他 |

结论：**host 开销 ≠ 数据同步 ≠ 控制同步**，三者量级差 2–3 个数量级：
控制同步（submit）11 µs/dispatch 可以忽略；数据同步只在加载期显著；稳态时间几乎全在
**等设备**（5282 µs/dispatch）。所以「host tax」这个词必须拆开说，否则会把等设备的时间误当成主机税。

## 结论

- **能测**：单算子/普通 `Program`（GELU 等）已经全链路可用。
- **不能直接测**：模型推理的 fused/overlay 路径，当前 0 数据；需要 artlite adapter。
- host/device 的“85×”不是纯 host 税：当前 host span 是 submit→dispatch return，
  第一个 dispatch 还含 context/PDI 建立，且包含 device wait；真正的 host tax 要用
  `wall - device_busy(fdinfo)` 再扣 warmup。

## 9B 的瓶颈在哪（2026-12-09 分析）

Qwen3.5-9B Q4_K_M 实测：4.60 GB 权重，3 dispatch × **91.4 ms**，13.8 tok/s。

| 量 | 值 |
|---|---|
| 每 token 权重字节 | 4.60 GB（+ 79 MB KV / 50 MB GDN 状态的一部分） |
| 每 token 周期 | 91.4 ms × 1.81 GHz = 1.654e8 cycles |
| 有效带宽 | **27.8 B/cycle = 50.3 GB/s** |
| 本机 DDR 读上限（machine.json，实测标定） | 27.6 B/cycle = 49.96 GB/s |
| **占上限** | **100.7 %** |
| 对照 0.6B（0.33 GB / 6.8 ms） | 26.8 B/cycle → **97 %** |

**结论：decode 已经是 DRAM 带宽墙上的负载**，算力侧（VLIW slot、mmul、融合）没有空间；
92 ms/token 与「4.6 GB ÷ 49.96 GB/s = 92.1 ms」几乎相等。

可能的残余空间只在这两处：

1. **每 token 字节数**：Q4_K_M 4.6 GB → Q3/IQ3 ≈ 3.5 GB 会线性换速度（质量风险自评）。
2. **流式效率**：本机 NPU 大块 MemCopy 实测 53–58 GB/s，而这里 50.3 → 87–95 %；
   若把 BD 粒度/预取深度调到满，理论上有 5–15 %，但需要 A/B 验证。

`phases` 也确认主机侧无关：稳态 dispatch 的 host tax ~79 µs / 153 µs wall，占每 token 时间 0.09 %。

## ncu 四个 tiling 分析在 XDNA 上的可推算性（2026-12-09）

输入：9B decode 的单調用 wall（`xdna-prof phases`，排除 prefill/drafter）：

| dispatch | 用途 | wall |
|---|---|---|
| d0 | prefill（13 prompt） | 92.6 ms |
| d1 / d2 | drafter（3 context draft tokens） | 2.7 / 6.1 ms |
| **d3–d5** | **主模型 decode** | **83.66 / 84.35 / 83.99 ms** |

### 1. DRAM 屋顶 —— 现在就能算，结论：点在 DRAM 墙上

- 有效带宽：4.60 GB / 83.99 ms = **54.8 GB/s = 30.3 B/cycle**
- 标定上限：纯读 49.96 GB/s（27.6 B/cyc）；大块 MemCopy 53–58 GB/s
- ⇒ **95–103% 的 copy 上限**，即已在屋顶
- 算力侧：9B dense × 2 FLOP/token = 18 GFLOP / 83.99 ms = 214 GFLOP/s，对 ~50 TOPS 峰值 = **0.4%**
  ⇒ 点离 compute 屋顶 250×，**tiling / 融合 / mmul 对 decode 无收益**

### 2. 流量放大（traffic amplification）—— 只能推断，不能直测

- 必要搬运 = 权重一遍（4.60 GB）
- 若发生放大，实测带宽必然超过物理上限；实测已在上限 ⇒ **放大 ≈ 1.0，无浪费**
- 直接测量需要 DRAM 字节计数器（驱动级），本工具没有

### 3. line 效率 / coalescing（64 B）—— 现在测不了

- XDNA 无自动 coalescing，`vst` 丢地址低 6 位、`vldb` 丢 bits[5:2]，必须显式 64 B 对齐
- 现有可测量的代理：`banks` section（DM bank conflict，事件 77..84）
- 量级检查：54.8 GB/s ÷ 64 B = 0.47 line/cycle，远低于每通道 1 line/cycle ⇒ 行速率不是限制项

### 4. in-flight 深度 / 延迟掩盖 —— 静态可算（从设计 MLIR）

`design.mlir` 里 52 个 objectFIFO：

| 项 | 值 |
|---|---|
| depth 分布 | 1×12、2×32（无 >2） |
| 总在飞字节（depth × object） | **119.8 KiB** |
| 最大的单项 | A 流（权重对象）9.1 KiB × depth 1 = **9.1 KiB/列** |
| Little 定律 @50 GB/s | 0.5 µs → 24.4 KiB；1 µs → 48.8；2 µs → 97.7 |

按列拆：每列带宽份额 54.8/8 = 6.85 GB/s，depth 1 的 9.1 KiB 能覆盖
`9.1 KiB / 6.85 GB/s ≈ 1.33 µs` 的往返延迟。

⇒ **A 流 depth=1 正好卡在临界**：延迟 >1.33 µs 就无法完全掩盖。目前实测已在上限，
说明真实延迟 ≤1.3 µs；但也意味着**没有余量**。depth 2 会再加 9.1 KiB（+100%）余量。

### 结论（哪些能推算、哪些要新数据）

| ncu 功能 | XDNA 对应 | 现在能算吗 |
|---|---|---|
| Roofline / SOL | DRAM 屋顶 + 算力屋顶 | ✅ 已算：DRAM 屋顶点，算力利用率 0.4% |
| 流量放大 | 搬运/必要 | ◐ 可推断 ≈1.0；直测需 DRAM 计数器 |
| line 效率 / sector | 64 B 对齐 | ❌ 需新测量；代理 = `banks` 事件 |
| occupancy / 延迟掩盖 | in-flight 深度（Little） | ✅ 静态可算：119.8 KiB 总、A 流 9.1 KiB/列、临界 1.33 µs |

## banks / memtile / traffic 能否检测（2026-12-09，已实测）

XDNA 没有 GPU 式 cache，但有对应粒度的计数器事件（`aie.utils.trace.events` 的 npu2p 枚举）：

| 问题 | section | 事件 | 实测 |
|---|---|---|---|
| core L1（DM）bank conflict | `banks`（已有） | `MemEvent.CONFLICT_DM_BANK_0..7` = 77..84 | GELU 1 核：BANK_0 **554**、BANK_2 **560** / 21,361 window cycles ≈ **2.6%** |
| memtile（“L2”）bank conflict | `memtile`（新增） | `MemTileEvent.CONFLICT_DM_BANK_0..15` = 112..127 | 已可用（4 个计数器/次） |
| DRAM 侧完成的传输 | `traffic`（新增） | `ShimTileEvent.DMA_S2MM_0_FINISHED_BD`（18）、`DMA_MM2S_0_FINISHED_BD`（20） | GELU：S2MM 1、MM2S 1 个 BD |

**没有“命中率”可言**：core L1 与 memtile 都是 scratchpad + 显式 DMA，不是 cache；有意义的量是
「窗口周期内发生多少次 bank conflict」和「完成了多少个 BD」。`traffic` 给的是 BD 个数，
乘上设计的 BD 字节数就是搬运字节 → 这是目前唯一能推 traffic amplification 的硬件侧路径。

（第一次 `--section banks` 报 `rc=1 samples=0` 是我的命令行写错：内层 `python -c` 在 xdna-prof 目录下
无法 import `tests`，不是工具问题；从 artlite 目录重跑即出数据。）

## traffic amplification 与模型路径的现状（2026-12-09）

`xdna-sched traffic` 已可用：从 design 的 runtime sequence 读每个 `aiex.dma_configure_task_for`
的 `aie.dma_bd(len=…)` 得到描述符字节，乘 `traffic` section 的 `FINISHED_BD` 计数，
再和设计自己配置的字节（或 `--necessary`）比：

- **GELU fixture（rtc/Program 路径）**：2 个描述符 × 64 KiB，实测 1 BD 各方向 → **amplification = 1.000**（正确自检）
- **9B/0.6B 模型（overlay 路径）**：`--section traffic` 的 shim 计数**全为 0**
  ——说明 `TxnSetup` 只把 **core** 计数器写进了 host transaction，`mem/mt/sh` 模块的计数器配置仍留在
  设计 sequence 里（overlay 不执行）。要给模型测 traffic，需要把这三个模块的 counter 写也搬进 TxnSetup。


## 三项推进的实际结果（2026-12-09 上午）

### 1. mem/mt/sh 计数器搬进 TxnSetup —— 未生效，已定位到边界

- `txn_setup(design.mlir)` **确实**从 9B traffic 构建里解析出 8 条 head 写：
  `('write', 0, 0, 200704, 336859666)`（shim tile 0, 0，寄存器 0x31000 = 计数器控制）。
- `Sequence.__init__` 也确实把它们写进每个 transaction（core 计数器走同一路径且**有值**：
  9B decode 32/128 非零），所以 head 机制本身是对的。
- 但 shim 计数器回读仍是 **0**（9B 与 0.6B 都是）。差异只可能出在 shim 的特有路径：
  寄存器寻址（row 0 的 `tile_address` 映射）或 shim 计数器需要的额外使能/顺序。
  在核运行时读 PM 去验证是红线，不能试。

### 2. 模型级 traffic amplification —— 被 (1) 阻塞

GELU（rtc/Program 路径）已实测 **1.000**；0.6B/9B 的 shim 计数为 0，无法算搬运字节。
另外发现：静态 BD 字节**不能**当搬运量（BD 在内核循环里被硬件重复触发），必须靠 FINISHED_BD 计数。

### 3. kernel 级 dispatch 标记 —— 前进一步，但发现新的量纲问题

- 每条 trace 流有自己的 BD 写窗，已在 meta 里按窗记录 `trace_windows`（包计数）。
- 但实测发现 **1 个 32 B 包约装 10 个事件**（25,187 windows ↔ 5,136 packets，比例 ≈4.9），
  所以「包数 ÷ 2」不等于窗口数，字节/包计数都无法精确切分 dispatch。
- 结论：精确切分必须让 dispatch 边界**成为 stream 里的一个事件**（预留 marker BD 或
  kernel 侧 event）；用 dump 产物反推只能到「近似」。

### 下一步（收敛后）

1. shim 计数器：先用一个**不影响模型**的最小 rtc 算子验证「head 写 row 0 是否生效」，
   确认是寻址还是使能问题，再决定是否继续。
2. dispatch 标记：优先做「host 拥有、设备只读」的 marker BD（无竞态，不需读 PM）。


## banks / L1 / L2 / traffic 在模型上到底能测什么（2026-12-09 实测结论）

| 模块 | 计数器在 overlay（模型）路径 | 实测 |
|---|---|---|
| **core**（窗口周期、事件对） | ✅ | 9B/0.6B 均有值 |
| **mem**（core 的 L1 DM bank conflict） | ✅ | 0.6B：BANK_0 **352,751**、BANK_2 **2,541,312** 次冲突 |
| **mt**（memtile，"L2" bank conflict） | ✅ | 0.6B：BANK_0 **38,888**、BANK_1 38,890、BANK_2 41,374、BANK_3 38,939 |
| **mt 的 DMA 计数**（memtile 侧 finished BD） | ✅ | 0.6B `--sample-every 1`：S2MM **104,992** / 5 样本 ≈ **20,998 BD/dispatch**；MM2S 少得多 |
| **sh**（shim，DRAM 出口） | ❌ 全 0 | 设计里确实有 8 条 head 写、txn 也确实发出；core/mem/mt 都生效，只有 row 0 的 shim 不生效 |

因此：

- 用户问的 **banks / L1 / L2 全部可测**（core L1 + memtile 两个 bank 组都有数）。
- **traffic 可测**，但要从 **memtile 侧**数（`traffic_mt` section：`mt:25:25`/`mt:27:27`），
  不是 shim 侧。
- 放大比还差最后一块：**一个 finished BD 实际搬多少字节**。BD 在内核循环里被反复 re-arm，
  所以 `count × object_bytes` 会低估。0.6B 的估算区间：

  | 假设 | 每 dispatch 字节 | vs 330 MB 权重 |
  |---|---:|---:|
  | 10,240 B/BD（A 流对象） | 215 MB | 0.65 |
  | 同上但样本覆盖 3.3 个 dispatch | 326 MB | **0.99** |
  | 3,712 B/BD（均值） | 78 MB | 0.24 |

  要收敛，必须从设计的 BD 配置里读出 **wrap/step 与重复次数**（`dma_bd` 的
  `sizes/strides` + BD 重装方式），不能只用 `len`。


### memtile DMA 计数的两个坑（2026-12-09 补测）

1. **SEL0 与 SEL1 计数完全相同**（同一 run 各 104,992）。两者相加会把流量算成 2 倍；
   应当只用其中一个。0.6B 实测 **20,998 BD/dispatch**。
2. **object 归属**才是剩余误差来源：设计里 BD 大小有三档 `{128, 4352, 10240}`，
   权重流（A）与激活流（X）、输出流（C）各用不同档。用 10,240 B 算得 215 MB/dispatch
   （0.65× 权重）；若某流的对象更大或样本覆盖的 dispatch 更少，比值落回 ≈1.0。
   要精确，必须把「通道 → FIFO」的映射解出来（design 里 channel 分配在 `aie-assign-channels`
   阶段，不在 `design.mlir` 文本里）。

### 0.6B 的放大比估算（收敛版）

- 单 SEL 计数 **104,992 BD / 整个 run**；CLI 报 **3 个 decode dispatch**（+1 prefill）→ **≈35,000 BD/dispatch**
- A（权重）流对象 **10,240 B**（设计里 `A0..A7` 的 BD 大小；`X` 4,352、`C/D` 128）
- ⇒ **358 MB/dispatch vs 330 MB 权重 = 1.09×**

即 **没有有意义的流量放大**（1.0–1.1 之间，取决于 dispatch 计数口径），与「已在 DRAM 屋顶」一致。
误差来源已缩小到「一个样本恰好覆盖几个 dispatch」，用 `phases` 与 counters 同轮即可钉死。

### 放大比钉死：1.033×（同轮 counters + phases，2026-12-09）

同一次运行里同时开 `ARTLITE_PHASES` 与 memtile counters（`--sample-every 1`），得到逐 dispatch 对应：

| dispatch | wall (µs) | S2MM SEL0 BD |
|---|---:|---:|
| 0 | 4,870.0 | 0 |
| 1 | 2,160.0 | 0 |
| 2 | 1,029.4 | 5,080 |
| 3 | 5,397.9 | **33,304** |
| 4 | 6,313.7 | **33,304** |
| 5 | 6,060.9 | **33,304** |

稳态 **33,304 BD/dispatch** × A 流对象 **10,240 B** = **341.0 MB** vs 0.6B 权重 **330 MB**
⇒ **amplification = 1.033**。

**结论：0.6B decode 没有有意义的流量放大**（3% 是对象粒度）。工具侧已支持这条路径：

```bash
xdna-sched traffic DESIGN.mlir COUNTERS --bds-per-dispatch 33304 --object-bytes 10240 --necessary 330000000
# → moved 341032960 B, amplification 1.033
```

## kernel 级 dispatch 切分：已解决（2026-12-09）

结论：**不需要 marker BD，也不需要 kernel 改动**。trace 缓冲是累积的，所以只要在每次 dump 之后
**用 CPU 把该 dump 解析一遍、数出窗口数**，两次 dump 的差就是这一次 dispatch 的窗口数——精确、无竞态、
不读 PM。

实现：`ARTLITE_PROFILE_COUNT_WINDOWS=1`（opt-in，默认关）→ `count_windows()` 解析 `.ttbin` 并在 meta 里写
`windows_total`；`xdna-prof` 的 `segment_by_meta` 用它的差分，`dispatch_source = meta_windows_total`。

0.6B 实测（`-n 4`，`tiles=0,4;1,4`，`win=tile`）：

| dispatch | windows | tiles | median cycles | total cycles |
|---|---:|---|---:|---:|
| 2 | 1,230 | 2 | 1496 | 1,846,178 |
| 3 | 7,992 | 2 | 1000 | 8,589,747 |
| 4 | 8,007 | 2 | 998 | 8,594,994 |
| 5 | 7,995 | 2 | 999 | 8,600,245 |

代价：每次 dispatch 多约 **1 秒 CPU**（只解析、不落 JSON），设备时间不受影响；`W_DISPATCH_GUESS` 消失。

三个踩过的坑：
1. `parse_trace` 把每个标记输出成 **B 和 E 两条事件**，只数 name 会算成 2 倍；必须只数 `ph == "B"`。
2. 前几个 run 没有计数（`None`），要按「沿用上一个值」处理，否则整段判定失败。
3. 包数（32 B）不等于窗口数（1 包约装 10 个事件），所以只有解析才是准的。

## code paging 的开销能不能 profile（2026-12-11）

**能测成本，还画不出时间线。** 现有工具能拿到「一次页加载多贵」，拿不到「加载与计算交替的完整时间线」。

### 已测（本机，paging probe 自带的 event0/event1 窗口 + core 计数器）

paging probe（`tests/operators/test_paging.py`）在核里对每次页加载都打了
`event0()/event1()`，所以它自己的计数器就是页加载耗时：

| transport | 负载 | 实测 |
|---|---|---|
| **self-DMA**（vision 式：shim 广播 → core 自搬进 PM） | 5 槽 = **28,800 B** | **15,057 cycles ≈ 8.3 µs**，即 **1.91 B/cycle** |
| **memtile**（decode 式：memtile store → 核请求） | 32 B 页 | **113 cycles** |
| memtile | 32 B + **11,584 B** 两页 | **19,722 cycles** |

self-DMA 的 1.91 B/cycle 与 indexhub 报告里 1.9–2.4 B/cycle 一致；绝对值比报告（Strix Halo）慢，
因为本机是 Strix Point。报告里 SD15 的 2 槽 × 5,760 B = 11,520 B ≈ 4,830 cycles ≈ 2.7 µs 是同一条曲线上的点。

### 为什么还画不出时间线

1. paging probe 用 `OverlayDevice` + **手搓 transaction** dispatch，不走 `Program.dispatch`，
   也不走 overlay 的 `Sequence`；trace BO 因此从未被 append → 没有 `.ttbin`。
   我们的 `_TraceKernel` 覆盖了 `Program` 和 `Sequence` 两条路，**没覆盖裸 transaction**。
2. 一旦把 trace BO 接进 `OverlayDevice.dispatch`（`_arm_trace` 那套已有），probe 的
   `event0/event1` 就会变成「一次页加载一个窗口」，直接得到加载/计算交替的时间线。
3. 0.6B Q4_1 **不使用 paging**（`paged_formats` 只对 4 种以上格式的模型生效，如 Llama Q3_K_M）；
   要模型级 paging 时间线，得用 4 格式的 GGUF。

### 红线提醒

probe 的 `read_aie_reg()` 走的是 debug tile-access（`AMDXDNA_AIE_TILE_READ`）。它只在 **dispatch 结束、
阵列空闲** 之后读，这正是 2026-11-27 事故的反面；任何时间线方案都不允许在核运行时读 PM。
