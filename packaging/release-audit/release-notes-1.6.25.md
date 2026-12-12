# ShadowBuster v1.6.25

Windows 版现支持 Shadow Manager 安装自检与便携分发。独立安装仍使用下方的 Setup EXE。已安装的 GPU 环境 1.6.11 可继续使用。

## Windows x64 验收

- 安装后运行 `--shadow-self-test --json`，六项检查均通过，版本为 1.6.25。缺少运行时的外壳会返回失败，避免误报安装成功。
- 冻结界面、QtWebEngine、QWebChannel 和两个 ZL 插件通过验证。1,013 个关键文件的 SHA-256 均匹配。四轨、六轨模型在禁止联网的探针中加载成功。
- 使用内置 CPU 运行时完成 4 秒立体声测试音的六轨处理、母带导出和质量报告回读。
- 全量回归通过 889 项及 29 项子测试，另有 7 个前端回归脚本通过。1 项历史实验因缺少本地音频跳过，Matchering 产生 1 条 SciPy 接口弃用警告。

## 下载与校验

独立安装包 `ShadowBuster-Setup-1.6.25.exe`，885,829,897 字节。

SHA-256 `0476ef03bac9df430604c993c66c78b2a5fd964b50d10f6009c0b9d8049150bb`。

`shadow-release.json` 和 ZIP 分卷供 Shadow Manager 使用。所有附件的校验值见 `SHA256SUMS.txt`。
