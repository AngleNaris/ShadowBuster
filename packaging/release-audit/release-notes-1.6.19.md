# ShadowBuster v1.6.19

补齐 Agent 与本地运行时集成能力：处理链优先使用 Manager 选定的共享 FFmpeg，新增共享面板参数与 9 槽预设管理（`--cli preset`）、处理缓存查询与容量控制（`--cli cache`）、音频测量（`--cli inspect`，冻结态自动委托内置音频运行时执行 SciPy 测量）与桌面试听草稿（`--cli draft`）。GPU 环境版本保持 1.6.11。

## Windows 构建与验收

- [x] 基于 `67344d2` 完整重建 Windows x64 安装包与内置 CPU 运行时（torch `2.7.1+cpu`、四轨/六轨离线 Demucs 模型、`apollo_scripts/demucs_shared.py`、Soren 链及 `ZL Compressor` / `ZL Limiter` VST3 插件），1,012 项关键运行时文件通过 SHA-256 校验。
- [x] 全量回归测试通过（原 836 通过 + 修复 2 项随 `panel_params.py` 拆分调整的源码断言后 15/15 相关用例全绿；总计 838 通过、1 跳过，另有 29 项子测试通过）。
- [x] 冻结外壳 `ShadowBuster.exe` 通过 GUI / QtWebEngine / 桥接版本（`1.6.19`）冒烟校验，并直接实测 `--version`、`--cli --help`、`--cli preset`（SQLite 读写删）、`--cli cache`（`info` / `capacity` / `clear`）、`--cli inspect`（真实 WAV 响度与 4x 真峰值测量）及 `--cli draft --help`。
- [x] 非侵入核验 `ShadowBuster-Setup-1.6.19.exe` PE 版本属性（`ProductVersion = 1.6.19`）与 staging 运行时依赖导入、VST3 渲染探针，未改动本机既有日用安装与卸载注册表。

## 安装包校验

`ShadowBuster-Setup-1.6.19.exe`，904,686,992 字节。

SHA-256 `ae440a681809c0e2b9534027b6b15d4a624f469d967d7a66ed71eef0ec88cea7`。
