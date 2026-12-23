<!-- starcode:context-document
{
  "schemaVersion": 1,
  "id": "mastering-engine",
  "title": "独立母带、多频段密度压缩、自动共振修复与统一限幅引擎规格与契约",
  "applicability": {
    "modules": ["mastering-engine", "mastering", "audio-metrics"],
    "paths": ["mastering/*.py", "audio_metrics.py", "tools/fetch_plugins.py", "packaging/third-party/mastering/*", "packaging/soren_core.py", "packaging/soren_original.py"]
  },
  "dependsOn": ["dsp-pipeline", "workspace"],
  "sections": [
    {
      "id": "routing-and-signal-chain",
      "title": "母带路由边界与独立引擎信号链",
      "global": true
    },
    {
      "id": "submodule-contracts",
      "title": "核心子模块规格与参数契约",
      "global": false
    },
    {
      "id": "low-density-hf-closure",
      "title": "专项排查结案：低频压缩对高频影响",
      "global": false
    },
    {
      "id": "sidecars-and-licenses",
      "title": "旁车报告、质量契约与第三方许可",
      "global": false
    }
  ]
}
-->

<!-- starcode:section routing-and-signal-chain -->
# 模块规格与契约：独立母带、多频段密度压缩、自动共振修复与统一限幅引擎（`mastering-engine`）

> 绑定模块：`mastering/*.py`、`audio_metrics.py`、`tools/fetch_plugins.py`、`packaging/third-party/mastering/`（及遗留兼容 `packaging/soren_core.py`、`packaging/soren_original.py`）
> 当前独立母带引擎版本：`ENGINE_VERSION = "shadowbuster-mastering-v13"`
> 上级入口：[`PROJECT.md`](../../PROJECT.md)｜分轨 DSP 契约：[`dsp-pipeline.md`](dsp-pipeline.md)

---

## 1. 母带路由边界与独立引擎架构

ShadowBuster 存在一条现代主力母带链路与一条待退场的兼容链路：

| 路径 | 触发条件 | 执行解释器 | 核心实现 |
| --- | --- | --- | --- |
| **独立母带（主力）** | `style_mode=off`（无风格）、`eq_only`（仅用户 EQ）、或任意有效 `--reference` 用户参考 | 打包态由 `_mastering_python()` **优先路由至内置 CPU 运行时**（含 `pedalboard 0.9.26`、`Matchering 2.0.6` 与 VST3；缺失时回退已解析 `PYTHON`），与可选 GPU 1.6.11 解耦 | `python -m mastering`（`mastering/pipeline.py`） |
| **Soren 风格母带（兼容遗留）** | 显式 `style_mode=styled` 且无用户参考 | 推理解释器 + `dev_runtime/Soren_src`（开发态）或 `runtime/Soren_src`（打包态） | `packaging/soren_core.py` / `soren_original.py`（只读复用外部模型/profile） |

### 1.1 独立母带内部严格信号链（`mastering/pipeline.py`）

输入契约：必须为有限值 `44100 Hz` 立体声音频（float64 内部运算），输入输出路径不得相同。

```text
[1] 自动共振修复（mastering/resonance.py · tame_resonances）
    独立于密度档位与范围，始终在参考/EQ/压缩之前执行一次
 ↓
[2] 可选用户参考音色匹配（mastering/matchering_adapter.py + reference_tone.py + guard.py）
    Matchering 2.0.6 仅提取 ±3 dB 有界共享 L/R 音色 FIR，不接管响度/声场
 ↓
[3] 全局用户 EQ（mastering/tone.py · apply_eq）
    独立于参考开关（Neutral / Warm / Bright / Fusion + 可选低通），参考回退时仍保留
 ↓
[4] 兼容声场入口（mastering/soundstage.py · widen）
    生产管线已将伴奏空间迁至分轨阶段，调用时传 wet=0 / width_db=0 透传，不再对全混音重复拓宽
 ↓
[5] 低频 Side 收束 Mono-Maker（mastering/soundstage.py · tighten_low_side）
    12 dB/oct 零相位 1 阶 Butterworth HPF（默认 90 Hz，amount=0.7），Mid 逐位无损
 ↓
[6] 多频段 / 全局密度压缩（mastering/density.py · densify）
    宿主 ZL Compressor 0.6.1 (Optical) + 段落相对阈值跟随 + 每段 RMS 自动增益补偿
 ↓
[7] 强鼓起音保护（mastering/drum_attack.py · detect_attacks / restore_attacks）
    启用密度压缩且存在对齐鼓分轨时，在 42–125 Hz 与 1.8–6.2 kHz 的 ~30 ms 窗口混回 15% 压缩差值
 ↓
[8] 预软削峰与限幅终段（mastering/loud.py · finalize_zl / finalizer.py · finalize）
    loud 档强制走调优 ZL Limiter 0.0.1（缺插件报错）；其余三档优先走 ZL Limiter、缺插件时可回退 finalizer.py
    均含 4× 过采样 C1 预软削峰 + 10s 局部 GR 过载预算（ZL 路径同时启用原曲段落动态保护）
 ↓
[8a] 抑制金属声（mastering/deshimmer.py），独立母带默认 mix6，--deshimmer off 恢复旧链
    默认输出可能变化。声场面板关闭时暂停，降噪推子不参与。质量报告记录实际模式，开关分别缓存。
    stage_soren 解析默认值。底层 stage_mastering 适配器保留旧调用的 off 语义，明确传给子进程。
    限幅后全混联动削峰 → 4× 真峰复测，超限才回调。参考匹配和回退对照走同一处理。
    固定 1024 个步长分块，左右各留 16 个步长的上下文，切掉重叠边界。
 ↓
[9] 输出量化与校验（mastering/finalizer.py · write_output + loud.written_true_peak）
    44.1 kHz / 立体声 / PCM24 + TPDF Dither → loud 档强制 192 kHz FFmpeg 回读真峰校验；其余三档走内部 4× 真峰校验 + .mastering.json 旁车
```

> **参考后置保护回退（Post-Limiter Final Guard）**：若启用了用户参考（`accepted_strength > 0`），终段完成后会使用同一组 EQ / 低频 Side / 密度 / 限幅流程构建无参考基线 `baseline`，以 `guard.violations(baseline, result)` 校验最终成品；任一指标越界时完整回退到 `baseline`，并在旁车记录 `status="fallback", reason="final_output_budget"`。

---

<!-- starcode:section submodule-contracts -->
## 2. 核心子模块规格与参数契约

### 2.1 自动共振修复（`mastering/resonance.py`，v13）

| 参数 / 机制 | 规格值 | 说明 |
| --- | --- | --- |
| 检测频段（`RESONANCE_BANDS`） | `low_mid_mud`: `200–600 Hz`（中值窗 17 bins）<br>`upper_mid_glare`: `2000–5500 Hz`（中值窗 35 bins） | 仅针对浑浊窄峰与高频刺耳窄峰 |
| 分析窗口与分块 | STFT `FFT=4096, HOP=1024`；8 s 分块 + 1 s 上下文 | 立体声平均功率检测，左右共享同一动态削减 |
| 触发门限与防误杀 | 相对局部谱包络突出度 **> 9.0 dB**；`EVIDENCE_SECONDS = 0.8 s` 窗内占有率 > 0.60（允许 ±1 bin 频率漂移）；**`_exclude_harmonics()` 泛音族保护**（1–8 次谐波与二元乐音伙伴检测，过滤正常乐音与短起音） | 孤立旋律音、60 ms 反复起音、含谐波乐音均逐样本通过 |
| 衰减上限与控制 | 硬件上限 `MAX_ATTENUATION_DB = 2.5 dB`；默认 `resonance_amount = 0.6` → **默认最大削减 1.5 dB**；CLI `--resonance-amount 0..1`（`0` 逐样本恒等关闭） | 报告 `resonance.bands.<name>` 记录 `max_attenuation_db` 与 `peak_hz` |

### 2.2 多频段 / 全局密度压缩（`mastering/density.py`）

- **托管引擎**：`pedalboard 0.9.26` 加载 `ZL Compressor 0.6.1`（VST3，`Optical` 模式、硬拐点 `knee=0`、立体声联动 `Left Right Max 100%`、零延迟、逐位可复现）。
- **档位与偏移**：`off`（跳过）、`light`（阈值偏移 `+3.0 dB`，默认）、`standard`（阈值偏移 `0.0 dB`）。
- **压缩范围（`--density-scope`）**：
  - `global`：单台宽带压缩器（`threshold=-22 dB, ratio=2.0, attack=15 ms, release=100 ms`）。
  - 分频组合（`low` / `mid` / `high` 自由逗号组合，内部归一化排序 `low,mid,high`；`none` 等同跳过）：
    - 分频器：二阶 Butterworth `sosfiltfilt` 零相位低通逐级互补相减，分频点 **`120 / 2000 / 10000 Hz`**（四段之和逐样本恒等于输入）。
    - 分段映射与基准参数（按 `REFERENCE_LUFS = -8.68` 对齐输入响度）：

| 内部段名 | 对应 Scope 组 | 频段范围 | 基准阈值 (dB) | 压缩比 | Attack (ms) | Release (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `low` | `low` | `< 120 Hz` | −22.0 | 2.3:1 | 2.0 | 100.0 |
| `low_mid` | `mid` | `120 Hz – 2 kHz` | −22.0 | 2.6:1 | 3.0 | 100.0 |
| `high_mid` | `high` | `2 kHz – 10 kHz` | −22.0 | 2.6:1 | 2.5 | 100.0 |
| `high` | `high` | `> 10 kHz` | −30.0 | 3.0:1 | 3.0 | 100.0 |

- **段落相对阈值跟随（`BLOCK = 2048`）**：每 2048 样本块按该段 `3.0 s` 局部电平与全曲电平之差动态偏移阈值（限幅 `−12..+6 dB`），使主歌与副歌保持相对动态起伏而不被压平。
- **每段 RMS 自动增益补偿（v1.6.17 新增）**：每个启用压缩的频段按 `makeup_db = min(12.0, 10*log10(p_in / p_out))` 做等 RMS 补偿并写入 `density.bands.<name>.makeup_gain_db`，确保局部频段压缩只收紧该段动态、不造成未选中频段相对抬升。

### 2.3 限幅引擎路由与四档响度预算（`mastering/loud.py` & `finalizer.py`）

v1.6.17（`v11`）起，四档响度按以下明确条件路由至 `finalize_zl()`（`mastering/pipeline.py:53`）：
- **`loud` 档**：**强制使用 `ZL Limiter 0.0.1`**（缺插件或 `pedalboard` 时直接报错），写后由 FFmpeg 在 **192 kHz** 下回读验证真峰值上限（≤ −0.5 dBTP）。
- **`soft / dynamic / normal` 三档**：当 `zl_limiter_available()` 为真时走调优 `ZL Limiter 0.0.1`（与 `loud` 共享 4× C1 预软削峰与原曲段落动态保护），缺插件时可回退自研 `finalizer.py` 4× 双时间尺度限制器；PCM24 写后真峰值走内部 4× 过采样测量校验（≤ −1.0 dBTP），不触发 FFmpeg 192 kHz 回读。

| 响度档 | 目标 LUFS | 真峰上限 (dBTP) | Lookahead / Atk / Rec / Rel (ms) | 默认软削峰 (dB) | 柔和段前/后折让 (dB) | 全曲 GR 预算 P50 / P95 / Peak (dB) | 10s 局部 GR 预算 P50 / P95 (dB) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `soft` | −12.30 | −1.0 | 6 / 25 / 120 / 250 | 1.2 | 0.6 / 0.0 | 1.2 / 3.5 / 8.0 | 2.2 / 5.0 |
| `dynamic` | −11.14 | −1.0 | 6 / 25 / 120 / 250 | 1.2 | 0.8 / 0.0 | 1.5 / 4.5 / 9.5 | 2.8 / 6.0 |
| `normal` | −9.20 | −1.0 | 6 / 25 / 120 / 250 | 1.2 | 1.2 / 0.25 | 2.2 / 5.5 / 11.0 | 3.5 / 7.0 |
| `loud` | −8.0..−6.0（低端 −7.94 收敛） | **−0.5** | 8 / 20 / 150 / 250 | 1.5 | 2.0 / 0.5 | 3.0 / 6.5 / 11.5 | 4.5 / 8.2 |

> 当素材动态过大导致在有界预算内无法触及目标响度时，引擎停止推高驱动并如实在 `.mastering.json` 记录 `target_status = "below_target"` 与停止原因，**绝不以持续平顶硬削波强行达标**。PCM24 落盘后，`loud` 档（含 `target_lufs_range`）强制由 FFmpeg 在 **192 kHz** 下回读校验真峰值上限（超限时自动补微调重落盘）；其余三档采用内部 4× 过采样测量校验真峰值上限。

### 2.4 用户参考音色保护契约（`mastering/guard.py`）

- `POLICY_VERSION = "reference-guard-v1"`：Matchering 2.0.6 候选输出经 Welch 功率谱投影为平滑、±3 dB 封顶、参考有效带宽外渐隐的 **2049 抽头零相位共享 L/R FIR**，丢弃候选自身相位、M/S 增益与响度。
- 保护门禁（`violations()`）：禁止 `side_mid` 非预期收窄 `> 0.5 dB`、禁止输入非负相关被推成负相关、禁止 `crest_factor_db` 损失 `> 1.0 dB`、禁止活跃频段相对能量偏移 `> 3.5 dB`；越界时按 `strength / 2 / 4 / 8` 折半退让直至通过或回退。

---

<!-- starcode:section low-density-hf-closure -->
## 3. 专项排查结案：低频压缩对高频影响的根因与现状

> 证据档案：[`docs/analysis/density_compression_20261104.md`](../analysis/density_compression_20261104.md)｜[`release-notes-1.6.17.md`](../../packaging/release-audit/release-notes-1.6.17.md)｜[`release-notes-1.6.18.md`](../../packaging/release-audit/release-notes-1.6.18.md)

用户在实际使用“分频密度压缩仅选低频（`--density-scope low`）”时曾反馈**高频听感发生变化**。排查共定位并彻底修复了两层独立根因：

| 阶段 | 定位到的根因 | 修复方案与引擎版本 | 验证数据（实测证据） | 状态 |
| --- | --- | --- | --- | --- |
| **根因 1：频段电平下陷引发相对音色倾斜** | v1.6.16 初版分频压缩未做每段自动增益补偿；仅压缩 `low` 导致 `<120 Hz` 能量下降，经后续母带响度匹配整体推高后，未选中的中高频相对抬升 | **v1.6.17（`shadowbuster-mastering-v11`）**：在 `mastering/density.py` 为每个启用压缩的频段增加 `sqrt(p_in / p_out)` RMS 等响度自动补偿（`makeup_gain_db` 上限 12 dB） | 新增单测 `tests/test_mastering_density.py` 验证仅低频压缩前后频段平衡守恒 | **已闭合** |
| **根因 2：共振抑制与密度档位耦合导致误削 2–5.5 kHz** | v1.6.16 的动态共振抑制随密度档位联动激活；即使只勾选 `low` 压缩，`upper_mid_glare (2–5.5 kHz)` 共振抑制仍运行，实测《绯红王座》V6_6 v4 全曲 2–5.5 kHz 平均下降 **0.49 dB** | ① 过渡方案 `v12`：按 scope 绑定共振频段，验证 `low`-only 旁路共振后压缩器前后 2–5.5 kHz / 8–16 kHz 偏差 `< 0.001 dB`；<br>② **最终架构方案 v1.6.18（`shadowbuster-mastering-v13`）**：将自动共振修复彻底解耦于密度压缩，移至独立母带最前端，补齐 9 dB 突出度 + 0.8 s 持续性 + 泛音族保护（默认 0.6 / 上限 1.5 dB） | **两组独立 A/B 验证（《绯红王座》V6_6 v4，详见 `density_compression_20261104.md`）**：<br>① **全曲密度对照（4:02.2 / 10,681,020 帧，`density=off` vs `standard, scope=low`）**：共振修复输出**逐样本完全一致**（200–600 Hz 最大削减 1.363 dB @ ~345 Hz；2–5.5 kHz 削减 `0.000 dB`）；低频压缩 P95 GR = 7.97 dB 时，该曲压缩器输入与输出之间 2–5.5 kHz 和 8–16 kHz 平均电平差均 **`< 0.001 dB`**；最终 PCM24 对齐综合响度后，三频段（35–120 Hz / 2–5.5 kHz / 8–16 kHz）差异为 `+0.23 / -0.08 / -0.10 dB`。<br>② **12 秒片段共振开关对照（3:48–4:00，`experiments/results/auto_resonance_20261202/`，固定「标准、仅低」，对比关闭 vs 开启自动共振修复，回读均 −14.00 LUFS）**：人声活跃窗 2–5.5 kHz 合计电平差约 `0.002 dB`；鼓分轨 10 个最强高频起音 20 ms 窗 6–16 kHz 电平差均 `< 0.002 dB` | **已闭合** |

**当前明确结论**：在该曲实测与回归测试中，低频密度压缩本身已与自动共振修复彻底解耦，压缩器输入/输出之间 2–5.5 kHz 与 8–16 kHz 两个高频段平均变化均 `< 0.001 dB`；全曲最终 PCM24 等响对比中的 `+0.23 / -0.08 / -0.10 dB` 差异反映包含下游处理在内的整条母带链综合输出（尚未做下游各子级单独隔离归因），而 12 秒片段 A/B 单独验证了自动共振修复开关对活跃人声 2–5.5 kHz（约 `0.002 dB`）与强鼓高频起音 6–16 kHz（`< 0.002 dB`）的极低扰动。

---

<!-- starcode:section sidecars-and-licenses -->
## 4. 旁车报告、质量契约与第三方许可

1. **旁车输出契约**：
   - `<out>.mastering.json`：原样保留母带引擎统计（含目标/实测 LUFS、真峰、`target_status`、`resonance`、`density`、`drum_attack`、`low_side`、`soft_clip`、限幅 GR 统计与 `reference`），随成品一并进缓存；若本次运行旁路母带，自动删除同名过期旁车。
   - `<out>.quality.json`（`audio_metrics.py`，Schema v1）：记录输入/输出完整指标（BS.1770 集成/短时响度与 LRA、4× 真峰、1/3 倍频程响应、低/中/高三频段声场 S/M、各阶段 `stages.*` 诊断与 `constraints` 汇总）。源码开发态可在当前进程直接加载 SciPy 生成；冻结外壳不含 SciPy，由 `_write_pipeline_quality_report()` 委托已解析的 `PYTHON`（含 Manager 注入路径）子进程生成。
2. **第三方母带依赖与开源许可合规**：
   - `ZL Compressor 0.6.1`（AGPL-3.0）、`ZL Limiter 0.0.1`（AGPL-3.0）：二进制不入 Git，由 `python tools/fetch_plugins.py` 按固定 URL + SHA-256 下载并 `msiexec /a` 解包至 `plugins/`，打包时复制为 `runtime/plugins/`。
   - `pedalboard 0.9.26`（GPL-3.0）、`Matchering 2.0.6`（GPL-3.0）。
   - 安装包必须同步携带 `packaging/third-party/mastering/`（`AGPL-3.0.md`、`GPL-3.0.txt`、`README.md` 上游源码链接）至 `{app}\licenses\mastering`。
3. **已知待规划项**：遗留无参考 `styled` 路径仍保留 `Soren_src`（~1 GB 模型 + `sklearn/joblib/cryptography` 依赖），退场决策与运行时瘦身已列入 [`PROGRESS.md`](../../PROGRESS.md) P1。
