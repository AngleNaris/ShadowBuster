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
Task: local:01M9ZVCMKA7BH5NBSN0Z5XVM48
Plan version: 2
Review: passed
Verification: passed

Reviewer declaration: independent
Direction: 从 f614ab7 审查 20 个变更文件。双入口、五模式、项目导航、工作流规则与交付回归均在计划边界内，未改产品逻辑或追认历史。
Correctness: 独立复跑 15 项回归。核对 Manager 实际入口与报告、浏览器两态实图、门禁对缺失与过期证据的拒绝。CI 需要维护者批准候选 SHA 和设置必需检查，未实跑远端。
Proportionality: 沿用宿主 CLI、pytest 和既有 UI。项目画像和映射由项目入口补充，原生扫描限制已披露。
Next: 同步并提交，针对最终 HEAD 执行受管探针，核对独立 proof 后再 check 和 complete。
- AC-1: met — AGENTS.md、CLAUDE.md 与两套 skills 均 ready，starcode.cmd project-map 含 108 份文档，三份根文档均列为入口。
- AC-2: met — pytest.ini 和 tests/test_manager_release.py 验证隔离导入、真实版本进程输出和文件一致、运行时缺失与归档分片。原生 pytest 探针试跑成功，最终回执另由 proof 复核。
- AC-3: met — tests/kfl/settings.json 与 KFL 01055b42 两态五项断言通过，目检设置完整且无遮挡。未声称验证 Qt 桥、GPU 数据或内部选项。
- AC-4: met — 实测 .githooks/pre-push 拦截未完成任务，.github/workflows/starcode.yml 批准脚本对缺失、旧 SHA 和匹配候选返回 1、1、0。CI 为维护者声明，非外部签名。
- AC-1: automated=passed(surface=component); manual=n/a; Executed argv in project root; captured exit code 0.
- AC-2: automated=passed(surface=component); manual=n/a; Executed argv in project root; captured exit code 0.
- AC-3: automated=passed(surface=browser); manual=passed(surface=manual_observation); Executed argv in project root; captured exit code 0.
- AC-4: automated=passed(surface=component); manual=n/a; Executed argv in project root; captured exit code 0.
<!-- starcode:delivery-record:end -->
