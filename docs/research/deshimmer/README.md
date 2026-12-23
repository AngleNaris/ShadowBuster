# 中高频尖峰抑制配对实验

<!-- starcode:plan-baseline:start -->
繁星批准在 dfadf46 的音频基线上开展离线实验。按 docs/modules/dsp-pipeline.md 的差值叠加契约和 audio_metrics.py 的测量口径执行。仅写 experiments/deshimmer/、tests/test_deshimmer*.py 与 docs/research/deshimmer/。依赖现有 NumPy、SciPy、SoundFile 与响度测量环境。无待决需求。

## TODO 与验收

- [ ] AC-1 固定种子生成 24 个独立编曲片段，每段 6 秒，44.1 kHz 立体声，含干净分轨、配对退化和已知事件窗口，按片段对半留出。
- [ ] AC-2 用原自适应降噪及补偿链作基线，比较频带衰减、简单局部削峰和 2/3/6 dB 动态保护。交叉验证 other 差值、全混、联动与独立声道、限深和零强度。模块默认旁路，不接产品。
- [ ] AC-3 逐段导出 CSV、图、试听和差分，核查响度、峰值、单声道、瞬态、负例损伤、资源和复跑。窄峰突出度中位改善 ≥2 dB 且干净 5–8 kHz 绝对能量变化中位 ≤0.5 dB 为筛选目标，未通过照实报告。执行 pytest、受管探针、独立复审及本地提交。

不引入外部素材、模型、生产参数修改、界面、远程发布。WAV 仅存本地，由脚本复现。客观指标不代替主观验收。
<!-- starcode:plan-baseline:end -->

<!-- starcode:delivery-record:start -->
Task: local:01MAGR1H7PRD71EFRJRS0XT0MC
Plan version: 2
Review: stale
Verification: stale

Next: finish relevant verification, then review the complete module.
<!-- starcode:delivery-record:end -->
