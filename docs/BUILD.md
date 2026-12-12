<!-- starcode:context-document
{
  "schemaVersion": 1,
  "id": "build-windows",
  "title": "ShadowBuster Windows 构建与发布指南",
  "applicability": {
    "modules": ["build-windows", "packaging"],
    "paths": ["ShadowBuster.spec", "packaging/build_shell.ps1", "packaging/runtime_sync.ps1", "packaging/installer.iss", "packaging/verify_gui.ps1", "packaging/install_test.ps1", "packaging/build_gpu_env.ps1"]
  },
  "dependsOn": ["workspace", "runtime-dependencies"],
  "sections": [
    {
      "id": "architecture-and-layout",
      "title": "构建总览、架构与双目录结构",
      "global": true
    },
    {
      "id": "build-and-verification",
      "title": "构建步骤与三层校验门禁",
      "global": false
    },
    {
      "id": "versioning-and-release",
      "title": "版本号同步清单与发布流程",
      "global": false
    }
  ]
}
-->

<!-- starcode:section architecture-and-layout -->
# ShadowBuster 构建与发布指南

v1.6.14：ZL Compressor 的 pedalboard 0.9.26 装入内置 CPU 运行时，母带子进程由 `_mastering_python()` 固定使用该解释器；GPU 1.6.11 继续负责 AI/分轨处理，无需为母带依赖重新分发 CUDA 环境。安装验证实际加载 VST3，而非仅 import 包。覆盖升级使用原安装路径，不对实际安装目录执行 `install_test.ps1` 的整目录删除；该脚本只用于独立验证目录。

面向开发机的三步构建流程、三层校验与版本号同步清单。产品代码之外的组件（Soren 母带组件、Apollo/Lew 上游源码与权重、FFmpeg）不属于本仓库，需另行准备。

2026-09-19 增量：无风格终段已独立到仓库 `mastering/`。Windows/macOS 装配脚本将其复制为 `runtime/mastering/`，同时复制 `audio_metrics.py` 到 runtime 根；Windows 校验源码一致性并计入 critical manifest。用户参考与 eq_only 也已迁移；旧预置风格清理前装配仍需 Soren 资源。Windows 固定安装 Matchering 2.0.6 / resampy 0.4.3；macOS 需先将对应 wheel 及依赖准备到离线 WHEELS_DIR。本轮只修改装配脚本，未构建安装包；macOS 脚本未在 macOS 实机验证。

## 架构与目录

- 界面是 PySide6 + QtWebEngine（UI 外壳），独立打包为 onedir。
- 处理链：Lew 高频重建 → Demucs 四轨分离 → 贝斯增强 → 鼓增强 → 人声调整 → 声场重塑/高频降噪 → Soren 母带。
- 采用**“外壳 + runtime 双目录”**结构：UI exe 小，AI 运行时由安装器整体装配。

| 组件 | 内容 | 大小量级 |
|---|---|---|
| ShadowBuster.exe (+PySide6/QtWebEngine) | UI + 桥接 | ~350–500 MB |
| runtime/env/ | 便携推理解释器（torch CPU + demucs + librosa 等） | ~2 GB |
| runtime/Apollo/ | lew_upscale.py、bass/drum/声场/噪声/可选分轨 DSP（含 noise_profile.py、stem_enhance.py）、look2hear/、ckpts/ | ~1 GB（模型） |
| runtime/Soren_src/ | core_decrypted.py、soren_original.py、model/、profiles/、secured_genres/ | ~1 GB（模型） |
| runtime/hf_home/ | demucs htdemucs + htdemucs_6s（HF 量化权重，构建期预置，离线可用） | ~140 MB |
| runtime/ffmpeg/bin/ | ffmpeg.exe（后端自动探测） | ~80 MB |

- v1.5.0 起安装包为 CPU 瘦身运行时（整包约 1 GB），CUDA torch 环境改为应用内“设置 → GPU 环境”按需下载（`build_gpu_env.ps1` 产出分卷与清单，`gpu_env.py` 负责校验、续传、解压与原子切换，安装到**应用安装目录** `runtime-gpu\env`；v1.6.x 旧版安装在 `%LOCALAPPDATA%\ShadowBuster\runtime-gpu\env` 的环境仍被检测识别，无需重新下载）。安装器为 **per-user**（`PrivilegesRequired=lowest`，无需管理员，默认装到 `%LOCALAPPDATA%\Programs\ShadowBuster`），应用目录对当前用户可写，GPU 环境可就地安装；用户自选受限目录（如 Program Files）时会被检测并提示不可写。
- **运行时必须可重定位**：不用 venv。`runtime_sync.ps1` 用 python-build-standalone 整目录拷贝 + `pip --target` 安装 site-packages，依赖清单见 [`RUNTIME_DEPENDENCIES.md`](RUNTIME_DEPENDENCIES.md)。
- **离线优先**：Lew 权重（`runtime/Apollo/ckpts/`）、Soren 模型（`runtime/Soren_src/model/`）、demucs 的 htdemucs 权重（`runtime/hf_home/`）全部内置，装完即可离线处理。

v1.6.11 装配修正：Windows/macOS 复制全部 `apollo_scripts/*.py`，避免遗漏 `low_freq_policy.py`、`premaster_hygiene.py` 等依赖；runtime 根同时包含 `audio_worker.py`。运行时与安装后导入检查覆盖 DSP 入口、独立母带、Matchering/resampy。GPU 环境升为 1.6.11，旧 1.5.0 压缩包缺少参考母带依赖，不能继续作为本版的完整 GPU 环境。关键文件清单排除安装后会自动重生成的 `.pyc/.pyo/.nbc/.nbi` 缓存，以便重定位后复核源码、原生库和模型。

冻结外壳不包含 SciPy；正式成品的质量报告由内置音频解释器从 `runtime/audio_metrics.py` 生成，开发态保留直接调用。发布验收应检查质量旁车实际存在，不能只检查 EXE 退出码或 WAV 成品。

v1.6.12 GUI 启动修正：Windows 的 `ShadowBuster.spec` 将构建进程的 PATH 限定为系统和当前 Python 目录，防止 Qt 的系统 `icuuc.dll` 依赖被 Poppler 等工具的同名 DLL 替代。v1.6.11 曾误收 ICU 78（导出 `ucnv_open_78`），而 Qt 需要系统 ICU 的 `ucnv_open`，导致 GUI 启动时报 QtCore DLL 入口缺失；CLI 分支绕过 Qt，不能发现此问题。安装器覆盖升级时清理这两个旧 DLL。GPU 环境继续使用 1.6.11。

构建和安装后的 GUI 必须额外通过 `packaging/verify_gui.ps1`。该检查运行实际冻结 EXE 的 `--gui-smoke-test`，加载主窗口、QtWebEngine 页面及 QWebChannel 桥接，并检查界面标题、DOM、桥接就绪和版本；命令行音频处理成功不等于 GUI 启动通过。检查使用隔离的 WebView 缓存，并恢复用户窗口几何设置。

<!-- starcode:section build-and-verification -->
## 构建步骤（开发机）

```powershell
# 1) 打 UI 外壳（PyInstaller onedir）
powershell -File packaging\build_shell.ps1

# 2) 装配 runtime（拷贝工具链+模型，便携解释器 + CPU torch + 全量依赖）
powershell -File packaging\runtime_sync.ps1

# 3) 生成安装包（需先装 Inno Setup 6；winget install JRSoftware.InnoSetup）
& "<INNO_SETUP_DIR>/ISCC.exe" packaging\installer.iss
# → packaging\out\ShadowBuster-Setup-<ver>.exe
```

GPU 环境包另跑：

```powershell
powershell -File packaging\build_gpu_env.ps1
```

## 三层校验（发布前必须全过）

- `build_shell.ps1`：构建前检查外壳 Python 可导入 `PyInstaller`、`numpy` 和 Qt GUI 模块；构建后确认 onedir 产物内存在 numpy 目录、原生 `.pyd` 扩展，且 PyInstaller warning 未报告 numpy 缺失，裁剪后实际冻结 GUI 检查通过。
- `runtime_sync.ps1`：所有第三方依赖统一装入 `runtime\env\Lib\site-packages`，验证 torch/demucs/numpy/soundfile/scipy/librosa/numba/statsmodels/pyloudnorm/joblib/cryptography 及 `look2hear.models`（Lew 真实导入链），并把关键文件 SHA-256 写入 `critical-manifest.sha256`。
- `install_test.ps1 -Version <ver>`：静默安装到 `packaging\test_install`，验证实际冻结 GUI，再调用安装目录的 `runtime\env\python.exe` 重跑导入探针；安装器退出码为 0 但 GUI 或依赖探针失败时测试仍失败。

修复依赖后必须重新执行三步并重新编译安装器，不能只替换 UI 外壳或复用旧的 `stage` 目录。

<!-- starcode:section versioning-and-release -->
## 版本号同步清单

| 位置 | 字段 |
|---|---|
| `studio_backend.py:19` | `APP_VERSION`（单一来源） |
| `packaging/installer.iss:21` | `MyAppVersion`（由 `tests/test_app_version.py` 校验一致） |
| `tests/test_gpu_release_reuse.py` | `APP_VERSION` 断言 |
| `packaging/release-audit/release-notes-<ver>.md` | 大小 + SHA-256 + GPU 环境是否上传 |

`GPU_ENV_VERSION` 独立演进；GPU 环境未变更时，新 Release 不上传 GPU 包，客户端继续复用旧版本资源。

## 发布流程

1. 确认全量测试通过：`python -m pytest tests/ -q`。
2. 跑完三步构建 + `install_test.ps1 -Version <ver>`。
3. 计算安装器大小与 SHA-256，写入 `packaging/release-audit/release-notes-<ver>.md`。
4. 提交发布提交 → 打 tag `v<ver>` → 推送分支与 tag。
5. 自 1.6.25 起，推送前先按下节在发布提交上生成并验证 Manager 资产。推送通过后用 `gh release create` 和 `--verify-tag` 上传本次版本目录内的安装包、全部分卷、`shadow-release.json`、`SHA256SUMS.txt`，用发布验收说明作正文。已发布标签及附件不可覆盖。

## Shadow Manager 便携包

使用 Windows Python 3.12，从干净的发布提交运行 `python packaging/make_manager_package.py <隔离构建根目录> packaging/out/v<ver>`。构建根目录须含本次源码、外壳、CPU 运行时、许可文件和已验收的安装器。输出目录须为新目录。脚本将完整 ZIP 留在隔离构建根目录，在版本目录内生成实际发布资产。清单记录实际提交、构建时间、文件大小和哈希，不在 Git 中维护静态副本。

- Manager 使用单个必装 `app` 包。ZIP 根包含 `package-manifest.json`，程序位于 `payload/app/ShadowBuster.exe`，CPU 运行时位于同级 `runtime`。按清单顺序拼接分卷，逐卷及整包验证 SHA-256，并按内层清单复核解压内容。
- 分别在独立安装目录和解压后的 `payload/app` 执行 `ShadowBuster.exe --shadow-self-test --json`，90 秒内须退出 0，报告 `productId=shadowbuster`、当前版本及 `ok=true`。可设 `SHADOW_PROBE_REPORT_FILE` 为不存在的报告路径。另验收离线四轨、六轨实际加载和冻结 GUI。
- 回下载公开资产并校验。若稳定目录尚未更新，使用中央 `catalog-ingest.yml` 的 `exact_app` 模式，指定本仓、标签、stable 和当前目录仓库主分支完整提交 `expected_base`。应用模式不传 `expected_sequence`。验证签名、序号递增及仅指定产品更新。签名由受保护的中央环境完成。

历史版本的验证记录与哈希见 `packaging/release-audit/` 各版本说明与 [`archive/DEPLOY-2025-validated.md`](archive/DEPLOY-2025-validated.md)。
