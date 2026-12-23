# ShadowBuster 1.6.26 Windows 发布

<!-- starcode:plan-baseline:start -->
繁星已看过桌面实拍并授权按既有流程发布。基线 21a889a，包含 3bf538b。按 docs/BUILD.md 和 docs/modules/cli-runtime-packaging.md 执行，沿用 docs/research/deshimmer/gui-default.md 的行为契约。无待决事项。

## TODO

- [ ] AC-1 同步应用和安装器版本，保留 GPU 1.6.11。修复 tests/bass_auto_clarity_toggle.cjs 缺失的开关上下文，执行全量 pytest 与前端回归，检查默认 mix6、CLI off 原链、旁路、缓存和预设。
- [ ] AC-2 低并发隔离重建 PyInstaller 外壳、CPU 运行时和 Inno 安装包。验证冻结 GUI、桥接、开关两态及旁路恢复、保存、导出、质量报告、真峰、插件和自检。保留本地实拍和日志，更新说明、大小和 SHA-256。
- [ ] 独立复审。按最终提交验证 Manager 清单、分卷、解压、自检和离线模型。完成受管探针、独立 proof、check、complete 和 gate 后推候选分支和标签，发布 GitHub 附件，回下载核验并检查稳定目录。外部发布结果单独回报。

写入范围为 `docs/release-1.6.26.md`、`studio_backend.py`、`packaging/installer.iss`、`packaging/release-audit/release-notes-1.6.26.md`、`README.md`、`PROJECT.md`、`PROGRESS.md`、`tests/bass_auto_clarity_toggle.cjs`、`项目进度.html`。进度页仅由 starcode 同步。产物与本地证据留在忽略目录。不更改算法、界面、用户素材、其他产品或远端主分支。
<!-- starcode:plan-baseline:end -->

<!-- starcode:delivery-record:start -->
Task: local:01MAH56TJHSH2SPJNT4YDQ4P68
Plan version: 3
Review: passed
Verification: passed

Reviewer declaration: independent
Direction: 自 21a889a 完整审查八个文件。应用与安装器同步至 1.6.26，测试修复和发布文档符合已确认范围。未更改 DSP、桌面逻辑或 GPU 版本。
Correctness: 核对构建输入、桌面与 CLI 调用链和安装实证。独立复算安装包大小和 SHA-256，比较两档 WAV 及旧链样本，目检开关和紧凑布局。未发现需修复项。
Proportionality: 仅补足测试缺失的开关上下文，保留低频原断言，新增暂停及恢复检查。沿用现有分发流程。
Next: 提交后验证 Manager 分卷、清单、解压自检和离线模型，绑定最终提交完成探针与证明。门禁通过后发布并回验公开附件和稳定目录。
- AC-1: met — tests/bass_auto_clarity_toggle.cjs 独立复跑通过。pytest.log 有 917 项、29 项子测试通过，1 项缺素材跳过及 1 条弃用警告。七份前端重跑日志通过。cli-verification.log 与 WAV 复核确认 off 复现原链、槽位结果一致。
- AC-2: met — release-1626 下外壳、运行时、安装日志及自检对应 1.6.26，两个 ZL 插件及 1014 个关键文件通过。desktop 和 compact 实拍、旁路恢复、保存和重载符合预期。两档桌面与 CLI 成品各自相同，192 kHz 真峰低于 −1 dBTP。安装包校验值与发布说明一致。
- AC-1: automated=passed(surface=component); manual=n/a; Executed argv in project root; captured exit code 0.
- AC-2: automated=n/a; manual=passed(surface=manual_observation); 在全新目录重建并静默安装 1.6.26，Qt 6.11.2 离屏桥接、ZL 两插件、六项自检与 1014 项 SHA-256 校验通过。desktop/shots 和 compact/shots 目检开关位置和禁用态。桌面脚本实操声场与母带旁路恢复、槽位、重载及两档导出。独立 CLI 的 off 与旧样本相同，槽位和显式两档均与桌面对应 WAV 相同，192 kHz 回读低于 −1 dBTP。详见本地 release-1626 证据与发布审计。
<!-- starcode:delivery-record:end -->
