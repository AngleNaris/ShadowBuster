<!-- starcode:context-document
{
  "schemaVersion": 1,
  "id": "dsp-pipeline",
  "title": "AI 修复、六轨分离与分轨 DSP 处理链路规格与契约",
  "applicability": {
    "modules": ["dsp-pipeline", "apollo-scripts", "pipeline-cache"],
    "paths": ["studio_backend.py", "prepared_audio.py", "pipeline_cache.py", "audio_worker.py", "apollo_scripts/*.py"]
  },
  "dependsOn": ["workspace"],
  "sections": [
    {
      "id": "overview-and-orchestration",
      "title": "模块定位、管线编排与全局不变量",
      "global": true
    },
    {
      "id": "stage-specifications",
      "title": "分阶段模块职责与关键 DSP 指标",
      "global": false
    },
    {
      "id": "known-limits",
      "title": "已知限制与待优化边界",
      "global": false
    }
  ]
}
-->

<!-- starcode:section overview-and-orchestration -->
# 模块规格与契约：AI 修复、六轨分离与分轨 DSP 处理链路（`dsp-pipeline`）

> 绑定模块：`studio_backend.py`、`prepared_audio.py`、`pipeline_cache.py`、`audio_worker.py`、`apollo_scripts/*.py`
> 当前引擎版本：`DSP_ENGINE_VERSION = "dsp-v11-20261208"`｜内部音频格式：`AUDIO_FORMAT_VERSION = "f32-internal-1"`（44.1 kHz / 立体声 / 32-bit float WAV）
> 上级入口：[`PROJECT.md`](../../PROJECT.md)｜母带引擎契约：[`mastering-engine.md`](mastering-engine.md)

---

## 1. 管线编排与核心契约

### 1.1 阶段执行顺序

`studio_backend.run_pipeline()` 按以下固定顺序执行，任何阶段均支持旁路（`bypass`）、进度回调（`progress`）与进程树级强取消（Windows `taskkill /T /F`、macOS `os.killpg`）：

```text
输入音频
 → [0] 高频重建（Lew / Apollo，可选端点混合）
 → [1] 六轨分离（Demucs htdemucs_6s 默认；CLI 保留 htdemucs 四轨兼容）
 → [2] 低频增强（apollo_scripts/bass_enhance.py，消费 bass + 可选 drums 侧链）
 → [3] 鼓组增强（apollo_scripts/drum_enhance.py，消费 drums）
 → [4a] 声场重塑与降噪（apollo_scripts/soundstage_reshape.py + ambience_width.py + noise_profile.py，导出 working_stems）
 → [4b] 可选分轨增强（apollo_scripts/stem_enhance.py：guitar → synth[other+piano]，全零跳过）
 → [4c] 人声调整（apollo_scripts/vocal_adjust.py，消费 working_stems/vocals + 原始平衡参考）
 → [5a] 母带前卫生滤波（apollo_scripts/premaster_hygiene.py，进入母带前统一执行）
 → [5b] 母带定版（mastering/ 独立母带 v13 或遗留 Soren styled）
```

### 1.2 全局不变量（Invariants）

1. **Delta-Add 与分离残差保留**：所有分轨增强阶段一律以完整上一阶段混音 `in_mix` 为基底叠加处理差值 `processed_stem - original_stem`，完整保留 Demucs 的分离残差（`mix - Σstems`），避免丢“胶感”。
2. **跨阶段工作分轨（`working_stems`）与累计缩放（`stem_scale`）**：
   - `stage_reshape` 导出经声场/降噪实际准许掩码同步更新后的 `working_stems`，后续 `guitar`、`synth`、`vocals` 从 `consumer_stem_dir`（即 `working_stems`）读取基底，确保差值叠加一致（v1.6.11 修复，消除人声重构误差从 ~0.05 降至 `~1e-16`）。
   - 各阶段峰值保护（−0.5 dB 静态缩放）通过 `stem_scale` 向下游累计传递，保证分轨与混音同尺度。
3. **旁路与透传契约**：
   - 仅当 `bass`、`drums`、`reshape`、`vocals` 四个分轨消费阶段全部旁路时，自动跳过 Demucs 分离与 `guitar/synth` 可选阶段。
   - 旁路 Lew 时若输入非 44.1 kHz / 立体声，会先通过 FFmpeg 统一转换为 44.1 kHz / 2ch / float32；但**六个阶段全部旁路时逐字节透传原文件**（包含单声道文件）。
   - 不得复用历史运行遗留的旧报告（各阶段执行前主动清理残留旧报告文件）；其中被旁路阶段不产生阶段报告，而 `stage_reshape` 透传分支在收到 `report_json` 时会写入本次运行的未施加报告（`applied: false, reason: "passthrough"`），确保报告与阶段产物同批生成并满足缓存契约。
4. **双层内容寻址缓存（`pipeline_cache.py` + `prepared_audio.py`）**：
   - **Tier A（AI 准备缓存，`prepared_audio.py`）**：仅绑定输入 MD5、模型权重大小/mtime、推理代码与 `QUALITY_CHUNKS`，**不包含下游 DSP/母带参数**；六轨路径下缓存“原曲六轨”与“纯 Lew 重建六轨”两端点，调整 `guidance` 或吉他/低频/母带参数均无需重复跑 Lew 或 Demucs。
   - **Tier B（DSP / 母带阶段缓存）**：缓存身份包含 `APP_VERSION`、`DSP_ENGINE_VERSION`、`AUDIO_FORMAT_VERSION`、各脚本/引擎源码指纹、上游文件 MD5（经 `(realpath, size, mtime_ns)` 内存记忆化防重复读盘）与阶段参数；阶段成品与阶段元数据 JSON 报告一并入缓存，命中后自动重绑报告路径/mtime。
5. **常驻工作器（`audio_worker.py`）**：
   - `SB_WORKER=1` 常驻工作器基础设施（JSON lines over stdin/stdout + 协作取消 `sb_worker.check()`）与单测已实现，保持与 Qt GUI 进程隔离；实际生产管线（Lew / Demucs / DSP / 母带）目前仍统一经 `_run_stream` 调度子进程，尚待逐项接线与验证。

---

<!-- starcode:section stage-specifications -->
## 2. 分阶段模块职责与关键 DSP 指标

### 2.1 高频重建与六轨分离

| 模块 | 权威文件 | 核心机制与关键指标 |
| --- | --- | --- |
| **高频重建（Lew / Apollo）** | `studio_backend.stage_lew`、`prepared_audio.lew`、`Apollo/lew_upscale.py`（只读外部） | `quality` 档位分块：`QUALITY_CHUNKS = {0: (6.0s, 0.5s), 1: (15.0s, 2.0s), 2: (10.0s, 3.0s)}`；`guidance ∈ [0, 2]`（默认 `1.5`）线性映射干湿混合比 `wet = guidance / 2`，以 `guidance=2.0` 推理一次后混合缓存；macOS MPS 自动开启 fp16 autocast（实测相对 fp32 SNR ≈ 58.7 dB） |
| **六轨分离（Demucs）** | `studio_backend.stage_demucs`、`prepared_audio.demucs`、`apollo_scripts/demucs_shared.py` | GUI 固定 `htdemucs_6s`（`vocals/drums/bass/other/guitar/piano`），CLI 默认 `htdemucs_6s` 并保留 `htdemucs` 四轨兼容；Manager 共享 GPU Python 路径走 `demucs_shared.py` 保持 32-bit float 原始电平输出 |

### 2.2 低频、鼓组与低频协调授权

| 模块 | 权威文件 | 核心机制与关键指标 |
| --- | --- | --- |
| **低频协调策略** | `apollo_scripts/low_freq_policy.py` | 纯函数单源：`u_low = clip(max(sub/4, punch/3, trans/0.5, sat/0.4), 0, 1)`。四颗低频旋钮全零 → `u_low = 0` → Kick/Bass 侧链与自动清晰度精确恒等（零暗中处理）。工厂默认经两轮听音标定定版：`sub_db=2.0, punch_db=3.0, trans=0.4, sat=0.2`（`u_low=1.0`） |
| **贝斯增强** | `apollo_scripts/bass_enhance.py` | ① **65 Hz Sub 低架**（`SUB_SHELF_FC = 65.0`，10 Hz 渐近等于请求 dB，65 Hz 为半 dB 中点，Side 相对衰减 `−6 dB` 保低频凝聚，功率域立体声联动活动门 `−45 dB / 40 ms atk / 250 ms rel`）；<br>② **4× 过采样饱和**（`drive=1.6`，`tanh(drive*x)/drive` **小信号单位增益归一**，不隐含抬升基波；支持 P2-2 非对称 2 次偶次谐波 `sat_even ∈ [0,1]` + 12 Hz 零相位 DC 阻断；180–500 Hz 低中频增量预算最大削减 `−3 dB`）；<br>③ **自动清晰度**（GUI 恒开 / CLI `--bass-auto-clarity` opt-in：全曲联动 Welch 分析后施加 285 Hz 泥浊削减 ≤ `1.5×u_low dB` 与 800 Hz 清晰度提升）；<br>④ **Kick/Bass 有界侧链**（检测 drums `35–140 Hz` thump + `1–3 kHz` attack + 频段均衡三条件联合置信，仅 duck bass `20–180 Hz` 零相位带通分量，理论最大 duck `3.0×u_low dB`）；<br>⑤ **包络加速**：`_ar_envelope` 统一由 `numba.njit(fastmath=False)` 加速，缺失 numba 时回退逐位等价 Python |
| **鼓组增强** | `apollo_scripts/drum_enhance.py` | 仅作用于 `drums` 分轨（GUI 的 Punch / Transient 路由至此）：<br>① **90 Hz Bell（Q=1.2）** 强化 kick body（`punch_db ∈ [0, 10]`）；<br>② **dB 预算制立体声联动瞬态强调**（快/慢包络 `5 ms / 80 ms`，阈值 `+6 dB`，主敲击区 `120 Hz–8 kHz` 上限 `4×trans dB`，`>8 kHz` 减半防镲片硬化，相对活动门 `−40 dB`）；<br>③ 功率域快启动门控（`−45 dB / 5 ms atk / 150 ms rel`） |

### 2.3 声场重塑、伴奏空间生成与高频降噪

| 模块 | 权威文件 | 核心机制与关键指标 |
| --- | --- | --- |
| **窄中置伴奏空间生成** | `apollo_scripts/ambience_width.py`、`apollo_scripts/soundstage_reshape.py` | 仅以 `other / guitar / piano` 为输入，**排除 `drums / bass / vocals`**。用两路短全通级联（3.1/7.3 ms 与 4.7/11.3 ms）生成确定性反对称 Side 差值（Mid 严格保真），按 4096 点 STFT（75% overlap）局部 `S/M < 0.5` 与声道居中度门控（已有宽区域或偏置区域减少/停止生成），120–240 Hz 平滑高通；**DSP v10 局部 Side 相位抵消保护**：以原始混音 Side 为参考，预测局部侧边能量下降 >0.5 dB 时衰减反相新增成分。生产链空间增量在分轨阶段完成并写入 `working_stems`，最终母带不再对全混音重复拓宽 |
| **空间去拥挤** | `apollo_scripts/soundstage_reshape.py` | 由 `space_amount`（默认=`space_wet`）授权：仅作用于 `other` 轨 `200–700 Hz`，100 ms 帧对比全曲 P25 基准（+3 dB 起算、+12 dB 满证据、400 ms 保持、800 ms 缓释），最大衰减 ≤ `1.5×a dB`；串联于宽度生成之前 |
| **高频降噪** | `apollo_scripts/noise_profile.py`、`soundstage_reshape.py` | 两种模式：<br>① `other`（CLI 默认兼容）：仅 `other` 轨 ≥10 kHz 噪声地板（P15）衰减；<br>② `adaptive_all`（GUI 在 `denoise > 0` 时自动启用，CLI opt-in）：覆盖可用全分轨（默认 `8–20 kHz`，最大衰减 `6 dB × amount`，**人声轨衰减上限减半为 3 dB** 保留空气感），带瞬态/谐波置信度门控与混音级能量预算（不允许叠加后抬响混音），工作分轨按实际准许系数同步更新 |

分轨与人声共用 `noise_profile.compensate_high_loss`。在 6–8、8–12、12–16 kHz 内比较降噪前后帧功率，依据中频调性、局部噪声底与逐频点能量余量，仅在有信号证据时恢复损失。左右声道共用平滑增益，上限为 3 dB × amount，并受实测损失及采样峰值余量约束。分轨补偿先于混音降噪预算与工作分轨导出；人声以宽带压缩、去齿音后的波形为参照，位于去电噪之后、空气 EQ 之前。静音和稳态纯噪夹具的补偿增益为 0 dB，amount=0 精确旁路。五档与低频压缩交叉实测见 [进度基线](../../PROGRESS.md)。

### 2.4 可选六轨增强、人声调整与母带前卫生滤波

| 模块 | 权威文件 | 核心机制与关键指标 |
| --- | --- | --- |
| **可选分轨增强（guitar / synth）** | `apollo_scripts/stem_enhance.py` | 位于声场之后、人声之前；`synth = other + piano` 精确数学求和；每组 5 项硬限幅控制（`gain_db −6..6`、`mud_cut_db 0..6 @300Hz`、`presence_db 0..6 @3kHz`、`harsh_cut_db 0..6 @7kHz`、`width_db 0..6`），全零自动跳过；GUI 吉他旋钮（0–1）由 `panel_params.py` 联动映射为 gain/mud/presence/harsh |
| **人声调整** | `apollo_scripts/vocal_adjust.py` | ① **有界宽带压缩**（GUI 默认 `0.4`，阈值 P55、表观比 ~2.2:1、上限 `4.5×amount dB`、`15 ms / 150 ms`、立体声功率联动）；<br>② **分频去齿音**（P2-4，GUI 默认 `0.4`，`5–9.5 kHz` 相对 `300–3500 Hz` 参照比值门限 `−6 dB`，上限 `4 dB`，`2 ms / 40 ms`）；<br>③ **谐波保护去嘶声/电噪 `defizz`**（P2-5，GUI 随降噪推子线性映射到 `0..1`，`5–18 kHz` 2048 FFT 分块处理，基底上限 `5 dB` / 局部隆起 `4.5 dB` / 总上限 `9 dB` / Side 上限 `4 dB`）；<br>④ **11 kHz 空气高架**（仅遗留 Soren styled 路径默认镜像补偿 `+1.5 dB`，独立母带默认 `0 dB`）；<br>⑤ **立体声相对平衡注入**（相对原始录音人声/伴奏平衡目标 + `vocal_gain_db ∈ [-6, 6]`，按 `v·(g-1)` 同步注入 Mid 与 Side，避免声场收窄） |
| **母带前卫生滤波** | `apollo_scripts/premaster_hygiene.py` | 引擎无关，位于母带前：<br>① **素材自适应低切**（请求默认 `40 Hz` 为上限，等效 4 阶零相位 24 dB/oct 巴特沃斯高通，转角比 `0.8014` 保证请求点为真实 −3 dB 点）：按次声带/基频带能量比、100 ms 包络联动与静默段泄漏三档裁决（强音乐性 sub 自动跳过、音乐性下移至 `27.5 Hz`、弱联动 `35 Hz`、rumble/证据不足执行请求点）；<br>② **20 kHz 线性相位低通**（1025 抽头 Kaiser β=8.6 FIR，19.3 kHz 内 ≤0.05 dB、≥21 kHz 阻带 ≥60 dB，反射填充零时移对齐） |

---

<!-- starcode:section known-limits -->
## 3. 已知限制与待优化边界（基于实证记录）

以下限制均已在 [`docs/analysis/`](../analysis/) 与 [`docs/CLI.md`](../CLI.md) 中归档，Starcode 后续评估算法改进时须据此区分“设计取舍”与“缺陷”：

1. **分轨串音与模型残差**：`htdemucs_6s` 混合残差比四轨 `htdemucs` 大约 8–10 dB，且 `guitar` 轨可能混入合成器/弦乐内容；所有报告与 UI 文案严禁宣称“乐器绝对隔离”。
2. **低频局部适应性边界**：
   - 自动清晰度（285/800 Hz）基于全曲 Welch 统计施加固定静态 EQ，不针对短段/单音符动态变化。
   - Kick/Bass 侧链要求 `35–140 Hz` thump 与 `1–3 kHz` click 共现；对无高频 click 的软底鼓 / 808 属于保守防误触的“证据不足跳过”范围。
   - 饱和 180–500 Hz 低中频预算与 65 Hz Sub 低架标定均为工程标定/启发式结果，尚未完成系统性四类素材听感盲测。
3. **饱和与基音重建边界**：`bass_enhance.py` 的 4× 过采样饱和仅增强既有低频并产生可控奇/偶次谐波，不具备显式次谐波合成或缺失基音重建能力。
4. **高频降噪边界**：`adaptive_all` 为置信度门控稳态噪声抑制，对极短音频（`<0.75 s`）或纯静音自动跳过，且 STFT 窗存在必然频谱泄漏，不能保证完全消除强动态噪声或对乐音零影响。
5. **常驻工作器尚未接线生产管线**：`audio_worker.py`（`SB_WORKER=1`）目前仅完成基础设施与单测，实际生产管线（Lew / Demucs / DSP / 母带）仍全部走 `_run_stream`，尚待逐项接线并做应用内验证。
