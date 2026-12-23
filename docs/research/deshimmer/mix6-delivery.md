# 实曲差分验证与独立母带 mix6 开关

<!-- starcode:plan-baseline:start -->
目标为记录繁星对第二首的差分评价，复核三曲，按用户批准先接 CLI，保持 GUI、旧引擎和默认输出。基线 research/deshimmer-paired @ 086ac06。无待决项。

## TODO 与验收

- [ ] AC-1 用原 filter.py 与 run.py 在第一首 FIX、第二首试听基线、第三首无损母带上测量差分相对能量与集中度、尖峰和起音变化，记录局部试听窗口。分开列出合成真值、实曲数值和繁星原话，验证能量分散与集中的区分，单独提交研究记录。
- [ ] AC-2 沿用 docs/CLI.md、docs/modules/dsp-pipeline.md 与 mastering/pipeline.py 的调用契约。独立母带限幅后、量化前应用原 5–8 kHz 联动保护算法。命令行 --deshimmer off|mix6 默认 off，后端透传、缓存隔离，启用才出报告。检查参考回退路径、真峰上限与回读，拒绝不兼容模式。测试省略和关闭结果一致、开启有效及声道帧数，单独提交正式链。
- [ ] 运行 pytest、probe-tests、独立复审及专属会话 proof，再 check 与 complete。全程本地，不动原歌及旧试听包，不推送。保留未通过项。

## 文件范围

- `docs/research/deshimmer/mix6-delivery.md`
- `docs/research/deshimmer/report.md`
- `docs/research/deshimmer/real-mix6.md`
- `docs/research/deshimmer/real-mix6.csv`
- `experiments/deshimmer/real.py`
- `experiments/deshimmer/filter.py`
- `tests/test_deshimmer*.py`
- `processing_cli.py`
- `studio_backend.py`
- `mastering/__main__.py`
- `mastering/pipeline.py`
- `mastering/deshimmer.py`
- `mastering/finalizer.py`
- `docs/CLI.md`
- `docs/modules/mastering-engine.md`
- `项目进度.html`

仅使用既有依赖，项目进度页仅由 starcode 同步。原音频、已有输出、GUI 和发布均不在写入范围。
<!-- starcode:plan-baseline:end -->

<!-- starcode:delivery-record:start -->
Task: local:01MAGVFPMXN6MMDWDQWZKXPMDP
Plan version: 2
Review: passed
Verification: passed

Reviewer declaration: independent
Direction: 复审 b25e814 起 16 个文件。按批准范围分别交付差分证据与正式可选链，保留 GUI 和旧默认。
Correctness: 原算法共用。后置处理覆盖参考及回退，保持声道和帧数，超限回调并复测。第二首 02:21 起 12 秒实跑 CLI 独立母带，两版 529200 帧、真峰均约 −1.02 dBTP。
Proportionality: 复用既有 STFT、旁车和回测，仅新增关闭或 mix6 选择。分块计算降低长音频内存。
Next: 提交独立母带接入，按最终 HEAD 运行受管探针与专属复审会话 proof。
- AC-1: met — real.py、real-mix6.csv/md 与 test_deshimmer_real.py 区分合成门槛、繁星差分反馈，三曲 90% 能量覆盖 3.69/6.22/3.36% 帧，未当作盲听。
- AC-2: met — test_deshimmer_mastering.py 验证省略和 off 字节一致、开启生效、冲突拒绝、缓存与参考回退、真峰回读。三曲分块误差与独立 17 帧尾块复测均为零。第二首回调 −0.05462 dB。
- AC-1: automated=passed(surface=component); manual=n/a; Executed argv in project root; captured exit code 0.
- AC-2: automated=passed(surface=component); manual=n/a; Executed argv in project root; captured exit code 0.
<!-- starcode:delivery-record:end -->
