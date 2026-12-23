# 高频降噪面板与独立母带默认抑制金属声

<!-- starcode:plan-baseline:start -->
基线 3bf538b。繁星批准默认启用，确认“声场那块关闭就停用”。新默认输出可能变化。CLI 显式 off 可恢复。无待决事项。

## TODO 和验证

- [ ] AC-1 复用既有独立母带、真峰保护与参考回退。接通默认 mix6 和显式 off，保留母带旁路与旧引擎兼容，验证三曲、缓存、报告和预设优先级。
- [ ] AC-2 高频降噪行就地添加「抑制金属声」开关。声场或母带关闭时暂停并保留偏好。记忆、恢复默认、共享预设、任务与文案联动。离屏重建并用原生桌面窗口实际操作，保留 PNG。
- [ ] 按 docs/CLI.md、docs/modules/mastering-engine.md 和 docs/modules/ui-workbench.md 契约跑全量及受管测试、KFL、独立复审和 proof，本地提交后 check、complete。不发版、不推送、不改动原曲或旧成品，不改实时草稿算法。

## KFL 视觉合同

Change / Inherit。沿用桌面工作台中 03 声场面板、既有开关轨道、色板与键盘焦点，标题和数值不动。中文常驻名称，悬停解释听感，保留百分比独立调节。以旧版桌面首屏和 docs/modules/ui-workbench.md 为基准。ALN-21、REU、INT、CON-6、VER-1 要求验证 840×600 与常用尺寸，覆盖开、关、悬停、键盘、旁路禁用、预设恢复。检查整屏与三倍局部。截图和结论见 docs/review-shots/deshimmer-gui-20261223/。项目进度页仅由 starcode 同步。

## 写入范围

- `docs/research/deshimmer/gui-default.md`
- `docs/research/deshimmer/real-mix6.md`
- `docs/research/deshimmer/report.md`
- `docs/modules/mastering-engine.md`
- `docs/modules/ui-workbench.md`
- `docs/CLI.md`
- `docs/review-shots/deshimmer-gui-20261223/**`
- `ui/app.js`
- `ui/style.css`
- `ui/index.html`
- `panel_params.py`
- `processing_cli.py`
- `studio_backend.py`
- `mastering/__init__.py`
- `mastering/__main__.py`
- `mastering/pipeline.py`
- `tests/test_deshimmer*.py`
- `tests/test_ui_presets.py`
- `tests/test_ui_param_mapping.py`
- `tests/test_default_source.py`
- `tests/test_reference_mastering.py`
- `tests/test_mastering*.py`
- `tests/kfl/deshimmer.json`
- `tests/deshimmer_gui.mjs`
- `项目进度.html`
<!-- starcode:plan-baseline:end -->

<!-- starcode:delivery-record:start -->
Task: local:01MAGX5HACTV3GWHH5S7MPYJGR
Plan version: 2
Review: passed
Verification: passed

Reviewer declaration: independent
Direction: 繁星决定独立母带默认启用抑制金属声，声场或母带旁路时暂停并保留选择。CLI 明确覆盖可回退，实时草稿不变。
Correctness: 独立审阅代码与离屏成品，复核旧槽位、显式关闭、母带缓存隔离、参考回退、旁路和量化真峰。三曲复测和桌面、CLI 两档文件逐字节一致。
Proportionality: 复用已验证的滤波、真峰复核与开关、槽位，不增加模型或强度参数。缓存测试旁路分轨，实际桌面另用真实分轨验证。
Next: 提交本地变更，按最终提交核对各组件和状态的测试、KFL 与独立证明。不推送。
- AC-1: met — tests/test_deshimmer_mastering.py 和 docs/research/deshimmer/real-mix6.md。三曲 auto=mix6，autoOff=off=legacy，回读真峰均低于 −1.019 dBTP，实测参考回退、缓存与强制超限回调。
- AC-2: met — tests/deshimmer_gui.mjs 与 docs/review-shots/deshimmer-gui-20261223/。GUI 两档与槽位 CLI 的 WAV 分别同哈希。键盘、双击、保存恢复、重载和旁路通过，840×600 命中，1250×840 四态及 1440×900 KFL 三态无重叠。
- AC-1: automated=passed(surface=component); manual=n/a; Executed argv in project root; captured exit code 0.
- AC-2: automated=passed(surface=component); manual=n/a; Executed argv in project root; captured exit code 0.
<!-- starcode:delivery-record:end -->
