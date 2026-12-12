# ShadowBuster — 当前真实进度与验证基线（Starcode 接管账本）

> 最近发布验证：2026-12-09｜上次全仓盘点：2026-12-07｜盘点依据：Git 提交历史（至 `2ba93e7` / `v1.6.19`）、权威源码、`packaging/release-audit/` 验收记录与 `docs/analysis/` 实证文档。本文档不包含任何未实测的乐观宣称，供 **Starcode** 接入后直接无缝接管。

## 2026-12-12 自适应高频降噪算法深度修复（v1.6.24）

针对 Suno/AI 音乐实曲高频底噪与伴随式扩散静噪（`10–20 kHz`）降噪失效问题完成四项修复并更新引擎缓存版本至 `dsp-v14-20261212`：`apollo_scripts/noise_profile.py` 在 `constrain_noise_delta` 中将全局单峰值样本否决改为声道联动 `~2 ms` 平滑局部峰值保护（消除约半数真实分轨/混音被 `admitted_delta_gain=0` 误杀的问题）；`_spectral_mask` 引入下尾平坦度 `p10/p25` 与局部中位基底 `p50` 估计（静音门限放宽至 `1e-16`），将相关性包络收窄至 `300–6000 Hz` 避免低频底鼓串扰，并新增针对 `15–20 kHz` 相对 `9–11 kHz` / `4–8 kHz` 异常上翘的 AI 扩散噪棚定向识别；`tests/test_noise_profile.py` 补齐 3 项回归测试，全仓 886 项 pytest 全绿。

## 2026-12-11 母带削波过载与高频嘶声四项算法修复（v1.6.23）

修复实曲听测发现的高频嘶声、副歌毛刺与超低频破音：`mastering/loud.py` 调整 ZL Limiter 为 `lookahead=10 ms / recovery=300 ms / attack=20 ms / release=400 ms`，下调默认 `soft_clip_db`（`loud=0.8`、其余 `0.6`），收紧全曲与 10 秒窗口 GR 预算并新增软削波比例上限（全曲 / 10 秒窗口）；`mastering/density.py` 低频带改为 `15 ms / 150 ms` 并增加 260 Hz 零相位 4 阶低通消除高次谐波泄漏；`apollo_scripts/ambience_width.py` 为全通扩散（5.5–9.5 kHz）和 Side 增益（8–15 kHz）加入余弦高频滚降；`apollo_scripts/noise_profile.py` 改用 `p15/p50` 底噪持久度与近底噪帧加权底噪谱估计并增加中频相关性门控。

## 2026-12-11 伴奏声场与单声道兼容验证

默认声场扩展覆盖五条伴奏轨，保留独立人声和低频定位。正式链以原混音 Side 检查抵消并执行分频能量预算，草稿在 AudioWorklet 内作短时近似。宽度改动更新了 DSP 缓存版本。

《入梦渡海》2:17–2:29 重复乐段，六轨只分离一次。固定空间湿度 70%、低频收紧 90 Hz / 70%，仅切换宽度 0%、70%、100%。声场阶段加固定低频收紧后，240 Hz–20 kHz 的 Side/Mid 分别为 −3.66、−3.26、−2.96 dB。三档人声分轨逐字节一致；20–120 Hz Side 变化小于 0.00003 dB，折叠单声道的最大采样差低于 3×10⁻⁸。相同乐段的草稿 Side/Mid 分别为 −3.53、−3.09、−2.60 dB。试听文件单独匹配到 −20 LUFS，测量取匹配前的输出。

## 2026-12-09 实时预览缓存提速（工作区验证）

草稿使用原曲六轨，省去 Lew 重建及对重建音频的第二次分轨。超过 45 秒的歌曲优先准备播放位置或循环起点附近的 16 秒窗口，然后后台准备整曲。正式导出仍使用用户选择的重建设置。

RTX 5060 Ti、44.1 kHz、无参考曲，同一段 18 秒音乐重复三次组成 54 秒输入。曲首冷缓存从请求到就绪由 45.062 秒降至 9.937 秒，热缓存由 1.675 秒降至 1.485 秒。另用独立冷缓存从 32.6 秒开始，7.170 秒准备好 30–46 秒窗口，7.182 秒取得首块 PCM，14.626 秒完成整曲。这些是单次后端计时，未计入声卡输出延迟。

## 2026-12-08 桌面 UI 工作台交互精磨与 KFL 2.0.0 验收

基于既定暗黑哥特硬件机架体系（KFL Inherit 路径），对桌面工作台 `ui/index.html`、`ui/style.css`、`ui/app.js` 开展全状态真实浏览器走查、逐像素核验与宿主 **KFL 2.0.0** 四探针过检（未触碰任何后端 Python DSP 算法文件）：

- [x] **视觉精度与布局修复**：修复 `#preset-card` 标签「预设」与 1 号预设槽重叠；新增 `.btn[hidden] { display: none !important; }` 修复设置弹窗「打开页面」隐藏按钮泄漏；补齐错误弹窗 `#err-copy`（`.btn-ghost`）与循环区间弹窗提交键（`.btn-primary`）暗黑主题样式并恢复 `<dialog>` 居中（`margin: auto`）；收紧报告中频声场标题为 `250–4k Hz` 并增高 `.rp-fan-hd` / `.mt-scope-hd` 行高至 `1.35` 消除数字与汉字裁切；加宽 `.pipeline` 水平内边距避让四角螺丝；将 `#player` 移至 `#content` 滚动容器上方并放大 `.settings-body` 视口高度余量，彻底消除 `840×600` 最小窗口粘性遮挡与底部行裁切。
- [x] **交互与状态同步修复**：修复 `saveValue` 写入 `actual_units` 时误写 `version: 1` 导致重启后 `space_width` 反复被除以 12 的持久化缺陷；修复 `bindFader` 键盘步进浮点漂移（改用 `snapToStep`）；补齐拖放输出目录（`window.__sbDropAt`）刷新预览版本与报告；统一 `Escape` 分层关闭优先级（错误弹窗 → 设置弹窗 → 帮助浮层 → 视图返回）与弹窗进出焦点管理，并在输入框/弹窗打开时阻止全局空格键误触发播放；将「吉他」说明从低频面板迁回所属的 `01 高频` 帮助。
- [x] **KFL 2.0.0 合规与自动化验证**：队列条目移除键（`.fi-x`）改为 `:hover` / `:focus-within` 0px 偏移浮现（含 `@media (pointer: coarse)` 兜底），9 槽硬件预设垫以 `data-kfl-action-exempt` 诚实登记；`.fader-cap` 与 `.gpu-progress` 归零圆角达成 `--geometry square` 零 `RAD-4` 违规；在保持 `:root :focus-visible { outline: none; }` 零外框契约下补充克制的边框/文字/键面色焦点提示（`INT-2`/`INT-3`）；静态资源版本递增至 `style.css?v=102`、`app.js?v=101`。
- [x] **多维验证结果**：宿主 KFL 2.0.0 `audit.mjs` 清单 14/14 状态（`1000×860` 与 `840×600`、深/浅主题、初始与交互态）`exitCode=0`；全状态真实桥接走查 10/10 状态 `oo=0 / ah=0 / sf=0 / fc=0` 且零控制台错误；真实 PySide6 + QtWebEngine 6.11.2 `--gui-smoke-test` 通过；`node --check`、5 套 CJS 契约脚本与 95 项 UI pytest（含新增 [`tests/test_ui_kfl_polish.py`](tests/test_ui_kfl_polish.py)）全绿；10 张 2× DPR 实拍验收图已归档于 [`docs/review-shots/r-overnight-ui/`](docs/review-shots/r-overnight-ui/)。

## 2026-12-08 降噪后高频响度补偿

分轨自适应降噪及旧版 other 降噪在输出工作分轨前补偿。人声依次经过宽带压缩、去齿音、去电噪及其补偿，再进入空气 EQ。两个位置各自使用紧邻降噪器的输入和输出。共享的立体声增益按频带损失、局部噪声底及中频乐音证据估计，再逐频点限制在实际损失内。增益上限为 3 dB × 降噪强度，另受采样峰值余量约束。0% 精确旁路。

- [x] 核对原始调用顺序与下游母带入口，保留分轨降噪、混音预算与工作分轨同步。
- [x] 验证静音、纯电噪、已知 2 dB 损失、满幅余量、去齿音参照及低频压缩组合。
- [x] Windows 全套 pytest：849 passed, 1 skipped, 1 warning, 29 subtests passed。1 个跳过项缺历史实验音频。先前全套运行出现缓存复用断言间歇失败。跟踪捕获 Windows 发布暂存缓存目录时返回 WinError 5，现仅在该错误下最多重试四次，累计等待上限 375 ms。两项缓存回归覆盖恢复命中及持续拒绝时的清理。定向回归见 [降噪补偿测试](tests/test_post_denoise_compensation.py)。

**同输入改前 → 改后。** 使用固定种子 215 的 3 秒、44.1 kHz 立体声合成夹具，含调制人声谐波、气声、稳态底噪和 10.12 kHz 电噪线，活跃窗另叠 75 Hz 低音。取工作区改动前保存的旧实现与当前实现在相同输入上运行：分轨自适应降噪、工作人声、人声压缩和去齿音各 40%、对应强度的去电噪，再交叉运行 ZL 低频压缩。旧实现保留原先先去电噪的顺序。仓内《绯红王座》A/B 为已母带的试听片段，本表使用合成输入。

活跃段按夹具包络 > 0.65 选取，四个频带均为六阶双向 Butterworth 滤波后的 RMS 电平（dBFS）。噪声抑制量为 0.12–0.50 秒纯噪窗内输入减输出的 6–16 kHz 电平（dB，越大表示抑制越多）。0% 一行包含独立启用的去齿音。峰值为限幅前双声道最大采样峰值（dBFS），各版本使用相同输入增益。

| 强度 | 低频压缩 | 2–5.5 kHz | 6–8 kHz | 8–12 kHz | 12–16 kHz | 噪声抑制 | 峰值 |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0% | 关 | -30.812 → -30.812 | -31.800 → -31.800 | -27.543 → -27.543 | -27.867 → -27.867 | 0.469 → 0.469 | -2.731 → -2.731 |
| 0% | 标准仅低 | -30.812 → -30.812 | -31.800 → -31.800 | -27.543 → -27.543 | -27.867 → -27.867 | 0.469 → 0.469 | -2.837 → -2.837 |
| 20% | 关 | -30.826 → -30.826 | -32.524 → -31.971 | -28.491 → -27.983 | -28.878 → -28.350 | 0.797 → 0.823 | -2.890 → -2.814 |
| 20% | 标准仅低 | -30.826 → -30.826 | -32.524 → -31.971 | -28.491 → -27.983 | -28.878 → -28.350 | 0.797 → 0.823 | -2.998 → -2.920 |
| 40% | 关 | -30.838 → -30.839 | -33.248 → -32.139 | -29.435 → -28.417 | -29.884 → -28.827 | 1.078 → 1.122 | -3.035 → -2.892 |
| 40% | 标准仅低 | -30.838 → -30.838 | -33.248 → -32.139 | -29.435 → -28.417 | -29.884 → -28.827 | 1.078 → 1.122 | -3.135 → -3.000 |
| 70% | 关 | -30.854 → -30.855 | -34.333 → -32.386 | -30.841 → -29.059 | -31.384 → -29.535 | 1.424 → 1.482 | -3.228 → -3.001 |
| 70% | 标准仅低 | -30.854 → -30.855 | -34.333 → -32.386 | -30.841 → -29.059 | -31.384 → -29.535 | 1.424 → 1.482 | -3.330 → -3.111 |
| 100% | 关 | -30.868 → -30.868 | -35.413 → -32.629 | -32.234 → -29.689 | -32.871 → -30.233 | 1.693 → 1.755 | -3.395 → -3.102 |
| 100% | 标准仅低 | -30.867 → -30.868 | -35.413 → -32.628 | -32.234 → -29.689 | -32.871 → -30.233 | 1.693 → 1.755 | -3.511 → -3.212 |

## 1. 当前状态快照

| 维度 | 当前真实状态 | 证据来源 |
| --- | --- | --- |
| 发布基线 | `main` · `v1.6.20` | `git show v1.6.20` |
| 最新正式版本 | **v1.6.20**，Windows x64 | [发布验收](packaging/release-audit/release-notes-1.6.20.md) |
| 核心引擎版本 | `DSP_ENGINE_VERSION = dsp-v11-20261208`；`mastering.ENGINE_VERSION = shadowbuster-mastering-v13`；`GPU_ENV_VERSION = 1.6.11` | [`studio_backend.py`](studio_backend.py) / [`mastering/__init__.py`](mastering/__init__.py) |
| 发布回归基线 | 855 passed, 1 skipped, 1 warning, 29 subtests passed | [发布验收](packaging/release-audit/release-notes-1.6.20.md) |
| 最新 Windows 安装包校验 | `ShadowBuster-Setup-1.6.20.exe`（885,575,853 B），SHA-256 `9b0d03272a3be9105a99b6dbfce71e094496e7724013b8b55180e8917ddcb050` | [发布验收](packaging/release-audit/release-notes-1.6.20.md) |
| 关键排查专项现状 | **低频压缩对高频影响问题已定位并完成架构级闭合**（v1.6.17 补齐每段 RMS 自动补偿 + v1.6.18 将自动共振修复彻底解耦于密度压缩） | [`docs/analysis/density_compression_20261104.md`](docs/analysis/density_compression_20261104.md) / [`docs/modules/mastering-engine.md`](docs/modules/mastering-engine.md) |
| 活跃未合并远端分支 | `origin/feat/shadow-manager`（`b772860` / `304f28d`，含 `packaging/package_manager.ps1` 与 `scripts/release.ps1`，分叉自 `v1.6.17`，**尚未合入 `main`**） | `git log origin/feat/shadow-manager` |

---

## 2. 已完成里程碑与版本演进（v1.6.10 → v1.6.19）

| 版本 | 提交 | 核心交付与实证要点 | 状态 |
| --- | --- | --- | --- |
| **v1.6.10** | `6773883` / `c635387` / `398e314` / `238bf72` / `488f01a` | 建立独立母带 `mastering/`（无风格 / EQ / Matchering 2.0.6 音色参考）、母带前卫生滤波、两轮听音标定低频默认（`2 / 3 / 0.4 / 0.2`）、统一试听播放器 v2（AudioWorklet + 分段优先草稿）、9 槽预设垫与 DSP 审计 P0+P1 批改（含局部限幅预算与 numba 包络 JIT） | 已完成并发布 |
| **v1.6.11** | `f3aff64` / `6362164` | 修复六类 DSP/测量质量问题（持续限幅、人声分析基底、4× 重采样暗化高频、跨阶段工作分轨、K 加权/LRA 偏差）；GPU 环境升级至 **1.6.11**（补齐 Matchering/resampy）；两首真实长曲全链路交叉复核通过 | 已完成并发布 |
| **v1.6.12** | `aa4c30c` | 修复 Windows 打包误收 Poppler `icuuc.dll` 导致 QtCore 启动崩溃；固化 `ShadowBuster.spec` PATH 白名单、安装器旧 DLL 清理与 `packaging/verify_gui.ps1` 真实冻结 GUI 冒烟门禁 | 已完成并发布 |
| **v1.6.13** | [`release-notes-1.6.13.md`](packaging/release-audit/release-notes-1.6.13.md) | 报告页交互与排版清理（仅前端）：移除顶部信息行 `#rp-head` 与四张摘要 KPI 卡 `#rp-summary`、固定频率响应 20 Hz–20 kHz 视野、频谱切换仅保留淡入淡出、播放器到首卡间距收至 12px；修正 `verify_gui.ps1` 退出码判定；761 passed | 已完成并发布 |
| **v1.6.14** | `edb277a` / `950f893` / `1f97251` | 集成 `ZL Compressor 0.6.1` Optical 多频段密度压缩（`pedalboard 0.9.26` 装入内置 CPU 运行时，`_mastering_python()` 优先调用，不重打 GPU 包）；低频饱和小信号单位增益归一；仅窄中置伴奏（`other/guitar/piano`）全通去相关空间生成；统一面板失效态 `.is-disabled` + `inert` | 已完成并本地原位升级验收 |
| **v1.6.15** | `7e2e1e2` / `7834415` | 声场引入 `dsp-v10` 局部 Side 相位抵消保护；独立母带「响亮」档切换为 `ZL Limiter 0.0.1`（C+：−8..−6 LUFS、−0.5 dBTP、段落动态保护、强鼓起音 15% 混回保护）；全量 810 passed | 已完成并发布 |
| **v1.6.16** | `5166556` | 新增**实时 DAW 仪表视图**（Mid/Side/Peak RTA、BS.1770 响度峰值、三频段实时极坐标声场图、20s 连续走势）；密度卡片原位翻转切换压缩范围（`global` / `low,mid,high` 自由组合）；P2 级升级（动态共振抑制初版、非对称 2 次偶次低频饱和、90 Hz 低频 Side Mono-Maker、限幅前 C1 软削峰、人声 5–9.5 kHz 去齿音与 ≥5 kHz 去嘶声、参考音频一键清除与报告量化明细条）；全量 829 passed | 已完成并发布 |
| **v1.6.17** | `a920b42` | 独立母带全部四档响度统一至调优版 `ZL Limiter 0.0.1`（`shadowbuster-mastering-v11`，解决非响亮档大动态曲目提前截停与响亮档低频谐波失真/硬削波）；**分频密度压缩新增每段 RMS 自动增益补偿**（上限 12 dB，修复局部频段压缩导致的音色倾斜） | 已完成并发布 |
| **v1.6.18** | `d28b52a` / `4292649` | 仓库自包含改造（开发态默认路径收敛到仓库根目录）；独立母带升级至 **`shadowbuster-mastering-v13`**：将自动共振修复彻底解耦于密度压缩，移至独立母带入口，加入 9 dB 突出度 + 0.8 s 持续性 + 泛音保护（默认 0.6 / 上限 1.5 dB，`--resonance-amount` 可控），**彻底消除低频压缩误触发高频共振削减**；全量 838 passed | 已完成并原位升级验收 |
| **v1.6.19** | `ff5a85b` / `e3e5437` / `67344d2` / `2ba93e7` | 补齐 Shadow Manager 运行时互操作与 Agent 本地集成：优先使用 `SHADOW_RUNTIME_FFMPEG` 与 `SHADOW_RUNTIME_GPU_PYTHON`（配 `apollo_scripts/demucs_shared.py`）；抽取共享 `panel_params.py` 与 SQLite 9 槽 `panel_presets.py`；新增 `--cli preset` / `--cli cache` / `--cli inspect` / `--cli draft` 与 `--preset-slot`；全量 838 passed | 已完成并发布 |

---

## 3. 当前已验证基线明细

### 3.1 自动化测试与冻结态门禁（v1.6.19 实测）

- **全量测试套件**：83 个 `tests/test_*.py` + 6 个 `tests/*.cjs`，v1.6.19 发布归档汇总基线为 **838 passed, 1 skipped, 29 subtests passed**（首轮全量 836 passed + 修复 2 条随 `panel_params.py` 拆分调整的源码断言后定向复跑 15/15 全绿；1 skipped 为缺少历史私有实验音频文件的对比用例）。
- **冻结外壳 GUI 门禁（`packaging/verify_gui.ps1`）**：`ShadowBuster.exe --gui-smoke-test` 验证 Qt 6.11.2、QtWebEngine 渲染、QWebChannel 桥接与版本号 `1.6.19`。
- **冻结外壳 Agent CLI 实测（v1.6.19）**：`--version`、`--cli --help`、`--cli preset`（SQLite 读写删）、`--cli cache`（`info / capacity / clear`）、`--cli inspect`（真实 WAV 响度与 4× 真峰值，自动委托内置音频运行时执行 SciPy）、`--cli draft --help` 均已验证通过。
- **内置运行时与 VST3 探针**：torch `2.7.1+cpu`、四轨/六轨离线 Demucs 权重、`apollo_scripts/demucs_shared.py`、`ZL Compressor 0.6.1`、`ZL Limiter 0.0.1` 实际渲染探针与 1,012 项关键文件 SHA-256 清单全部通过。

### 3.2 关键 DSP / 母带实测证据（已归档）

- **低频压缩对高频零意外串扰（`v13`，2026-12-02，两组独立 A/B）**：
  - 全曲密度对照（《绯红王座》V6_6 v4 全曲 4:02.2 / 10,681,020 帧，对比 `density=off` 与 `density=standard, scope=low`）：自动共振修复输出逐样本完全一致（200–600 Hz 最大削减 1.363 dB @ ~345 Hz；2–5.5 kHz 全曲削减为 0）；低频压缩 P95 减益 7.97 dB 时，该曲压缩器输入/输出之间 2–5.5 kHz 与 8–16 kHz 平均电平差均 `< 0.001 dB`；最终 PCM24 对齐综合响度后，三频段（35–120 Hz / 2–5.5 kHz / 8–16 kHz）差异为 `+0.23 / -0.08 / -0.10 dB`。
  - 12 秒共振开关对照（3:48–4:00，`experiments/results/auto_resonance_20261202/`，固定「标准、仅低」，对比共振修复关闭 vs 开启，回读响度均 −14.00 LUFS）：活跃人声窗 2–5.5 kHz 合计电平差约 `0.002 dB`；鼓分轨 10 个最强高频起音处 20 ms 窗 6–16 kHz 电平差均 `< 0.002 dB`。
- **ZL Limiter 降失真与防过载（`v11`，v1.6.17）**：调优 `lookahead 6–8 ms / attack 20–25 ms / recovery 120–150 ms / release 250 ms` + 4× C1 预软削峰，合成探针 100 Hz THD 较插件默认参数下降 17–23 dB，天花板硬削波拐点减少 5–7×；`loud` 档强制使用 ZL Limiter 并由 FFmpeg 192 kHz 写后回读校验真峰值（≤ −0.5 dBTP），`soft / dynamic / normal` 优先走 ZL Limiter、缺插件可回退 `finalizer.py` 且 PCM24 真峰值由内部 4× 测量校验（≤ −1.0 dBTP）。
- **人声/伴奏与跨阶段工作分轨（`dsp-v10`，v1.6.11–v1.6.15）**：人声阶段重构误差由 ~0.05 降至 `~1e-16`；窄中置伴奏空间生成与局部相位保护经 `tests/test_accompaniment_width.py` 与等响实听验证。

---

## 4. 已知问题、技术债务与未闭环项

以下严格基于代码与文档证据列出当前尚未闭环的问题，**均不得在未复现/未验证前宣称已解决**：

| 编号 | 类别 | 现状描述 | 影响范围 | 证据位置 |
| --- | --- | --- | --- | --- |
| **TD-01** | 打包 / Shadow Manager | `origin/feat/shadow-manager` 分支上的 `packaging/package_manager.ps1`（Zip64 打包）与 `scripts/release.ps1`（双轨发布）尚未合入 `main`（该分支停留在 `v1.6.17` 基底，未包含 `v1.6.18`/`v1.6.19` 的共振 v13 与 Manager 互操作更新） | Shadow Manager 自动化打包与双轨发布流程 | `git log origin/feat/shadow-manager` |
| **TD-02** | 母带架构退场 | 仅“显式 `styled` 且无参考”的旧预置风格仍依赖遗留 `Soren_src`（`packaging/soren_core.py`、`soren_original.py`、joblib/sklearn/cryptography 模型），独立母带全面替代后的**旧 Soren 退场与依赖清理批次**尚未执行 | 安装包体积（`Soren_src` ~1 GB）与维护双引擎复杂度 | [`docs/WORKSPACE.md`](docs/WORKSPACE.md) / [`docs/RUNTIME_DEPENDENCIES.md`](docs/RUNTIME_DEPENDENCIES.md) |
| **TD-03** | 文档/版本同步细节 | `README.md` 正文与 `docs/BUILD.md` 部分段落仍保留早期 v1.6.11/v1.6.14 与“四轨分离 / Soren 母带”的旧概述（且 `ui/index.html` 中低频旋钮初始静态 `<output>` 占位文本如 `+6 dB / +2 dB / 30%` 依赖 `app.js` 启动水合覆盖为实际默认 `2 / 3 / 0.4 / 0.2`） | 新人/自动化静态阅读时可能产生认知偏差 | [`README.md`](README.md) / [`docs/BUILD.md`](docs/BUILD.md) / [`ui/index.html`](ui/index.html) |
| **TD-04** | DSP 算法已知边界 | ① `bass_enhance.py` 自动清晰度为全曲静态 285/800 Hz EQ，无法处理局部短段浑浊；② Kick/Bass 侧链对无 1–3 kHz click 的软底鼓/808 属于证据不足跳过；③ `htdemucs_6s` 分离残差较四轨大 8–10 dB 且吉他/合成器可能串音；④ 65 Hz Sub 低架标定与饱和 180–500 Hz 启发式预算尚缺系统性四类素材听感验收 | 特定曲风（808/EDM/稀疏编曲）下的效果上限 | [`docs/analysis/dsp_open_source_comparison_20261105.md`](docs/analysis/dsp_open_source_comparison_20261105.md) / [`docs/CLI.md`](docs/CLI.md) |
| **TD-05** | 平台验收缺口 | macOS（Apple Silicon）构建脚本在 v1.6.14–v1.6.19 随 Windows 同步更新了 `pedalboard` / `ZL` 插件与 `demucs_shared.py`，但**未在真实 macOS 设备上完成近期版本的全链路构建与安装验收** | macOS 分发可靠性 | [`docs/BUILD_MACOS.md`](docs/BUILD_MACOS.md) / [`release-notes-1.6.17.md`](packaging/release-audit/release-notes-1.6.17.md) |
| **TD-06** | 性能优化预留 | `audio_worker.py`（`SB_WORKER=1`）常驻工作器基础设施与单测已实现，但实际生产管线（Lew / Demucs / DSP / 母带）目前均走 `_run_stream` 调度子进程、尚待逐项接线与应用内验证 | 多阶段连续执行的冷启动开销 | [`audio_worker.py`](audio_worker.py) / [`docs/analysis/persistent_audio_worker_20260930.md`](docs/analysis/persistent_audio_worker_20260930.md) |
| **TD-07** | 安装包签名与许可 | Windows 安装包与 macOS `.app`/`.dmg` 均未做代码签名；仓库根尚未声明项目级开源许可证（第三方母带依赖 GPL/AGPL 许可文本已随包附带） | 外部用户安装信任提示与合规清晰度 | [`README.md`](README.md) / [`packaging/third-party/mastering/README.md`](packaging/third-party/mastering/README.md) |
| **TD-08** | 遗留工作区清理 | 仓库根保留历史未跟踪备份文件 `repo.bundle`（721 KB）；`docs/RUNTIME_DEPENDENCIES.md` 中 `omegaconf==2.0.6` 是否可安全移除尚未完成风险收益验证 | 仓库整洁与运行时依赖精简 | [`docs/WORKSPACE.md`](docs/WORKSPACE.md) / [`docs/RUNTIME_DEPENDENCIES.md`](docs/RUNTIME_DEPENDENCIES.md) |

---

## 5. Starcode 正式接入后的下一步待办优先级

建议 Starcode 接入后按以下优先级推进（每项均绑定对应模块契约与验证门禁）：

### P0 — 近期直接影响交付与生态协作

1. **评估并整合 Shadow Manager 双轨打包链路（TD-01）**
   - 绑定文档：[`docs/modules/cli-runtime-packaging.md`](docs/modules/cli-runtime-packaging.md)
   - 目标：将 `origin/feat/shadow-manager` 上的 `packaging/package_manager.ps1` 与 `scripts/release.ps1` 基于 `v1.6.19`（含 `demucs_shared.py`、`panel_presets.py`、共振 v13）重新对齐并合入 `main`，统一独立安装版与 Shadow Manager Zip64 包双轨产出及探针验收。
2. **完成 Agent CLI 与桌面草稿端到端联调验收**
   - 绑定文档：[`docs/modules/cli-runtime-packaging.md`](docs/modules/cli-runtime-packaging.md)
   - 目标：在 Manager 注入 `SHADOW_RUNTIME_GPU_PYTHON` + `SHADOW_RUNTIME_FFMPEG` 的真实场景下，补齐 `--cli draft`、`--cli inspect`、`--cli preset` 与 `--preset-slot` 联调回归，确认跨进程缓存命中与 SQLite 并发安全。

### P1 — 架构瘦身与音质体验持续迭代

3. **规划遗留 Soren 预置风格退场与运行时瘦身（TD-02）**
   - 绑定文档：[`docs/modules/mastering-engine.md`](docs/modules/mastering-engine.md) / [`docs/RUNTIME_DEPENDENCIES.md`](docs/RUNTIME_DEPENDENCIES.md)
   - 目标：确认是否彻底下线无参考旧 `styled` 路径；若批准退场，可移除 `Soren_src` ~1 GB 模型及 `cryptography` / `joblib` / `sklearn` 等历史强依赖（保留 `statsmodels` 供 Matchering 使用），大幅压缩安装包体积。
4. **低频局部浑浊与母带共振专项听感复核（TD-04）**
   - 绑定文档：[`docs/modules/dsp-pipeline.md`](docs/modules/dsp-pipeline.md) / [`docs/modules/mastering-engine.md`](docs/modules/mastering-engine.md)
   - 目标：对 `v13` 自动共振修复与低频压缩组合在多曲风（含 808、稀疏人声、大动态管弦、摇滚密混）做等响盲听复核；评估是否需要为低频引入短段动态浑浊控制（基于现有滤波与门控基础设施，不盲目堆叠插件）。
5. **同步清理过时文档表述与 HTML 静态初始值（TD-03）**
   - 绑定文档：[`README.md`](README.md) / [`docs/BUILD.md`](docs/BUILD.md) / [`docs/modules/ui-workbench.md`](docs/modules/ui-workbench.md)
   - 目标：对齐 `README.md` / `docs/BUILD.md` 中早期四轨/v1.6.11 旧描述，确保静态 HTML 初始读数与 `studio_backend.DEFAULTS` 一致。

### P2 — 跨平台与运行效率强化

6. **macOS Apple Silicon 近期版本实机构建与 VST3 验收（TD-05）**
   - 绑定文档：[`docs/BUILD_MACOS.md`](docs/BUILD_MACOS.md)
   - 目标：在 Apple Silicon 实机验证 `pedalboard 0.9.26` + macOS 版 `ZL Compressor / ZL Limiter` VST3 + `demucs_shared.py` + `.app`/`.dmg` 打包与离线运行。
7. **逐项接线并按阶段验证常驻音频工作器 `audio_worker.py`（TD-06）**
   - 绑定文档：[`docs/modules/dsp-pipeline.md`](docs/modules/dsp-pipeline.md)
   - 目标：在保持 QtWebEngine 与 CUDA 进程隔离前提下，将纯 DSP / 母带等阶段从 `_run_stream` 逐步接线至 `SB_WORKER=1` 常驻工作器并验证稳定性、协作取消与内存回收，减少多阶段子进程冷启动延迟。
