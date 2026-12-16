# ShadowBuster 正式交付与 Manager 回归

<!-- starcode:plan-baseline:start -->
繁星已批准本地受管实施。基线为 f614ab7（1.6.25）。本次新增回归与交付约束，历史提交保留原状。所有代码变更都须走正式 workflow，取消 Solo 豁免。

## TODO 与验收

- [ ] AC-1 安装 Claude Code，核对 Codex 和 Claude 各五个模式。通过项目入口复用便携 CLI，按 Git 源文件映射 PROJECT.md、PROGRESS.md、README.md 等原文，排除包装暂存、构建和外部运行时。核对 Python、PySide6、QtWebEngine 与 Web UI。上游原生限制单列。
- [ ] AC-2 按 docs/modules/cli-runtime-packaging.md 和 shadow_probe.py 的契约补 Manager 自检回归，在隔离解释器下跑真实 pytest、核验报告与分发测试。
- [ ] AC-3 沿用 ui/index.html 和 ui/app.js。对桌面工作台首屏、打开设置两态实测 KFL 和 PNG，检查对话框可见性、焦点与遮挡。浏览器测试不冒充 Qt 原生运行。
- [ ] AC-4 增加 CI 和本地合并门禁，验证缺证、过期与成功路径。独立代理复审完整差异，针对发现修复复验，绑定最终 HEAD 提交 proof，check 通过后 complete。

## 边界

实施范围为本计划、项目入口和双平台技能、CLI 管理的适配器及画像、项目根文档与进度数据、starcode.cmd、tools/starcode*.py、pytest.ini、Manager 和治理测试、tests/kfl/、.githooks/ 与 .github/workflows/starcode.yml。依赖本机 Starcode、KFL、浏览器和 Python 测试环境。原始证据只存本地。无待决需求。不改业务版本、其他项目、上游 CLI、打包暂存和产物，不推送。
<!-- starcode:plan-baseline:end -->

<!-- starcode:delivery-record:start -->
<!-- starcode:delivery-record:end -->
