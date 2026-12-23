<p align="center">
  <img src="./docs/icon.svg" width="168" alt="ShadowBuster">
</p>

<h1 align="center">ShadowBuster</h1>

<p align="center">把发闷、发糊的 AI 音乐送进来，经过修复、分轨增强和母带处理，再带着完整动态离开。</p>

<p align="center">
  <a href="https://github.com/AngleNaris/ShadowBuster/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/AngleNaris/ShadowBuster?style=for-the-badge&color=a83b58&labelColor=151315"></a>
  <img alt="Windows" src="https://img.shields.io/badge/Windows-desktop-d66886?style=for-the-badge&labelColor=151315">
  <img alt="PySide6" src="https://img.shields.io/badge/PySide6-QtWebEngine-d66886?style=for-the-badge&labelColor=151315">
  <img alt="Local AI" src="https://img.shields.io/badge/AI-local_runtime-a83b58?style=for-the-badge&labelColor=151315">
</p>

<p align="center">
  <a href="https://github.com/AngleNaris/ShadowBuster/releases/latest"><strong>查看最新版本</strong></a>
  &nbsp;·&nbsp;
  <a href="#处理流程">处理流程</a>
  &nbsp;·&nbsp;
  <a href="#运行开发版">运行开发版</a>
  &nbsp;·&nbsp;
  <a href="#构建-windows-安装包">构建安装包</a>
</p>

<p align="center">
  <img src="./docs/screenshot.jpg" width="900" alt="ShadowBuster 主界面">
</p>

---

## 这是什么

**[v1.6.26](packaging/release-audit/release-notes-1.6.26.md)** 的独立母带默认启用「抑制金属声」(`mix6`)。在「声场 → 高频降噪」一行可单独关闭它，降噪推子调到 0% 仍会保留开关选择。旁路声场或母带会暂停处理，重新开启后恢复原选择。请导出成品试听，实时草稿不含此处理。命令行加 `--deshimmer off` 可沿用原处理链。

ShadowBuster 是面向 AI 生成音乐与有损音频的 Windows 修复、增强和母带工坊。它把高频重建、Demucs 六轨分离、贝斯与鼓增强、人声调整、声场重塑、高频降噪和最终母带串成一条可取消、可观察的桌面流程。

应用使用 PySide6 与 QtWebEngine 构建桌面界面，支持文件拖放、参数持久化、深浅主题和自定义强调色。AI 推理运行时与应用外壳分离；未安装 CUDA 环境时仍可使用 CPU 完成同一套处理。

<table>
  <tr>
    <td width="33%" valign="top"><b>高频重建</b><br><sub>使用 Lew / Apollo 超分辨率模型重绘有损编码中丢失的高频，并通过强度控制混合原始信号。</sub></td>
    <td width="33%" valign="top"><b>六轨分离</b><br><sub>由 Demucs 拆出 vocals、drums、bass、other、guitar 与 piano，为分轨增强和残差保留提供基础。</sub></td>
    <td width="33%" valign="top"><b>节奏增强</b><br><sub>分别处理贝斯低频与鼓组瞬态，保留门控与强度控制，避免把整首混音一起染色。</sub></td>
  </tr>
  <tr>
    <td valign="top"><b>人声与声场</b><br><sub>调整人声相对位置，控制 Mid / Side 宽度，并压低 other 轨中的稳态高频噪声。</sub></td>
    <td valign="top"><b>母带定版</b><br><sub>独立引擎处理用户 EQ、参考音色、响度和峰值，采用 lookahead limiter、真峰值保护和 24-bit dither。</sub></td>
    <td valign="top"><b>桌面工作流</b><br><sub>拖放导入，查看阶段进度，随时取消任务，并保存常用参数与界面主题。</sub></td>
  </tr>
</table>

## 处理流程

```text
Lew 高频重建
→ Demucs 六轨分离
→ 贝斯增强
→ 鼓增强
→ 人声调整
→ 声场重塑 / 高频降噪
→ 母带定版
```

各阶段保持清晰边界：Lew 负责恢复频带，Demucs 提供可独立处理的轨道，增强阶段只修改对应分轨，最后由母带引擎完成整体音色、响度和峰值定版。处理编排、进度和取消由 `studio_backend.py` 统一管理。

v1.6.11 包含无风格、用户 EQ 与用户参考的独立母带；用户参考由 Matchering 2.0.6 提供音色方向，应用控制强度、声场、响度与峰值。不提供预置参考；旧风格兼容代码与 Soren 资源仍保留。DSP 音质修复与真实歌曲检查见 [验收报告](docs/analysis/dsp_quality_fixes_20261013.md)，母带迁移见 [迁移计划](docs/analysis/matchering_migration_plan_20260919.md)。

## 发布与 GPU 环境

CPU 瘦身运行时直接随安装包分发；CUDA 环境改为在“设置 → GPU 环境”中按需下载。GPU 包支持断点续传、取消和 SHA-256 校验，安装到当前用户目录，不需要管理员权限。

v1.6.11 使用 GPU 环境 **1.6.11**，补齐用户参考母带所需的 Matchering/resampy。使用旧 GPU 环境的用户升级应用后，请在“设置 → GPU 环境”安装新版环境；环境未更新时应用可使用内置 CPU 运行时处理。

各版本安装包的大小与 SHA-256 记录在 [`packaging/release-audit/`](packaging/release-audit/) 对应版本的发布说明中。安装包尚未进行代码签名，请从官方 [GitHub Releases](https://github.com/AngleNaris/ShadowBuster/releases) 获取发布信息，并在运行前核对校验值。

## 运行开发版

准备 Python 3.12+，创建虚拟环境并安装桌面外壳与测试依赖：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install PySide6 PyInstaller pytest numpy scipy soundfile
python main.py
```

完整推理还需要 FFmpeg、Apollo 源码与 Lew 权重，以及自行持有的 Soren 组件。通过以下变量指定开发机上的运行时位置：

| 变量 | 用途 |
| --- | --- |
| `SB_PYTHON` | 带 PyTorch 与音频推理依赖的 Python |
| `SB_APOLLO` | Apollo 源码、模型和 Demucs 工具链 |
| `SB_SOREN` | Soren 母带组件 |
| `SB_DSP` | 覆盖随仓库分发的 `apollo_scripts` DSP 脚本目录 |
| `SB_FFMPEG` | `ffmpeg.exe` 路径 |
| `SB_ASSETS` | 已装配完成的完整 runtime 根目录 |

## 构建 Windows 安装包

```powershell
powershell -File packaging\build_shell.ps1
powershell -File packaging\runtime_sync.ps1
iscc packaging\installer.iss
```

构建顺序是 PyInstaller 桌面外壳、AI runtime 装配和 Inno Setup 安装包。完整的构建约束、三层校验与版本号同步清单见 [`docs/BUILD.md`](docs/BUILD.md)；运行时依赖清单见 [`docs/RUNTIME_DEPENDENCIES.md`](docs/RUNTIME_DEPENDENCIES.md)。外部模型、闭源 Soren 组件与上游 Apollo 源码不属于本仓库。

## 验证

所有代码变更均须执行 Starcode 正式 workflow，取消 Solo 豁免。Windows 统一入口为 `.\starcode.cmd`。先运行 `.\starcode.cmd project-map`，按[项目交付规则](PROJECT.md#正式交付规则)取得计划批准。合并前运行 `.\starcode.cmd gate <TaskRef>`。

```powershell
python -m pytest tests\ -q
```

## 许可

当前仓库尚未声明项目级开源许可证。外部模型、Apollo、Soren、FFmpeg 与其他第三方组件继续服从各自条款。

项目仓库：[AngleNaris/ShadowBuster](https://github.com/AngleNaris/ShadowBuster)

Agent 可运行 `ShadowBuster.exe --cli inspect AUDIO --result-json NEW.json` 获取采样率、响度等测量结果。`--cli draft AUDIO --start 0 --end 5 --cpu --result-json NEW.json` 使用原曲分轨并跳过 Lew 高频重建，输出指定区间（最多 30 秒）的立体声浮点缓冲及测量数据。两条命令均支持独立 --help。

运行 `ShadowBuster.exe --cli preset --help` 管理桌面的九个预设槽，处理时传 `--preset-slot N`。用 `--cli cache info` 查询缓存，`--cli cache capacity GIB` 设置容量，`--cli cache clear` 清理处理结果。预设槽独立于处理结果。
