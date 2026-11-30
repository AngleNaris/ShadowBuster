# ShadowBuster v1.6.10 全链路 DSP 评估报告

## 1. 评估目标

判断当前 ShadowBuster 是否满足以下产品目标：

> **为不是特别懂音乐的人，提供一个快速提升 AI 音乐音质的工具。**

并评估当前全链路 DSP 与软件处理性能是否仍有明显优化空间。

本报告基于 **ShadowBuster v1.6.10**，Release 日期为 2026-09-28，对应提交：

`6773883cff137ed57415b93995321a7b901af90b`

评估覆盖 Lew 高频重建、HTDemucs 6-stem、Bass/Drum/Vocal、声场与降噪、Guitar/Synth、Premaster Hygiene、Reference Mastering、独立母带、最终 Width、Loudness/Limiter、质量报告、缓存和 Draft Preview。

---

# 2. 总体结论

## 2.1 是否已经满足设计目标

### 结论：**部分满足，但还没有完全达到。**

ShadowBuster 已经不是一个简单的“EQ + Limiter”工具，而是一套结构比较完整、具备多层保护意识的 AI 音乐修复与母带系统。

已经做得比较成熟的地方包括：

- 原混音残差保留，避免直接依赖 stems 重建；
- Bass / Drum / Vocal 多处采用联动检测和有界控制；
- Bass 饱和使用 4× oversampling；
- 高频降噪带置信度、音乐性保护和衰减预算；
- Reference Mastering 有 tone projection、保护和 fallback；
- Loudness / True Peak / Limiter 有显式预算；
- PCM24 最终写出后会重新读取校验；
- AI 中间结果已有跨参数复用缓存；
- 输出附带 mastering / quality diagnostics。

这些说明底层 DSP 已经具备可继续收敛的基础。

但当前系统仍然更擅长：

> **“按照用户参数制造变化”**

而不是：

> **“替不懂音乐的人判断哪些地方该动、该动多少、什么时候应该停止。”**

当前最大的产品缺口是：

1. 一部分保护只产生 warning，没有真正反向约束 DSP；
2. 某些默认处理仍有机会主动制造新的风险；
3. 当前最新版缺少足够规模的、完整全链路、等响度听音验证；
4. 首次试听准备仍然偏重，不完全符合“快速获得改善”的体验目标。

---

# 3. 当前处理链路

```text
输入音频
  ↓
44.1kHz / Stereo 统一
  ↓
┌──────────────┬──────────────────┐
│ 原始音频端点 │ Lew 重建音频端点 │
└──────┬───────┴─────────┬────────┘
       ↓                 ↓
   6-stem             6-stem
    分离                分离
       └────────┬────────┘
                ↓
     Guidance 混合原始 / 重建
   音频与 stems 使用统一峰值缩放
                ↓
           Bass 增强
                ↓
           Drum 增强
                ↓
      声场去拥挤 / 高频降噪
                ↓
       Guitar / Synth 增强
                ↓
      Vocal 平衡 / 压缩 / Air
                ↓
     Premaster Hygiene
      40Hz HP / 20kHz LP
                ↓
 Reference / EQ / Final Width
                ↓
 Loudness / Limiter / True Peak
                ↓
 PCM24 + Mastering Report
       + Quality Report
```

---

# 4. 当前架构中值得保留的部分

## 4.1 Delta-add 保留残差

当前大量分轨处理采用：

```text
output_mix = current_mix + processed_stem - original_stem
```

而不是：

```text
output_mix = sum(processed_stems)
```

这样 Demucs 无法解释的残差仍保留在原混音里。

这是当前最值得保留的设计之一。

---

## 4.2 多数 DSP 已经不是无条件固定处理

当前以下模块都带有某种“检测 + 授权 + 边界”：

- Bass Auto Clarity
- Kick/Bass Sidechain
- Drum transient
- Spatial unmask
- Adaptive denoise
- Reference guard
- Limiter dynamic budget

对于新手工具，这是正确方向。

---

## 4.3 Bass / Drum 使用立体声联动控制

新版已经避免左右声道独立检测造成的声像漂移。

多处使用：

- 多声道平均功率
- 共享 transient curve
- 共享 activity gate
- M/S 联动

结构合理。

---

## 4.4 独立母带不是简单硬追目标响度

Finalizer 会：

- 测 integrated LUFS；
- 搜索合适 gain；
- 检查 limiter P95 gain reduction；
- 检查 max gain reduction；
- 检查 true peak；
- 达不到目标时允许低于目标；
- 最终写 PCM24 后回读核验。

这一点比普通“一键母带”实现稳健得多。

---

# 5. 主要算法风险

## 5.1 P0：最终 Width 可能主动制造新的单声道兼容风险

当前独立母带声场主要以 Side 能量占比做上限保护。

但：

> **限制 Side 能量，不等于保证相关性和 mono fold-down 不变差。**

### 本次数值反例测试

使用 4 秒合成立体声信号：

| 状态 | Stereo Correlation | Mono Fold-down Loss | Side Energy Fraction |
|---|---:|---:|---:|
| 输入 | +0.300 | -1.87 dB | 35.0% |
| 默认 `wet=0.6 / width=6dB` | **-0.157** | **-3.75 dB** | 57.9% |
| 满档 `wet=1 / width=12dB` | -0.400 | -5.23 dB | 70.0% |

这个测试不能证明所有真实歌曲都会发生问题。

它证明的是：

> 当前 Width 的保护规则不能保证“默认处理不会把原本正常的输入推入新的兼容性 warning”。

更关键的是，Quality Report 已经知道：

- `stereo_correlation < 0`
- `mono_fold_down_loss < -3dB`

应当 warning。

但主 DSP 不会因此自动缩小 Width。

### 建议

把 Quality Guard 从：

```text
事后报告
```

升级成：

```text
处理决策的一部分
```

例如：

```text
requested width
   ↓
candidate render
   ↓
measure degradation vs input
   ↓
if newly introduced degradation exceeds budget:
    reduce admitted width
```

保护对象应优先是：

> **本次 DSP 新增的损伤。**

而不是把所有本来就宽的音乐强行改窄。

---

## 5.2 P0：固定 40Hz 高通不适合所有音乐

当前 Premaster Hygiene 默认使用实际 -3dB 点约 40Hz 的高通。

### 当前实际响应

| Frequency | Attenuation |
|---|---:|
| 20 Hz | -17.62 dB |
| 25 Hz | -11.37 dB |
| 31.5 Hz | **-6.33 dB** |
| 40 Hz | -3.00 dB |
| 50 Hz | -1.36 dB |

这对无意义的 rumble 很有效。

但对于：

- EDM sub；
- cinematic bass；
- synth bass；
- intentionally extended low end；

31.5Hz 仍可能是真正的音乐内容。

因此：

> **“低于 40Hz”不能直接等价成“无用能量”。**

### 建议

改为素材自适应：

```text
分析 <40Hz：
- 能量比例
- 持续性
- 与主体音乐的关联
- 对 limiter headroom 的占用

→ 决定：
  不处理
  25–30Hz
  30–35Hz
  40Hz
```

UI 只需要显示：

> “清理无用超低频”

不必让新手理解 cutoff。

---

## 5.3 P0：同一个 stem 的多个原始 delta 叠加，不完全等价于真正串联

当前一些路径等价于：

```text
s
+ [Denoise(s) - s]
+ [Enhance(s) - s]
```

而真正的串联是：

```text
Enhance(Denoise(s))
```

两者一般不相等。

风险例子：

1. Denoise 从原始 stem 减少高频；
2. Guitar/Synth enhancement 再从原始 stem 计算 presence delta；
3. 后级 delta 可能把前面削掉的部分重新带回来。

### 建议

保留 original residual，但维护 `working_stem`：

```text
original stem
  ↓
denoise
  ↓
EQ
  ↓
width
  ↓
processed working stem

mix += processed_stem - original_stem
```

这样既保留 residual，又保证同轨处理真正串联。

---

## 5.4 P1：Lew 默认约 75% 重建，缺少“是否需要重建”的判断

当前默认：

```text
guidance = 1.5
wet = guidance / 2
```

即：

```text
75% reconstructed
25% original
```

问题不是 75% 必然错误。

问题是：

- 已经高质量的输入；
- 明显带宽缺失的输入；
- 低码率编码输入；
- 高频已经完整的 AI 音乐；

目前默认重建策略差异还不够明显。

### 建议

Lew 前增加：

- effective bandwidth
- high-band roll-off
- spectral discontinuity
- HF entropy
- transient preservation proxy
- stereo consistency

让 reconstruction amount 根据损伤程度变化。

未来也可以实验：

```text
original
+ confidence-weighted reconstruction residual
```

而不是固定 full-band wet/dry。

但需要重新听测后才能替换现方案。

---

## 5.5 P1：局部安全不完全等于全链最优

现在可能出现：

```text
Bass enhancement
→ Drum transient
→ Vocal compression
→ Width
→ Loudness boost
→ Limiter
```

前级努力增加瞬态，后级可能又大量压回去。

默认 normal 目标约：

```text
-9.20 LUFS
```

对于一部分音乐，这是相当成品化的响度。

建议未来建立全链反馈：

```text
if limiter active fraction too high
or GR too deep:
    reduce upstream aggressiveness
or
    accept lower final loudness
```

目标应是：

> **保留音乐性优先于追响度数字。**

---

# 6. 现有测试覆盖的真实含义

## 6.1 工程回归很充分

v1.6.10 Release 记录：

- **695 passed**
- **11 skipped**
- **29 subtests passed**

这证明工程稳定性覆盖较好。

---

## 6.2 当前低频默认值已经经过实际听音调整

当前默认：

```text
sub = 2.0 dB
punch = 3.0 dB
trans = 0.4
sat = 0.2
```

来自两轮实际听音校准。

这说明当前默认已经明显比早期 6dB sub 更克制。

---

## 6.3 Holdout 工程门禁通过，但主观音质门禁仍未完全完成

已有 Holdout 确认：

- no clipping
- no length drift
- low-frequency response monotonic
- strong setting expresses intent
- mastering sidecars valid

但仓库自己的结论仍记录：

```text
音质门禁：pending
```

即：

> 工程安全 ≠ 主观音质最终验收。

---

## 6.4 66 个 mastering outputs 不能理解成 66 首完整全链路歌曲

已有 66 个母带成品来自：

- 7 个版本的多组参数片段；
- 1 首完整歌曲的多个 mastering variant。

而且该实验没有重新跑：

- Lew
- Demucs
- Bass
- Drum
- Vocal

所以这批实验主要证明：

- mastering stability
- loudness
- true peak
- EQ
- reference behavior
- output integrity

不能直接证明：

> v1.6.10 默认全链路对大量 AI 音乐普遍变好听。

---

# 7. 建议下一步建立真正针对产品目标的听音集

建议固定 **30–50 首**测试集。

覆盖：

- Pop
- EDM
- Rock
- Ballad
- Orchestral
- Synthwave
- Lo-fi
- Female vocal
- Male vocal
- Dense arrangement
- Minimal arrangement
- Bass-heavy
- Bright / harsh
- Already-good AI music
- Deliberately lossy audio

每首至少：

```text
A = Original
B = Loudness-only baseline
C = ShadowBuster default
```

全部：

- equal loudness
- randomized
- hidden labels

评分：

### Improvement

- clarity
- vocal intelligibility
- low-end definition
- punch
- soundstage
- overall preference

### Damage

- watery artifacts
- vocal hollowness
- cymbal roughness
- pumping
- bass thinning
- transient flattening
- mono degradation

真正应该追求：

```text
default preferred > original
damage rate low
```

而不是：

```text
每首歌都必须变化很多
```

---

# 8. 性能评估

## 8.1 当前最大已知资源瓶颈之一：整曲 Mastering

历史实验：

完整 232.4 秒音频：

| Mastering Variant | Time | Peak RSS |
|---|---:|---:|
| Off / Neutral | 43.3 s | 5.61 GiB |
| Off / Bright | 65.3 s | 5.80 GiB |
| Reference 50% / Bright | 155.5 s | **6.47 GiB** |

说明：

> 即使不算 Lew / Demucs，母带阶段仍有显著内存与计算优化空间。

---

# 9. 性能热点

## 9.1 Finalizer 反复扫描整曲

Finalizer 最多迭代约 18 次。

每轮可能包含：

```text
4× oversampling
linked limiter
downsampling
true peak
LUFS
GR percentiles
```

Reference path 还可能再跑 baseline。

### 建议

拆为：

```text
Analysis
Candidate search
Final render
Final verification
```

复用：

- loudness block energies
- raw peak info
- candidate-independent metrics

减少整曲重复扫描。

---

## 9.2 Guard 只需要部分指标，却调用完整 `measure_audio`

当前完整 metrics 还会额外计算：

- short-term LUFS
- momentary LUFS
- LRA
- spectrum
- low-band metrics
- full true peak

建议拆成：

```text
measure_guard_metrics()
measure_mastering_metrics()
measure_full_report()
```

---

## 9.3 Python 逐样本 envelope loop 有明显局部优化空间

当前一些 DSP 仍存在：

```python
for i in range(len(audio)):
    ...
```

例如：

- Drum gate
- Bass gate
- follower / compressor

### 本次局部 benchmark

输入：

- 30 秒
- 44.1 kHz
- Stereo synthetic signal

优化方法：

- moving RMS 使用保持边界语义一致的均值滤波；
- 递推 envelope 使用 Numba JIT。

结果：

| Implementation | Median Time |
|---|---:|
| Current-style Python loop | 0.544 s |
| Optimized hot run | 0.036 s |
| Local Speedup | **≈15.1×** |

测试输入上：

```text
control curve max difference = 0
```

首次 JIT 另约：

```text
0.31 s
```

### 注意

这个结果只证明：

> 某些纯 Python DSP 控制循环有很大的廉价优化空间。

不能写成：

> ShadowBuster 整体可以快 15 倍。

整链大头仍可能是：

- Lew
- Demucs
- Matchering
- Mastering oversampling

---

## 9.4 Independent Mastering 时应更早跳过无效 Width 工作

当前独立母带路径会把主要 Width 放在最终 mix。

上游 reshape 会收到：

```text
wet = 0
```

因此 width-only 的计算可以更早：

```text
early bypass
```

保留：

- denoise
- unmask

即可。

这是风险较低的性能优化。

---

## 9.5 Draft Preview 首次仍偏“整曲准备”

虽然 UI 已经按 1 秒 chunk 取数据，但 `prepare()` 会先准备完整 endpoints。

首次可能涉及：

```text
full decode
full Lew
full dry 6-stem
full reconstructed 6-stem
```

然后用户才试听局部。

对于“快速提升”工具，更关键的是：

> **Time to first audible result**

### 建议

首次试听：

```text
selection
+ context
→ local AI preparation
→ real local DSP
→ immediate audition
```

正式导出再准备整曲。

当前 chunk 主要解决的是：

> WebChannel payload

不是：

> 首次 AI 计算量。

---

## 9.6 不建议为了性能直接退回 4-stem

已有历史 benchmark：

### GPU，60 秒

| Model | Time |
|---|---:|
| htdemucs | 2.6 s |
| htdemucs_6s | **1.4 s** |

### CPU，20 秒

| Model | Time |
|---|---:|
| htdemucs | 6.9 s |
| htdemucs_6s | **4.3 s** |

这是有限环境数据，不代表所有机器。

但它足以说明：

> “轨数少 = 一定更快”

并不成立。

---

## 9.7 Cache 仍可减少重复 hash / copy

目前多个 downstream stage 可能重复 fingerprint 同一套 stems。

建议 AI artifact 写入：

```text
immutable manifest
content id
```

下游直接依赖 content-id。

同时按昂贵程度区分缓存：

```text
Tier A: AI inference
Tier B: reference/mastering
Tier C: cheap DSP
```

优先保留昂贵 AI 产物。

---

## 9.8 Reference tone target 可以单独缓存

Draft Preview 已经有 reference curve cache。

正式 Reference Mastering 也可以把：

```text
input + reference
→ broad tonal target
```

独立缓存。

下游：

- loudness
- final width
- EQ

变化时不必重复生成昂贵 reference candidate。

最终 guard 仍必须针对当前 candidate 重算。

---

## 9.9 GUI 与 Torch 继续保持进程隔离

当前 subprocess 隔离有明确历史原因：

QtWebEngine + 同进程 CUDA 初始化曾出现卡死。

正确方向不是把 Torch 放回 GUI。

更适合：

```text
GUI process
   ↕ IPC
persistent audio worker
```

持久 worker 可以：

- 模型只加载一次；
- 减少 Python/runtime 启动；
- GUI 继续隔离。

---

# 10. 产品层建议

## 10.1 新手模式应减少“用户决策”，而不是减少底层算法

建议前台收敛成 3 种意图：

### 保真整理

- conservative reconstruction
- adaptive cleanup
- minimal width
- dynamic mastering

### 清晰有力

- standard low-end repair
- transient enhancement
- adaptive clarity
- moderate width
- normal mastering

### 强化成品感

- stronger transient
- stronger width authorization
- louder target
- stricter fallback

高级用户再展开完整参数。

---

## 10.2 把系统的真实决策展示给用户

例如：

```text
✓ 检测到低频稍浑
  285Hz 降约 1.1dB

✓ 检测到 Kick / Bass 冲突
  Kick 时 Bass 让位约 0.8dB

✓ 高频噪声置信度不足
  本曲未启用降噪

⚠ 原曲已经较宽
  用户请求 60%，实际采用 31%

✓ 为保护动态
  最终响度停在 -10.1 LUFS
```

比让新手直接理解一堆 DSP 旋钮更符合设计目标。

---

# 11. 建议实施顺序

## P0：安全 / 默认行为

1. Final Width 根据 correlation / mono degradation 自动收回
2. 统一 reshape 与 mastering 的声场保护语义
3. 固定 40Hz hygiene 改为素材自适应
4. 审查同 stem 多个 delta 的组合方式
5. 建立最新版全链 equal-loudness listening suite

## P1：性能 / 快速反馈

1. Finalizer 减少重复整曲扫描
2. Guard metrics 按需计算
3. 逐样本 DSP loop JIT / vectorize
4. `wet=0` Width 逻辑 early bypass
5. Preview 改为片段优先准备
6. Reference tonal target 独立缓存
7. Stem immutable manifest 减少重复 hash
8. Persistent audio worker

## P2：产品收敛

1. 新手意图模式
2. Quality report 参与实际 DSP 决策
3. requested vs accepted processing 可视化
4. “无需处理”成为合法结果
5. 固定跨风格 regression listening suite

---

# 12. 最终判断

ShadowBuster 当前最有价值的地方是：

> **已经建立了一个值得继续收敛的正确架构，而不是需要推倒重写。**

下一阶段最重要的不是继续增加更多 DSP。

而是让系统从：

> “我能增强 Bass、鼓、人声、声场和母带。”

进一步变成：

> **“我知道这首歌哪些地方值得处理，也知道什么时候应该少动。”**

当以下几点完成后：

- 风险反馈真正参与 DSP 决策；
- Hygiene / Reconstruction 更自适应；
- 首次试听不再依赖整曲准备；
- 最新版完成足够规模的全链 equal-loudness 听音验证；

这个产品目标才算真正站稳。

---

# 13. 本次测试结果摘要

### 算法风险反例

```text
Input:
Correlation = +0.300
Mono Fold-down Loss = -1.87 dB
Side Fraction = 35.0%

Default Width:
Correlation = -0.157
Mono Fold-down Loss = -3.75 dB
Side Fraction = 57.9%

Max Width:
Correlation = -0.400
Mono Fold-down Loss = -5.23 dB
Side Fraction = 70.0%
```

### 40Hz Hygiene 响应

```text
20 Hz   -17.62 dB
25 Hz   -11.37 dB
31.5 Hz  -6.33 dB
40 Hz    -3.00 dB
50 Hz    -1.36 dB
```

### Python DSP 局部性能测试

```text
30s / 44.1kHz / stereo synthetic input

Current-style gate:
0.544 s median

Optimized hot run:
0.036 s median

Local speedup:
~15.1x

Maximum control-curve difference:
0

First JIT overhead:
~0.31 s
```

### 历史完整母带资源测试

```text
232.4s audio

Off / Neutral:
43.3s
5.61 GiB peak RSS

Off / Bright:
65.3s
5.80 GiB peak RSS

Reference 50% / Bright:
155.5s
6.47 GiB peak RSS
```

---

# 14. 备注

本报告中的局部 benchmark 只用于定位代码热点。

**禁止把局部 15.1× 直接描述成“ShadowBuster 整体快 15.1 倍”。**

正式性能基准建议后续固定：

```text
benchmarks/
  commit.txt
  machine.json
  inputs/
  commands.txt
  results/
  profile/
```

每次 DSP / Runtime 大改后重复运行。
