<!-- starcode:context-document
{
  "schemaVersion": 1,
  "id": "cli-runtime-packaging",
  "title": "无头 Agent CLI、共享缓存预设、运行时与打包规格与契约",
  "applicability": {
    "modules": ["cli-runtime-packaging", "cli", "packaging", "runtime"],
    "paths": ["processing_cli.py", "panel_params.py", "panel_presets.py", "pipeline_cache.py", "gpu_env.py", "studio_backend.py", "ShadowBuster.spec", "ShadowBuster_macos.spec", "packaging/*"]
  },
  "dependsOn": ["workspace", "runtime-dependencies", "build-windows", "build-macos", "cli-reference"],
  "sections": [
    {
      "id": "agent-cli-contract",
      "title": "无头 Agent CLI 入口与子命令契约",
      "global": true
    },
    {
      "id": "shared-storage",
      "title": "共享状态与存储目录契约",
      "global": false
    },
    {
      "id": "runtime-resolution",
      "title": "运行时解析与 Shadow Manager 互操作契约",
      "global": true
    },
    {
      "id": "packaging-and-distribution",
      "title": "打包、三层校验与 Shadow Manager 分发轨道",
      "global": false
    }
  ]
}
-->

<!-- starcode:section agent-cli-contract -->
# 模块规格与契约：无头 Agent CLI、共享缓存/预设、运行时与 Shadow Manager 打包（`cli-runtime-packaging`）

> 绑定模块：`processing_cli.py`、`panel_params.py`、`panel_presets.py`、`pipeline_cache.py`、`gpu_env.py`、`studio_backend.py`（运行时解析部分）、`ShadowBuster.spec`、`ShadowBuster_macos.spec`、`packaging/*`
> 上级入口：[`PROJECT.md`](../../PROJECT.md)｜详细命令历史：[`docs/CLI.md`](../CLI.md) / [`docs/BUILD.md`](../BUILD.md) / [`docs/BUILD_MACOS.md`](../BUILD_MACOS.md)

---

## 1. 无头 Agent CLI 契约（`processing_cli.py`）

### 1.1 入口与路由机制

`main.py` 在导入任何 PySide6 / QtWebEngine 模块之前拦截 `--cli`、`--help`、`--version`，直接转交 `processing_cli.main()` 执行；因此打包后的无控制台 `ShadowBuster.exe` 可在无显示器/自动化 Agent 环境下零窗口启动。

### 1.2 子命令总览（v1.6.19 完整能力）

| 命令形式 | 职责 | 输出与错误处理契约 |
| --- | --- | --- |
| `ShadowBuster.exe --cli -i <音频> [-i ...] -o <目录> [选项]` | 完整音频处理管线（默认不覆盖已有成品，需 `--overwrite`；支持 `--preset-slot 1..9` 加载工作台槽位并以显式参数覆盖） | 强烈建议传 `--result-json <新路径>`（无控制台 EXE 不保证终端可见）；退出码分两阶段：`0`=成功；**解析阶段**（`argparse` 语法错误或 `bounded(lo, hi)` 单参数越界）直接返回 **`2`** 且不生成结果 JSON；**执行阶段**（跨参数校验如 `adaptive_all` 的 `low >= high`、输出冲突、结果 JSON 已存在、I/O 或处理失败）返回 **`1`**（未冲突时写入错误结果 JSON） |
| `ShadowBuster.exe --cli inspect <音频> [--result-json <新路径>]` | 输出 `audio_metrics.measure_audio` 测量结果（采样率、响度、4× 真峰、动态、频段能量与声场）；**源码态可在当前进程执行 SciPy 测量，冻结态自动委托已解析 `PYTHON`（含 Shadow Manager 注入路径）执行** | 标准响应 `{"ok": true, "schemaVersion": 1, "data": ...}`；`--result-json` 必须为不存在的新路径，经临时文件 + `os.link` 原子落盘且禁用 `NaN` |
| `ShadowBuster.exe --cli draft <音频> --start S --end E [--cpu] [--quality 0|1|2] [--reference REF] [--result-json <新路径>]` | 返回指定区间（最多 30 秒）的 base64 float32 立体声缓冲及测量数据。草稿使用原曲六轨，跳过 Lew 重建，兼容参数 `--quality` 不影响草稿 | 同上 JSON schema v1 + 原子写入契约 |
| `ShadowBuster.exe --cli preset {list \| get N \| save N FILE\|- \| delete N}` | 读写删桌面工作台 1–9 号共享预设槽（SQLite） | 同上 JSON schema v1 |
| `ShadowBuster.exe --cli cache {info \| clear \| capacity GIB}` | 查询缓存占用、清空阶段缓存或设置容量上限（`0..100` GiB，`0` 清空并关闭） | 同上 JSON schema v1；与桌面共享处理缓存，不影响 9 槽预设 |

> 完整 DSP 命令行参数清单与默认值语义见 [`docs/CLI.md`](../CLI.md) 与 `studio_backend.DEFAULTS`。核心差异规则：**CLI 保持显式 opt-in**（如 `--bass-auto-clarity`、`--noise-mode adaptive_all`、`--vocal-comp-amount` 默认关闭），而 GUI 或 `--preset-slot` 经 `panel_params.map_ui_params()` 应用桌面产品联动默认。

---

<!-- starcode:section shared-storage -->
## 2. 共享状态与存储目录契约

下表所列的处理缓存、9 槽预设及 WebView 持久数据统一落在处理缓存根目录（默认 `%LOCALAPPDATA%\ShadowBuster\processing-cache`，macOS `~/ShadowBuster/processing-cache`，环境变量 `SB_PROCESSING_CACHE_DIR` 可完全重定向），保证程序安装目录只读整洁（注：桌面窗口几何另由 `QSettings("AngleNaris", "ShadowBuster")` 存储，Windows 可选 GPU 环境则另存于应用安装目录 `runtime-gpu\env` 并兼容旧版 `%LOCALAPPDATA%\ShadowBuster\runtime-gpu\env`）：

| 子路径 | 所属模块 | 用途与生命周期 |
| --- | --- | --- |
| `<cache-root>/`（内容寻址桶与元数据） | `pipeline_cache.py` / `prepared_audio.py` | Tier A AI 准备缓存 + Tier B 阶段处理缓存；默认 5 GiB，支持 0–100 GiB 容量与 LRU 淘汰；跨进程文件锁保护 |
| `<cache-root>/settings/preset-slots.sqlite` | `panel_presets.py` | 1–9 号工作台预设槽（独立于缓存清空操作，首次启动自动迁移旧 WebView 预设） |
| `<cache-root>/preview-cache/` | `pipeline_cache.py` / `main.py` | 片段预览缓存，按 mtime 保留最近 30 组 wav+json |
| `<cache-root>/webview-storage/` | `main.py` | QtWebEngine 持久存储（`localStorage`、主题与参数记忆） |

---

<!-- starcode:section runtime-resolution -->
## 3. 运行时解析与 Shadow Manager 互操作契约

### 3.1 解释器与工具解析优先级（`studio_backend.py`）

1. **AI / 分轨推理解释器（`PYTHON`）**：
   1. `SHADOW_RUNTIME_GPU_PYTHON`（Shadow Manager 注入的绝对路径，经 `gpu_env.validate_runtime()` 校验有效时优先采用；Demucs 阶段同时自动切换至 `apollo_scripts/demucs_shared.py` 保真分离）。
   2. Windows 打包态用户级 GPU 环境（优先 `<安装目录>\runtime-gpu\env`，兼容旧版 `%LOCALAPPDATA%\ShadowBuster\runtime-gpu\env`，需匹配 `GPU_ENV_VERSION = 1.6.11`）。
   3. 打包态内置便携 CPU 运行时（`<安装目录>\runtime\env\python.exe` 或 `SB_ASSETS/env`）。
   4. 开发态 `SB_PYTHON` → `.venv` → `packaging/stage/runtime_gpu/env`。
2. **母带专用解释器（`_mastering_python()`）**：
   - 打包态（`ASSETS is not None`）**优先使用安装包内置 CPU 运行时 `runtime/env/python.exe`**（避免可选下载的旧 GPU 1.6.11 环境缺少 `pedalboard 0.9.26`）；若该内置解释器文件缺失则回退已解析的 `PYTHON`。开发态直接使用 `PYTHON`。
3. **FFmpeg（`ffmpeg_bin()`）**：
   - `SHADOW_RUNTIME_FFMPEG`（Shadow Manager 共享 FFmpeg，绝对路径存在时最高优先）→ `runtime/ffmpeg/bin/ffmpeg(.exe)` → `SB_FFMPEG` → 系统 `PATH`。
4. **模型与 DSP 目录**：
   - 打包态全部自包含于 `runtime/`（`Apollo/`、`Soren_src/`、`hf_home/`、`torch_home/`、`mastering/`、`plugins/`、`audio_metrics.py`、`audio_worker.py`）。
   - 开发态由 `SB_APOLLO` / `SB_DSP` / `SB_SOREN`（默认收敛到仓库内 `Apollo/`、`apollo_scripts/`、`Soren_src/`）提供；其中 `Soren_src` 绝不直接运行外部源，必须经 `tools/make_dev_runtime.py` 生成并校验 `dev_runtime/Soren_src/`（junction 只读引用外部模型，绝不写外部源）。
5. **设备自动探测（`auto_device()`）**：
   - 通过子进程调用 `PYTHON` 探测（`SB_DEVICE` 可强制覆盖 `mps/cuda/cpu`），严格禁止在 Qt UI 进程内 `import torch`。

### 3.2 Windows GPU 环境按需分发（`gpu_env.py`）

- 安装包自带 CPU 瘦身运行时（torch `2.7.1+cpu`，整包 ~904 MB），CUDA 运行时（`GPU_ENV_VERSION = 1.6.11`，torch `2.7.1+cu128`）在“设置 → GPU 环境”按需从 GitHub Release 下载分卷、支持断点续传/取消/SHA-256 校验与原子切换。
- `GPU_ENV_VERSION` 与 `APP_VERSION` 解耦：只要 AI/分轨侧 CUDA 依赖无变更，新版应用复用既有 `1.6.11` GPU 包，无需重复上传与下载。

---

<!-- starcode:section packaging-and-distribution -->
## 4. 打包、三层校验与 Shadow Manager 分发轨道

### 4.1 Windows 标准三步构建与三层验收（`main` 当前权威路径）

1. **外壳构建（`packaging/build_shell.ps1` + `ShadowBuster.spec`）**：
   - 构建前强制收敛 Windows `PATH` 为系统目录与当前 Python 目录（防误收第三方 `icuuc.dll` 破坏 QtCore）。
   - `excludes` 显式排除 `torch/torchaudio/torchvision/demucs/scipy/audioread/librosa`；`datas` 打包 `ui/` 与 `apollo_scripts/demucs_shared.py`；`hiddenimports` 纳入 `numpy/soundfile/sqlite3/processing_cli/panel_params/panel_presets`。
   - 构建后验证 `numpy` `.pyd` 存在并运行 `packaging/verify_gui.ps1`（实际冻结 EXE `--gui-smoke-test`）。
2. **运行时装配（`packaging/runtime_sync.ps1`）**：
   - 基于 `python-build-standalone` 整目录拷贝 + `pip --target`（禁止 venv，确保可重定位）。
   - 同步全部 `apollo_scripts/*.py`、`mastering/`、`audio_metrics.py`、`audio_worker.py`、`packaging/soren_*.py`、`plugins/ZL *.vst3` 及离线 `htdemucs` / `htdemucs_6s` 权重。
   - 运行导入与 VST3 探针，输出关键运行时文件清单 `critical-manifest.sha256`（v1.6.19 共 1,012 项，排除动态生成的 `.pyc/.pyo/.nbc/.nbi`）。
3. **安装器编译与独立安装验证（`packaging/installer.iss` + `packaging/install_test.ps1`）**：
   - Inno Setup 6 编译 per-user 安装包（`PrivilegesRequired=lowest`，默认 `%LOCALAPPDATA%\Programs\ShadowBuster`，升级时 `[InstallDelete]` 清理历史残留 `icuuc.dll`/`icudt78.dll`，并打包 `licenses\mastering`）。
   - `install_test.ps1 -Version <ver>` 在独立隔离目录静默安装并复跑冻结 GUI、运行时导入与 VST3 渲染探针（**严禁对日用安装目录执行**）。

### 4.2 macOS 打包（Apple Silicon）

- 权威脚本：`packaging/runtime_sync_macos.sh`、`packaging/build_macos.sh`、`ShadowBuster_macos.spec`、`packaging/make_icns.sh`、`packaging/make_dmg.sh`（显式 `size="3g"` 防 `dmgbuild` ENOSPC）。
- 需准备离线 wheels（含 `pedalboard==0.9.26`）与 macOS 版 `ZL Compressor.vst3` / `ZL Limiter.vst3`；当前开源态不做 Developer ID 签名公证；近期版本尚未在 macOS 实机完成全链路复验（见 [`PROGRESS.md`](../../PROGRESS.md) TD-05）。

### 4.3 Shadow Manager 便携分发

- **已落地 `main`（v1.6.19）**：`SHADOW_RUNTIME_FFMPEG`、`SHADOW_RUNTIME_GPU_PYTHON`、`demucs_shared.py`、共享 SQLite 预设与完整 Agent CLI（`inspect / draft / preset / cache`）。
- 自 1.6.25 起，`shadow_probe.py` 在加载 Qt 前处理 `--shadow-version --json` 和 `--shadow-self-test --json`。自检只使用应用同级 CPU 运行时，必需检查失败返回 1。报告通过标准输出或 `SHADOW_PROBE_REPORT_FILE` 传回。
- `packaging/make_manager_package.py` 从同一套构建产物生成内置运行时的便携 ZIP 和两层清单。安装器仍独立发布。详见 [Windows 发布流程](../BUILD.md)。
