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
Review: passed
Verification: passed

Reviewer declaration: independent
Direction: 从 ff5ebbd 起独立核对 10 个文件，全部在离线实验范围，未改产品入口或默认输出。
Correctness: 核对 adaptive_all、工作分轨差值、轨迹评分及 672 行结果，抽查报告三组 WAV 还原误差小于 1e-9。留出通过未被当作全体达标。
Proportionality: 复用原测量与既有依赖，不增模型和 UI，主观听感及实曲泛化保留为限制。
Next: 提交实验与报告，用最终 HEAD 做受管测试和专属审查会话 proof。
- AC-1: met — corpus.py 固定种子生成 24 对真值和退化样本，按 id 分组 12+12。
- AC-2: met — filter.py 与 run.py 覆盖 14 条件，含旁路、联动、限深和 other 路由。tests/test_deshimmer.py 九项通过。
- AC-3: met — 核对 1248 个 WAV 与 metrics.csv、summary.csv、comparison.svg，独立重算 mix6 全体 2.217/0.522 dB，13 漂移段 SNR 25.804 dB。
- AC-1: automated=passed(surface=component); manual=n/a; Executed argv in project root; captured exit code 0.
- AC-2: automated=passed(surface=component); manual=n/a; Executed argv in project root; captured exit code 0.
- AC-3: automated=passed(surface=component); manual=n/a; Executed argv in project root; captured exit code 0.
<!-- starcode:delivery-record:end -->
