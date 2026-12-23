# ShadowBuster 1.6.26 Windows 发布

<!-- starcode:plan-baseline:start -->
繁星已看过桌面实拍并授权按既有流程发布。基线 21a889a，包含 3bf538b。按 docs/BUILD.md 和 docs/modules/cli-runtime-packaging.md 执行，沿用 docs/research/deshimmer/gui-default.md 的行为契约。无待决事项。

## TODO

- [ ] AC-1 同步应用和安装器版本，保留 GPU 1.6.11。全量 pytest 与前端回归，检查默认 mix6、CLI off 原链、旁路、缓存和预设。
- [ ] AC-2 低并发隔离重建 PyInstaller 外壳、CPU 运行时和 Inno 安装包。验证冻结 GUI、桥接、开关两态及旁路恢复、保存、导出、质量报告、真峰、插件和自检。保留本地实拍和日志，更新说明、大小和 SHA-256。
- [ ] 独立复审。按最终提交验证 Manager 清单、分卷、解压、自检和离线模型。完成受管探针、独立 proof、check、complete 和 gate 后推候选分支和标签，发布 GitHub 附件，回下载核验并检查稳定目录。外部发布结果单独回报。

写入范围为 `docs/release-1.6.26.md`、`studio_backend.py`、`packaging/installer.iss`、`packaging/release-audit/release-notes-1.6.26.md`、`README.md`、`PROJECT.md`、`PROGRESS.md`、`项目进度.html`。进度页仅由 starcode 同步。产物与本地证据留在忽略目录。不更改算法、界面、用户素材、其他产品或远端主分支。
<!-- starcode:plan-baseline:end -->

<!-- starcode:delivery-record:start -->
<!-- starcode:delivery-record:end -->
