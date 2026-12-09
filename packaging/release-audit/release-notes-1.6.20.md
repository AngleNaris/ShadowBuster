# ShadowBuster v1.6.20

- 人声和分轨降噪支持高频损失补偿。40% 降噪强度下，合成对照样本活跃段在 8–12 kHz 回补 1.02 dB，12–16 kHz 回补 1.06 dB。0% 逐样本直通。
- 修复工作台参数重启后的单位换算、推子键盘步进、拖入输出目录后的预览刷新，以及弹窗关闭后的焦点恢复。优化小窗口布局与深浅色界面。
- Windows 写入处理缓存时，遇到瞬时 WinError 5 最多重试四次。GPU 环境沿用 1.6.11。

## Windows x64 验证

全套测试使用安装包内的 FFmpeg，结果为 `855 passed, 1 skipped, 1 warning, 29 subtests passed`。一项历史实验缺少本地音频，按原用例跳过。首次使用宿主旧 FFmpeg 时，响亮档回读失败；切换至内置 FFmpeg 后通过。

本机从 1.6.18 覆盖升级，安装登记、实际 GUI 和 QWebChannel 桥接均报告 1.6.20。已核对 1,012 项运行时文件的 SHA-256，并通过安装后的 DSP、依赖导入及 ZL Compressor / Limiter VST3 渲染探针。

## 安装包校验

`ShadowBuster-Setup-1.6.20.exe`，885,575,853 字节。

SHA-256 `9b0d03272a3be9105a99b6dbfce71e094496e7724013b8b55180e8917ddcb050`。
