# ShadowBuster — 项目总览与唯一事实入口（Starcode）

> 本文档是 **ShadowBuster** 接入 **Starcode** 工作流的项目总览与唯一事实导航入口（SSOT）。所有架构边界、参数默认值、模块契约、KFL 视觉基线与构建红线均严格对齐当前代码库事实，并无损索引既有权威文档与历史实证记录。

## 正式交付规则

取消 Solo 豁免。所有代码变更，包括测试、脚本、配置、CI、修复和发布，必须执行正式 Starcode workflow。保留五模式入口用于相应活动，Solo 与任务交接都不能授权绕过验收。只读检查不产生代码变更。历史提交不补签。

1. Windows 从仓库根使用 `.\starcode.cmd`，默认读取用户目录下的 `.codex/skills/starcode`，其他安装位置通过 `STARCODE_HOME` 指向同一便携包根目录。优先用项目 .venv，保证探针和 proof 复核使用同一解释器。会话开始核对版本、自检、简要状态并复用已有身份及 TaskRef。
2. 用 `.\starcode.cmd project-map` 获取 Git 索引中的原文路径、工作区摘要及项目画像。新增文档先 git add。PROJECT.md 导航，PROGRESS.md 记录进度，README.md 说明运行和验证。真实入口为 Python + PySide6 / QtWebEngine 桌面壳、QWebChannel、ui/ Web UI 及无头 CLI。
3. 新任务运行 `workflow create star "<目标>" --delivery`，显式传递本人的 session、client 和变更所需的最新 revision。需求确认、模块计划及 TODO、文件范围、执行批准全部落实后再改代码。交付计划与回执使用同一份 docs/ 模块文档。见[首单](docs/starcode-delivery.md)。
4. 运行完整 pytest。逐组件、逐状态从 `workflow delivery <TaskRef> inspect --json` 取得 head 和 subject.contentDigest。将 adapter 设为 pytest，连同 head、changeDigest、component、state 写入本地 JSON，运行 `probe-tests --file <路径> --json`。0.6.13 的超时为 60 秒。针对性运行可在子进程的 PYTEST_ADDOPTS 指定测试文件，随回执另记选择范围，不能冒称全量。UI 按实改范围编写 KFL 清单，执行 probe-kfl 并目检每态不同的 PNG。现有 `.\starcode.cmd probe-ui` 只验收首屏和打开设置，使用本地页面副本加动画结束观测脚本，不模拟 Qt 桥或 GPU 数据。
5. delivery verify / confirm 登记实际验收，独立代理审查完整变更和证据，登记 review。修复后复验。同步交付记录并本地提交，由不同 actor 的专属审查会话提交绑定最终 HEAD 与内容摘要的 proof。check 通过再 complete。同机审查仅证明会话分离。原始回执留在 .starcode/local/，不得将私有账本上传 CI。
6. 候选分支合并前执行 `.\starcode.cmd gate <TaskRef>`。它检查已完成的 policy 3、独立复审、当前 HEAD 的 proof 和 CLI 实时验收结果。设置本仓库 `git config --local core.hooksPath .githooks` 并为推送指定 STARCODE_TASK_REF。先核对已有 hooks。Windows 本地 pre-push 拒绝未验收提交。Git 快进合并不触发 pre-merge-commit，远端应将 Starcode 的 regression、approval 均设为必需检查，禁止直接写 main。
7. 远端没有本地账本。授权维护者核对 gate 成功后，将单行输出 `TaskRef@完整SHA` 设置为 Actions 仓库变量 STARCODE_DELIVERY，再运行对应 PR 检查。缺失或 SHA 不符均失败。该变量是维护者对单个候选提交的批准声明，不能提供加密证明。合并产生新 SHA 时需另行核验。未经授权不推送或改远端规则。

**上游待改** 0.6.13 的 documents 扫描硬限 2 万项，未按 Git 忽略规则过滤，context index 的声明文档仅发现 docs/。原生画像未识别 PySide6 与 ui/。建议支持 Git 源文件过滤、根文档和桌面框架声明、项目级强制 policy 3、pytest 选择参数与超时回执、可隔离验证的 CI 证明。项目入口补充这些上下文，保留原生输出与托管标记。

## 1. 项目定位与当前基线

**ShadowBuster**（“击碎暗影 · 重塑声浪”）是面向 AI 生成音乐与有损音频的本地化修复、分轨增强与母带定版工坊，提供桌面工作台（PySide6 + QtWebEngine）与无头 Agent CLI 两套入口，核心目标是将发闷、发糊或频带残缺的音频经过**高频重建 → 六轨分离 → 分轨增强（低频/鼓/声场/可选吉他与合成器/人声）→ 母带前卫生滤波 → 独立母带定版**串成一条可取消、可缓存复用、可量化审计的离线音频处理链路。

| 基线维度 | 当前值 | 权威来源 |
| --- | --- | --- |
| 应用版本（`APP_VERSION`） | `1.6.20`（`v1.6.20`） | [`studio_backend.py`](studio_backend.py) / [`packaging/installer.iss`](packaging/installer.iss) |
| DSP 管线引擎身份（`DSP_ENGINE_VERSION`） | `dsp-v11-20261208` | [`studio_backend.py`](studio_backend.py) |
| 独立母带引擎身份（`ENGINE_VERSION`） | `shadowbuster-mastering-v13` | [`mastering/__init__.py`](mastering/__init__.py) |
| 内部音频格式标识（`AUDIO_FORMAT_VERSION`） | `f32-internal-1`（44.1 kHz / 立体声 / 32-bit float） | [`studio_backend.py`](studio_backend.py) |
| Windows GPU 环境包版本（`GPU_ENV_VERSION`） | `1.6.11`（CUDA torch `2.7.1+cu128`） | [`studio_backend.py`](studio_backend.py) / [`gpu_env.py`](gpu_env.py) |
| 主运行平台 | Windows x64（主发布形态：Inno Setup per-user 安装包）；macOS Apple Silicon（源码与 `.app`/`.dmg` 构建脚本，MPS/CPU） | [`docs/BUILD.md`](docs/BUILD.md) / [`docs/BUILD_MACOS.md`](docs/BUILD_MACOS.md) |
| 自动化回归规模 | 855 passed, 1 skipped, 1 warning, 29 subtests passed | [Windows 发布验收](packaging/release-audit/release-notes-1.6.20.md) |

---

## 2. 文档权威地图（Authority Map）

Starcode 接入或执行模块任务时，按以下层次读取契约，**不得忽视既有实证或重复造第二份真相源**：

| 类别 | 文档路径 | 职责与权威范围 |
| --- | --- | --- |
| **项目入口** | [`PROJECT.md`](PROJECT.md)（本文档） | 全局定位、架构总览、技术栈、命令、KFL 基线索引与工程红线 |
| **进度与交付账本** | [`PROGRESS.md`](PROGRESS.md) | 版本里程碑、当前验证基线、遗留项、已知限制与 Starcode 接管待办优先级 |
| **核心模块规格（Starcode 绑定）** | [`docs/modules/dsp-pipeline.md`](docs/modules/dsp-pipeline.md) | AI 准备、六轨分离、低频/鼓/声场/人声/卫生滤波分轨 DSP 契约与已知限制 |
| | [`docs/modules/mastering-engine.md`](docs/modules/mastering-engine.md) | 独立母带 `v13`、自动共振修复、Matchering 音色参考、ZL 多频段密度压缩（含低频压缩对高频影响排查结案）与统一 ZL Limiter 契约 |
| | [`docs/modules/ui-workbench.md`](docs/modules/ui-workbench.md) | QtWebEngine 外壳、试听播放器、效果器/实时仪表/报告三视图及 **KFL（Inherit）视觉交互基线** |
| | [`docs/modules/cli-runtime-packaging.md`](docs/modules/cli-runtime-packaging.md) | Agent 无头 CLI、共享 SQLite 预设与缓存、Shadow Manager 共享运行时、双平台构建与三层验收 |
| **既有专项权威文档（无损保留）** | [`docs/WORKSPACE.md`](docs/WORKSPACE.md) | 单一权威源、外部只读资产、派生产物与 `dev_runtime` 安全约定 |
| | [`docs/BUILD.md`](docs/BUILD.md) / [`docs/BUILD_MACOS.md`](docs/BUILD_MACOS.md) | Windows / macOS 打包步骤、三层校验、GUI 冒烟与版本号同步清单 |
| | [`docs/RUNTIME_DEPENDENCIES.md`](docs/RUNTIME_DEPENDENCIES.md) | CPU/GPU 运行时精确依赖 pin、VST3 插件与体积裁剪约定 |
| | [`docs/CLI.md`](docs/CLI.md) | 命令行参数细节、DSP 行为演进与历史听音标定口径 |
| **实证与发布审计（只读历史档案）** | [`docs/analysis/`](docs/analysis/) | 50+ 篇算法审查、听音校准、探针 JSON 与 UI/DSP 修订实证 |
| | [`packaging/release-audit/`](packaging/release-audit/) | `v1.6.1`–`v1.6.19` 逐版发布说明、验收结论与安装包 SHA-256 账本 |
| | [`docs/archive/`](docs/archive/) | 历史 v2 开发规格包与早期部署验证归档 |

---

## 3. 整体系统架构

ShadowBuster 采用 **“轻量化桌面外壳 + 可重定位独立音频/AI 运行时 + 进程隔离执行”** 架构：UI 主进程避免加载 `torch`（防止 QtWebEngine 与同进程 CUDA 初始化死锁），冻结外壳（`ShadowBuster.spec`）同时排除 `torch / scipy` 等重依赖。三类场景的解释器选择各司其职：① AI 推理与分轨 DSP 均由 `studio_backend.py` 经 `_run_stream` 调度已解析的 `PYTHON` 子进程执行（`audio_worker.py` / `SB_WORKER=1` 常驻工作器目前仅完成基础设施与单测，生产管线尚未接线）；② 质量报告生成与 `--cli inspect` 在源码开发态可在当前进程直接加载 SciPy，冻结态则自动委托已解析的 `PYTHON`（含 Shadow Manager 注入路径）执行；③ 独立母带由 `_mastering_python()` 优先路由至安装包内置 CPU Python（缺失时回退 `PYTHON`）。

```mermaid
flowchart TB
    subgraph Entry["入口层（共享参数映射与预设/缓存）"]
        GUI["桌面工作台<br/>main.py + PySide6/QtWebEngine<br/>ui/index.html + app.js + draft_audio.js"]
        CLI["无头 Agent CLI<br/>processing_cli.py<br/>批处理 / inspect / draft / preset / cache"]
        Shared["共享层<br/>panel_params.py · panel_presets.py (SQLite)<br/>pipeline_cache.py · prepared_audio.py · draft_preview.py"]
    end

    subgraph Orchestrator["后端编排与运行时路由（studio_backend.py）"]
        Router["运行时解析<br/>Shadow Manager 共享 FFmpeg/GPU Python<br/>→ 内置 CPU runtime / 用户 GPU 1.6.11 → 开发态 dev_runtime"]
        Pipe["run_pipeline()<br/>内容寻址阶段缓存 + 进程树清理 + 旁车质量报告"]
    end

    subgraph AudioChain["音频处理管线（44.1 kHz / 2ch / float32 内部链路）"]
        S1["01 高频重建<br/>Lew / Apollo<br/>(quality / guidance 端点混合)"]
        S2["02 六轨分离<br/>Demucs htdemucs_6s<br/>(demucs_shared.py / demucs CLI)"]
        S3["03 节奏增强<br/>bass_enhance.py + drum_enhance.py<br/>(low_freq_policy u_low 协调授权)"]
        S4["04 声场与降噪<br/>soundstage_reshape.py + ambience_width.py<br/>+ noise_profile.py (导出 working_stems)"]
        S5["05 可选分轨与人声<br/>stem_enhance.py (guitar/synth)<br/>→ vocal_adjust.py (压缩/去齿音/去嘶声/平衡)"]
        S6["06 母带前卫生滤波<br/>premaster_hygiene.py<br/>(自适应低切 ≤40 Hz + 20 kHz FIR 低通)"]
        S7["07 母带定版<br/>独立母带 mastering/ v13<br/>(共振修复 → 参考音色 → EQ → 低频Side收束 → ZL密度 → 鼓起音保护 → ZL限幅 → PCM24)"]
        S7L["兼容遗留路径<br/>Soren styled (仅无参考旧预置风格)"]
    end

    GUI --> Shared
    CLI --> Shared
    Shared --> Pipe
    Router --> Pipe
    Pipe --> S1 --> S2 --> S3 --> S4 --> S5 --> S6
    S6 --> S7
    S6 -.-> S7L
```

### 3.1 核心层次与职责边界

1. **外壳与交互层（`main.py`、`ui/`）**：
   - 负责原生窗口管理（Windows `QSG_RHI_BACKEND=opengl` 规避缩放旧交换链裁切、DWM 深浅标题栏同步）、OS 文件拖放路由、`QWebChannel` 桥接、单实例锁、独立 WebView 存储（迁入缓存目录 `webview-storage/`）及 `--gui-smoke-test` 冒烟自检。
   - 前端静态页面位于 `ui/`，无外部打包器或框架构建链（原生 HTML5 / CSS3 / ES JavaScript + Web Audio API / AudioWorklet 实时草稿监听与 DAW 仪表）。
2. **共享契约层（`panel_params.py`、`panel_presets.py`、`pipeline_cache.py`、`prepared_audio.py`、`draft_preview.py`、`audio_metrics.py`）**：
   - `studio_backend.DEFAULTS` 为全局默认参数单一来源（由 `tests/test_default_source.py` 跨 GUI/CLI/后端三层强校验）。
   - `panel_params.py` 提供桌面与 CLI `--preset-slot` 共用的 UI 旋钮→DSP 映射（`map_ui_params`、`collect_pipeline_kwargs`）。
   - `panel_presets.py` 用 SQLite（`<cache-root>/settings/preset-slots.sqlite`）持久化 1–9 号预设槽，支持一次性从旧版 WebView `localStorage` 迁移。
   - `pipeline_cache.py` 实现有界内容寻址缓存（默认 5 GiB，支持 0–100 GiB 容量与文件锁），AI 准备缓存（Tier A，`prepared_audio.py`）与下游 DSP/母带缓存解耦。
3. **分轨 DSP 层（`apollo_scripts/`）**：
   - 纯独立脚本集合，除 `demucs_shared.py` 外仅依赖 `numpy` / `scipy` / `soundfile`（可选 `numba` JIT 加速包络与全通滤波）。
   - 所有增强阶段严格遵守 **delta-add 架构**（保留 Demucs 分离残差），输出标准化 `stage_metadata` JSON 报告，与阶段成品一并入缓存。
4. **母带引擎层（`mastering/` 与遗留 `packaging/soren_*.py`）**：
   - 独立母带 `mastering/` 承担全部现代路径（无风格 `off`、仅用户 EQ `eq_only`、用户参考音色 `reference`），打包态由 `_mastering_python()` 优先路由至内置 CPU 运行时（内含 `pedalboard 0.9.26`、`Matchering 2.0.6`、`resampy 0.4.3` 与 `ZL Compressor 0.6.1` / `ZL Limiter 0.0.1` VST3；若内置解释器缺失则回退已解析的 `PYTHON`），**无需为母带依赖重打 GPU 包**。
   - 仅“显式 `styled` 且无用户参考”的旧预置风格保留路由至 `Soren_src`（权威源码为 `packaging/soren_core.py`、`packaging/soren_original.py`）。

---

## 4. 技术栈与目录边界（SSOT）

| 层次 | 技术栈 / 关键组件 | 权威源码位置（Git Tracked） | 派生产物 / 只读资产（Git Ignored，禁手改） |
| --- | --- | --- | --- |
| 桌面外壳 | Python 3.12+、PySide6、QtWebEngine、QWebChannel、PyInstaller | `main.py`、`ShadowBuster.spec`、`ShadowBuster_macos.spec` | `build/`、`dist/` |
| 前端工作台 | 原生 HTML / CSS / JS、Canvas 2D、Web Audio / AudioWorklet | `ui/index.html`、`ui/style.css`、`ui/app.js`、`ui/draft_audio.js`、`ui/shadowbuster.svg` | `<cache>/webview-storage/` |
| 后端与 CLI | Python 标准库、`numpy`、`soundfile`、`sqlite3` | `studio_backend.py`、`processing_cli.py`、`panel_params.py`、`panel_presets.py`、`pipeline_cache.py`、`prepared_audio.py`、`draft_preview.py`、`audio_metrics.py`、`audio_worker.py`、`gpu_env.py` | `%LOCALAPPDATA%\ShadowBuster\processing-cache\` |
| 分轨 DSP | `numpy`、`scipy`、`soundfile`、`numba` | `apollo_scripts/*.py` | `packaging/stage/runtime*/Apollo/` |
| 独立母带 | `numpy`、`scipy`、`soundfile`、`numba`、`pyloudnorm`、`pedalboard==0.9.26`、`matchering==2.0.6`、`resampy==0.4.3`、`ZL Compressor 0.6.1`、`ZL Limiter 0.0.1` | `mastering/*.py`、`tools/fetch_plugins.py`、`packaging/third-party/mastering/` | `plugins/`（由 `fetch_plugins.py` 按 SHA-256 解包） |
| AI 推理与遗留 Soren | PyTorch `2.7.1`（CPU / CUDA `cu128` / macOS MPS）、Demucs `4.1.0`（`htdemucs` / `htdemucs_6s`）、Apollo/Lew、FFmpeg | `packaging/soren_core.py`、`packaging/soren_original.py`、`tools/make_dev_runtime.py` | `Apollo/`（只读权重与上游源码）、`Soren_src/`（只读模型/profile）、`dev_runtime/Soren_src/`（生成器派生）、`packaging/stage/` |
| 打包与验收 | PowerShell、Inno Setup 6、Shell / `dmgbuild` | `packaging/*.ps1`、`packaging/*.sh`、`packaging/installer.iss`、`packaging/dmg_settings.py` | `packaging/out/`、`packaging/test_install*/` |

---

## 5. 开发、测试、CLI 与打包命令速查

### 5.1 开发运行与环境初始化

```powershell
# 创建外壳/测试虚拟环境（Python 3.12+）
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install PySide6 PyInstaller pytest numpy scipy soundfile

# 拉取固定版本并校验 SHA-256 的第三方母带 VST3（ZL Compressor 0.6.1 + ZL Limiter 0.0.1）
python tools/fetch_plugins.py

# 首次生成开发态 canonical Soren runtime（绝不直接修改外部 Soren_src）
python tools/make_dev_runtime.py
# 对已有开发态 runtime 执行完整性与哈希校验
python tools/make_dev_runtime.py --verify

# 启动桌面工作台
python main.py
```

### 5.2 自动化测试与静态验证

```powershell
# 全量回归测试（pytest.ini 限定 testpaths = tests）
python -m pytest tests/ -q

# 前端 JS 语法检查（配合各 UI 契约测试）
node --check ui/app.js
node --check ui/draft_audio.js

# 冻结外壳 GUI + QWebChannel 冒烟检查（需先构建外壳）
powershell -File packaging\verify_gui.ps1
```

### 5.3 无头 Agent CLI（源码 / 打包态同构）

```powershell
# 完整批处理（支持 --preset-slot 1..9、--density-scope、--resonance-amount 等）
ShadowBuster.exe --cli -i "song.wav" -o "out_dir" --result-json "run.json"

# 音频量化测量（源码态可在当前进程执行 SciPy 测量；冻结态自动委托已解析 PYTHON，含 Manager 注入）
ShadowBuster.exe --cli inspect "song.wav" --result-json "metrics.json"

# 桌面试听草稿缓冲准备（最多 30 秒，返回 base64 float32 stereo 及测量）
ShadowBuster.exe --cli draft "song.wav" --start 0 --end 5 --cpu --result-json "draft.json"

# 共享 9 槽预设管理 & 缓存管理
ShadowBuster.exe --cli preset list
ShadowBuster.exe --cli cache info
ShadowBuster.exe --cli cache capacity 10
```

### 5.4 Windows / macOS 构建与 Shadow Manager 打包现状

**Windows 标准三步构建（`main` 当前权威路径，详见 [`docs/BUILD.md`](docs/BUILD.md)）：**

```powershell
# 1. 构建 PyInstaller onedir 外壳 + 裁剪 + GUI 冒烟验证
powershell -File packaging\build_shell.ps1

# 2. 装配内置 CPU 运行时（含 VST3、Demucs 4/6 轨离线权重与 SHA-256 关键文件清单）
powershell -File packaging\runtime_sync.ps1

# 3. 编译 Inno Setup 6 安装包 → packaging\out\ShadowBuster-Setup-<ver>.exe
iscc packaging\installer.iss

# 4. 独立静默安装验收（仅用于隔离目录，严禁对日用安装目录执行整目录删除）
powershell -File packaging\install_test.ps1 -Version 1.6.19

# 可选：仅当 GPU_ENV_VERSION 变更时单独构建 CUDA 分卷包
powershell -File packaging\build_gpu_env.ps1
```

**macOS 构建（Apple Silicon，详见 [`docs/BUILD_MACOS.md`](docs/BUILD_MACOS.md)）：**

```bash
bash packaging/runtime_sync_macos.sh --runtime
bash packaging/build_macos.sh          # → dist/ShadowBuster.app
bash packaging/make_dmg.sh             # → dist/ShadowBuster-<ver>-macOS-arm64.dmg
```

**Shadow Manager 集成与双轨打包说明（事实核对）：**
- **已合入 `main`（`v1.6.19`）的运行时互操作能力**：
  - `SHADOW_RUNTIME_FFMPEG`：优先采用 Shadow Manager 选定的共享 FFmpeg（`ff5a85b`）。
  - `SHADOW_RUNTIME_GPU_PYTHON`：优先采用 Manager 选定的共享 GPU Python（经 `gpu_env.validate_runtime` 校验），并在该路径下使用 `apollo_scripts/demucs_shared.py` 执行浮点保真的 Demucs 分离（`e3e5437`）。
  - 共享 SQLite 预设（`--cli preset`）、缓存控制（`--cli cache`）、音频检测（`--cli inspect`）与草稿准备（`--cli draft`）已完整合入 `main`（`67344d2`）。
- **Shadow Manager 便携包（1.6.25 起）**：`packaging/make_manager_package.py` 生成内置 CPU 运行时的单一应用包与 `shadow-release.json`。安装前后探针及签发流程见 [Windows 发布指南](docs/BUILD.md)。

---

## 6. 视觉与交互基线（KFL 规范摘要）

ShadowBuster 桌面工作台遵循 **Kasidia Frontend Law（KFL）**，当前处于 **Inherit（继承既有成熟视觉系统）** 路径，**后续 UI 迭代严禁推翻已确立的视觉语言或为局部改动发起全屏重设计**。完整 KFL Spec、Token 表、保留设计决议（Preserved Choices）与规则核对单维护在 [`docs/modules/ui-workbench.md`](docs/modules/ui-workbench.md)（第 3 节）：

- **核心视觉身份**：暗黑哥特硬件合成器机架风；全站容器与常规控件保持无圆角（`--radius: 0px`，个别例外为硬件圆形 `.knob`/`.screw`、推子帽 `.fader-cap` `2px` 及设置内 GPU 进度条 `3px`）；硬件卡片采用 `.hdw` 拉丝纹理与四角装饰螺丝；支持深色（基础色 `--c-bg: #141218` / `--c-accent: #4f378b`，默认主题 `ember` 覆盖为 `--c-bg: #161213` / `--c-accent: #7a2740`）与浅色（`#f1f0f1`）双模式，以及 5 套强调色（`violet / indigo / ember / moss / amber`，默认 `ember`）+ 自定义取色。
- **窗口与布局契约**：最小窗口 `840×600`，默认 `1000×860`；顶部固定品牌/三视图导航（效果器 / 仪表 / 报告），下方常驻统一试听播放器，内容区可滚动，底部 `BUSTER!` 主操作停靠固定；母带面板维持两行 22 栅格（`11+11` / `8+6+8`），密度卡片通过原位 3D 翻转切换压缩范围而不增加第三行。
- **已锁定的交互与组件红线**：
  - 滚动条全站仅使用 `::-webkit-scrollbar`（8px 直角、无上下箭头、有色轨道），**严禁写入标准 `scrollbar-width` / `scrollbar-color`**（否则 Chromium 回退系统圆角带箭头样式）。
  - 面板旁路与缺依赖组件统一 `.is-disabled` + `inert` + `aria-disabled`，指针/滚轮/键盘全面拦截，但面板头旁路开关与帮助按钮永不禁用。
  - 报告页已正式移除顶部元信息行 `#rp-head` 与四张摘要 KPI 卡 `#rp-summary`，直接从频率响应对比曲线起排。
  - 切换版本/切源时**绝不中断播放**，活跃按钮取消多余外环。

---

## 7. 边界与工程红线（Hard Constraints）

Starcode 接入后执行任何研发、调参、修复或发布任务必须严守以下硬约束：

1. **单一权威源（SSOT）与只读外部资产**：
   - Soren 代码只改 `packaging/soren_core.py`、`packaging/soren_original.py`；DSP 只改 `apollo_scripts/`；独立母带只改 `mastering/`；绝不手工编辑 `packaging/stage/` 或 `dev_runtime/`，绝不写/修改/reset 外部 `Soren_src` 与 `Apollo` 模型源。
   - 默认参数只改 `studio_backend.DEFAULTS`，并保证 `tests/test_default_source.py` 通过。
2. **外壳进程与推理运行时严格隔离**：
   - UI 进程不得 `import torch`；冻结外壳（`ShadowBuster.spec`）排除 `torch / torchaudio / torchvision / demucs / scipy / audioread / librosa`。质量报告与 `--cli inspect` 在源码开发态可在当前进程直接加载 SciPy，冻结态则委托已解析的 `PYTHON`（含 Manager 注入路径）子进程执行；独立母带由 `_mastering_python()` 优先使用安装包内置 CPU Python（缺失时回退 `PYTHON`）。
   - Windows 打包构建必须保持 `ShadowBuster.spec` 中的系统 PATH 白名单，防止误收 Poppler 等第三方 `icuuc.dll` 导致 QtCore 启动崩溃（v1.6.12 历史事故）。
3. **缓存身份与算法版本同步**：
   - 修改 `apollo_scripts/`、`mastering/` 或内部格式后必须确保对应版本标识（`DSP_ENGINE_VERSION` / `mastering.ENGINE_VERSION` / `AUDIO_FORMAT_VERSION`）或源码哈希触发下游缓存自然失效，严禁命中旧算法缓存产物。
   - 严禁在被旁路阶段生成或残留过期 `.mastering.json` / 阶段报告。
4. **版本号同步与三层发布校验**：
   - 升级版本必须同步 `studio_backend.APP_VERSION`、`packaging/installer.iss` 的 `MyAppVersion`、`tests/test_gpu_release_reuse.py` 与 `packaging/release-audit/release-notes-<ver>.md`。
   - 严禁只替换外壳或复用陈旧 `stage` 发版；发版前必须完整通过 `build_shell.ps1` + `runtime_sync.ps1` + `installer.iss` + `verify_gui.ps1` + `install_test.ps1`（实测 GUI、VST3 渲染与 192 kHz 真峰回读），且禁止对用户日用安装目录运行 `install_test.ps1`。
5. **听感宣称与客观验证纪律**：
   - 工程探针、合成信号与客观指标（LUFS / dBTP / GR / S/M）**不得等同于主观听感验收**；任何涉及音色/动态性格变更的默认参数调整，须经同段、同步、等响试听确认后方可定版。
   - UI 改动必须提供真实截图与交互验证证据；缺失截图或浏览器环境时如实标注 `not tested`，不得伪报通过。
6. **第三方开源许可证合规**：
   - 内置 `ZL Compressor 0.6.1`（AGPL-3.0）、`ZL Limiter 0.0.1`（AGPL-3.0）、`pedalboard 0.9.26`（GPL-3.0）与 `Matchering 2.0.6`（GPL-3.0），分发安装包必须同步附带 `packaging/third-party/mastering/` 下的完整许可文本与上游对应版本源码链接，且 VST3 二进制不入 Git 仓库。
