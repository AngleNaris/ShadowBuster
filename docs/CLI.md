<!-- starcode:context-document
{
  "schemaVersion": 1,
  "id": "cli-reference",
  "title": "ShadowBuster CLI 与 DSP 行为演进参考",
  "applicability": {
    "modules": ["cli-reference", "cli", "dsp-pipeline"],
    "paths": ["processing_cli.py", "studio_backend.py", "apollo_scripts/*.py", "mastering/*.py"]
  },
  "dependsOn": ["dsp-pipeline", "mastering-engine"],
  "sections": [
    {
      "id": "cli-entry-and-mastering",
      "title": "CLI 入口、参考音频与母带验证",
      "global": true
    },
    {
      "id": "dsp-behaviors",
      "title": "低频、声场、降噪、人声与六轨增强语义",
      "global": false
    },
    {
      "id": "cache-sidecar-and-format",
      "title": "处理缓存、母带旁车、内部格式与无风格母带",
      "global": false
    }
  ]
}
-->

<!-- starcode:section cli-entry-and-mastering -->
# CLI 与 Bass 自动清晰度

## 入口与发行版

源码：`python main.py --cli --help`，或 `python processing_cli.py --help`。
重新通过 `ShadowBuster.spec` 打包后：`ShadowBuster.exe --cli ...`。CLI 分支在导入 Qt 前执行，不启动窗口；静态 import 会被 PyInstaller 收集，无需单独复制 processing_cli.py。

v1.6.6 起发行版包含该入口。旧发行版 EXE 不具备该入口；源码修改不会自动更新已安装程序，需要安装新版。
运行需要完整配套 runtime 和模型，与 GUI 相同。Agent 可启动进程、等待退出并读取 JSON，不需要点击界面。无控制台 EXE 不保证终端可见输出，应使用 `--result-json`。

```powershell
$arguments = '--cli -i "<AUDIO_DIR>/song.wav" -o "<OUTPUT_DIR>/processed" --bass-auto-clarity --sub-db 4 --punch-db 2 --result-json "<OUTPUT_DIR>/run-001.json"'
$p = Start-Process -FilePath '<INSTALL_DIR>/ShadowBuster.exe' -ArgumentList $arguments -Wait -PassThru
$p.ExitCode
Get-Content -Raw -Encoding UTF8 '<OUTPUT_DIR>/run-001.json'
```

将 EXE 路径替换为实际安装路径。`--input` 可以重复提供；同名输出冲突会拒绝。默认拒绝已有同名成品。使用 `--overwrite` 允许继续处理，保留旧文件并自动追加 `_v2`、`_v3` 等版本号，以结果 JSON 的 output 为准。结果 JSON 必须是新路径，避免覆盖旧报告。运行成功退出 0；处理/文件错误退出 1；参数解析错误退出 2（解析错误不生成 JSON）。JSON 包含 status、exit_code、outputs、error。

`--cpu` 使用 CPU，默认 cuda。主要旋钮与 UI 范围一致：Sub 0–12dB，Punch 0–10dB，sat/trans/space-wet/space-denoise 0–1，space-width-db 0–12dB。默认母带 style-mode=off（UI 无风格），默认 space-wet=.6、space-denoise=.2。**低频默认值经两轮听音校准定版（2026-09-17）**：`--sub-db 2 --punch-db 3 --trans 0.4 --sat 0.2`（此前 6/2/0.3/0.3；sub 6/9 被判低频偏多，弹性档 rc1e 在真实歌曲上最好，记录见 `listening_pack/ROUND1_RESULTS.md` / `ROUND2_RESULTS.md`）。三旋钮派生的 Kick/Bass 侧链默认 0.5、auto-clarity 授权 1.0（u_low=1.0）。`--loudness loud` 在独立母带路径采用 C+。`--style-mode styled` 时 `--style-blend` 是风格处理强度（0–1，默认 0.85）：0 不施加风格处理，1 完整风格处理；它是处理强度而非波形比例，100%（1.0）与旧版"末端干湿混合"的实现不再位级一致。off / eq_only 忽略该强度；eq_only 的 EQ 与强度相互独立。`--help` 列出完整参数。bypass 不跳过分轨阶段，仅当低频/鼓/声场/人声四个分轨消费阶段全部旁路时才自动跳过分轨（此时分轨产物无人消费）。旁路 Lew 时输入若探测到非 44.1kHz 采样率，会先统一重采样为 44.1kHz 再进入后续阶段（Soren 母带只接受 44.1k；已是 44.1k 不重编码；六个阶段全部旁路时逐字节透传）。

## 参考音频与响度（§10.4 契约，v1.6.10）

当前开发版（批次 C）：`--reference <文件>` 在未显式指定 `--style-mode` 时自动启用用户参考；显式 off 忽略参考。Matchering 只提供音色方向，不覆盖用户响度，也不读取流派 profile。`--style-blend` 缩放共同音色修正（上限 ±3 dB），0 跳过参考分析；保护可能减弱或拒绝匹配，实际采用强度见旁车 `reference.accepted_strength`。最终限幅后保护失败会完整回退到同 EQ/声场/响度的无参考基线，因此实际采用强度不保证单调。参考缺失或依赖错误明确报错；过短、静音等不可用参考记录原因并回退。

## 母带验证与试听

**抑制金属声默认开启**　独立母带默认使用 `mix6`，新导出的音频可能改变。关闭用 `python processing_cli.py -i input.wav -o new-output --deshimmer off`，`python -m mastering` 同样支持。直接指定 `--deshimmer mix6` 可明确开启。

独立母带（无风格、仅 EQ、用户参考）在限幅后、PCM24 量化前，对全混 5–8 kHz 作双声道联动保护削峰，局部阈值 10 dB，单格最多衰减 6 dB。仅提供 off / mix6 两档。旁路 soren 或使用无用户参考的旧 styled 引擎时，显式启用会报错。开启时，母带旁车用 `deshimmer.trim_db` 记录削峰后为满足真峰上限所作的整体回调，质量报告的 `processing.deshimmer` 记录本次实际模式。两档的母带缓存分开。

桌面「声场 → 高频降噪 → 抑制金属声」和共享槽位使用同一选择。旧槽位缺字段按开启处理。关闭声场或母带会暂停，保留原选择。CLI 读取槽位时从参考和 EQ 派生母带路径，显式选项优先。只写 `--bypass reshape` 时默认暂停，若要单独处理母带可另加 `--deshimmer mix6`。实曲听感边界见[三曲复测](research/deshimmer/real-mix6.md)。

独立母带支持 `--density-scope`。用 `global` 对整段声音做宽带压缩，或用逗号组合 `low`（120 Hz 以下）、`mid`（120 Hz–2 kHz）、`high`（2 kHz 以上，内部以 10 kHz 再分段）。例如 `--density light --density-scope low,high` 仅对低频和高频施加轻压缩。`none` 跳过密度压缩。CLI 省略范围时沿用旧版各频段独立压缩。新面板首次使用时选中全局，旧面板和旧预设加载为低、中、高全选。

独立母带在参考匹配、EQ 和压缩之前自动检查 200–600 Hz 和 2–5.5 kHz。当一个窄峰比邻近频率突出、在同一频率持续或反复出现，并且缺少相关乐音泛音的证据时，才轻削这一处。密度档位和压缩范围均不影响检测。默认修复强度为 0.6，窄峰最多削减 1.5 dB。CLI 可用 `--resonance-amount 0` 完全关闭，或在 0–1 内指定强度。母带报告的 `resonance.bands` 记录各段的最大削减量和峰值的大致频率 `peak_hz`。

将 `lew,bass,drums,reshape,vocals` 全部旁路而保留 `soren`，表示原曲直接进入母带（必要时重采样），不代表重跑了前三个上游处理环节。比较风格强度应使用相同母带输入、相同响度档和 EQ；不能把与历史完整流水线成品的差异全部归因于母带。

独立母带的 `loud` 档采用 C+，整曲目标为 −8 至 −6 LUFS，先在区间低端收敛。以原曲的 3 秒短时响度识别柔和段，限制器前按比例少抬最多 2 dB，并保留至少 65% 的正增益。ZL Limiter 0.0.1 以 4× 过采样和立体声全联动运行，限幅后柔和段最多再少抬 0.5 dB。PCM24 成品用 FFmpeg 在 192 kHz 回读验证 −0.5 dBTP 上限。若在有界增益内未进入目标区间，旁车和进度日志记录实测结果及状态。

GUI 和本 CLI 自动传入原始输入供段落识别。直接使用 `python -m mastering` 可传 `--section-source <原曲>`。省略该参数或时长无法对齐时，段落曲线取自母带前输入。旧预置风格的兼容入口继续使用 Soren 的流派配置。

「响亮」档启用密度时，以对齐的鼓分轨识别强击打，在压缩后、限幅前于约 30 ms 起音窗口混回最多 15% 的压缩差值。保护频带为 42–125 Hz 和 1.8–6.2 kHz。GUI 和本 CLI 自动传入现有分轨，独立母带命令可用 `--drums-source <鼓分轨 WAV>` 指定。旁路鼓阶段、关闭密度或缺少对齐鼓分轨时使用普通 C+，旁车的 `drum_attack` 字段记录是否应用及原因。

<!-- starcode:section dsp-behaviors -->
## Sub 低架标定（v1.6.10，规格 §6.2）

`--sub-db` 的语义是**低频渐近增益请求**（10Hz 处实测精确等于请求值），由 65Hz 低架实现；65Hz 处约等于请求值的一半（dB 域中点），100Hz 仅 +0.92dB（6dB 请求）、200Hz 起透明——与鼓身 bell（90Hz）重叠有界，两个旋钮不作用在同一频段。转折带随请求展宽："30–60Hz 全部拿到标示增益"不成立（20Hz 在 12dB 请求下实测 +11.88）。0dB 精确逐样本恒等；静默/无活动段不被放大（活动门只冻结新增差值，功率域左右联动，反相低频不被误判为无活动）。50/65/80Hz 候选对比与实测数据见 `docs/analysis/sub_shelf_calibration_20260917.md`；选型是工程标定结果，听感验收（§6.7 四类素材）未做。

## 自动清晰度

自动清晰在应用内恒开（发闷必然有害；有界且有置信度门控）。CLI `--bass-auto-clarity` 为 opt-in（后端默认关，与 GUI 行为的差异是有意的：命令行保留完全显式的处理语义）。开启后先对整首 Bass 分轨做一次联动频谱分析，再在 Sub/饱和前施加约 285Hz 的低中频削减和 800Hz 的清晰度提升。左右声道使用相同 EQ，分析平均声道功率而非相加波形。

**v1.6.10 起深度由低频协调授权缩放**（开发规格 v2 §6.3/§6.4）：`u_low = clip(max(sub/4, punch/3, trans/0.5, sat/0.4), 0, 1)`，泥浊削减上限 `1.5×u_low dB`（满授权 −1.5dB，较旧固定 −2dB 收紧到共享预算内），清晰度提升同比例缩放。`--clarity-auth`（0–1）可显式覆盖授权；缺省由 DSP 按四个低频参数自算，GUI 由映射层按当前旋钮派生。**四个低频旋钮全零 → 授权 0 → 增益 (0,0) 精确恒等**（不存在不可关闭的暗中去掩蔽）。Kick/Bass 侧链量同样由 u_low 派生（amount=u_low/2，max-duck=6dB 时理论最大 duck=3×u_low dB）。

这是固定规则的保守启发式，不是机器学习音色分类器，也不能保证识别分离串音。静音、纯低频、噪声样频谱和已明亮的合成测试素材不提亮；不生成缺失谐波，不改变 Sub 旋钮含义，不保证所有歌曲更好听。采用全曲固定 EQ，不是逐音符动态自适应。

应用一直将 Punch/瞬态送到 drums 分轨；Bass 的这两个内部参数保持 0 是有意路由，不是 GUI 漏处理。新清晰度开关则已贯通 GUI、CLI、Bass DSP。

## 空间去拥挤（声场强度授权，v1.6.10）

声场滑杆（GUI「声场」/ CLI `--space-wet`，0–1）在 v1.6.10 起具有双重语义（开发规格 v2 §7.2/§7.4）：既缩放声场宽度差值，也作为**空间去拥挤**的强度授权。CLI `--space-amount`（0–1，缺省=--space-wet）可显式解耦两者。

去拥挤只作用于 other 分轨的 200–700Hz：按 100ms 帧评估带内能量相对全曲基准（P25）的持续堆积证据（+3dB 起算、+12dB 满证据、400ms 保持、800ms 缓释），实际衰减 ≤ `1.5×a dB` 且只在有明确证据时动作——整曲均匀拥挤（无局部对比）视为"无明确问题"，不动。与人声去掩蔽划分频段所有权：人声主导区（1.5/3kHz 掩蔽带）的伴奏退让由 vocal_adjust 负责，本模块不重复做第二套 duck。处理顺序：去拥挤差值先入混音基底，宽度再作用于去拥挤后的 other（同一轨串联，非两套独立差值相加）。`a=0` 精确透传；宽度=0、声场>0 时允许轻微去拥挤。诊断（auth/depth_cap/evidence 分位/duck 分位/coverage）写入 reshape 报告 `extra.spatial_unmask`，并进入最终质量报告 `stages.reshape`。

## 高频自适应降噪（Stage3，可选）

默认 `--noise-mode other`（兼容路径）：仅沿用既有的 other 轨 ≥10kHz 噪声地板降噪，`--noise-low-hz` 等新参数不进入处理命令，默认命令的输出行为与旧版一致。要启用 Stage3 自适应降噪需显式传 `--noise-mode adaptive_all`（opt-in）。

adaptive_all 的参数范围：`--noise-low-hz` 8000–20000（默认 8000）、`--noise-high-hz` 8000–22000（默认 20000）、`--noise-max-attenuation-db` 0–6（默认 6）。adaptive_all 要求 low < high；非法模式按参数解析错误退出 2，越界数值或无效频带在处理开始前拒绝（退出 1，错误写入结果 JSON）。`--other-denoise-amount` 在两种模式下都是共同的降噪强度；`--space-wet` 仍只缩放声场宽度——wet=0 且降噪量 >0 时降噪照常执行（与既有行为一致，wet=0 且降噪量=0 才逐字节透传）。

adaptive_all 对可用分轨（drums/other，以及存在的 vocals/bass）分别做置信度门控的高频衰减：仅当频段被判定为稳态噪声地板时才衰减，通道链接、只衰减不增益，衰减上限 = max-attenuation-db × amount，混音级还有能量预算约束（分轨削減叠加不允许把混音抬响）。已知限制：这不是完美的噪声/音乐分类器——不保证噪声被完全去除，也不保证音乐完全不受影响；STFT 窗有泄漏，cut off 不是时间域砖墙；极短素材（<0.75s）与静音段直接跳过。诊断数据（每轨统计与混音预算）写入 reshape 报告的 `extra.noise`，并进入最终 `<成品>.quality.json` 的 `stages` 段；该报告与阶段成品一起缓存，缓存命中同样恢复相同诊断；被旁路或透传的阶段不产生阶段数据，也绝不引用上次运行遗留的报告。本次发布 DSP 代码变更（新增 noise_profile 等）按既有缓存身份语义使旧阶段缓存整体失效一次，属预期行为。

## 人声压缩与空气补偿（默认关闭）

`--vocal-comp-amount`（0–1，默认 0）启用有界宽带人声压缩：阈值取活动窗口电平 P55（只压偏响部分）、表观比约 2.2:1、增益衰减上限 4.5×amount、attack 15ms/release 150ms、立体声联动；宽带增益不改频谱。`--vocal-air-db`（0–3）在 11kHz 高架上给人声只加不削的空气提升；典型用法是镜像补偿母带链 8kHz 高架的 −1.5dB（即传 1.5），使人声空气感穿过母带不丢失。两项都关闭（默认）时人声阶段输出与旧版逐位一致。GUI 下人声压缩默认 0.4、空气补偿自动镜像，无需操作。

人声轨参与自适应降噪：AI 人声的嘶声烙在人声内容里，分离后主要落在 vocals 轨，排除它等于放弃降噪的主要目标。空气感的余量改用**人声轨衰减上限减半**（默认 6dB cap → 人声 3dB）：气声/齿音由瞬态与谐波保护负责（达不到高置信度就不会被削），而确认是稳定嘶声的部分仍会被处理。

## 六轨分离与可选分轨增强

默认 `--demucs-model htdemucs_6s`，GUI 固定使用六轨。CLI 保留显式 `--demucs-model htdemucs` 供旧流程兼容。六轨在声场重塑之后、人声之前按需路由两个有界增强阶段（顺序 guitar → synth）；参数全零时跳过对应阶段。原曲与纯 LEW 重建各自分轨并缓存，重建引导仅按权重混合音频及分轨，不重新推理。

- **synth（合成器/键盘层）= other + piano 两轨求和**：覆盖合成器、铺底、效果器、键盘、钢琴等和声性内容。这是同模型分轨的精确数学合并（同长度、同采样率），用于解决"很多歌没有钢琴、独立 piano 轨常为空"的问题；它不是合成器专用分离器，组内也无法再拆分。
- 每组五个控制（范围即硬上限，全部默认 0=中性位级透传）：`--guitar-*` / `--synth-*` 的 `gain-db`（−6..6，全轨增益）、`mud-cut-db`（0..6，300Hz 泥浊削减）、`presence-db`（0..6，3kHz 存在感高架）、`harsh-cut-db`（0..6，7kHz 毛刺收敛）、`width-db`（0..6，side 宽度，M/S 声道联动）。
- 全部控制只作用于该组的处理差值（delta-add），混音残差照常保留；峰值保护与其他阶段同一约定（−0.5dB 静态缩放，scale 入报告）。注意 synth 组是全频段的，可能含低中频能量；低频可先用 mud-cut 收敛。
- 源分轨缺失时透明降级：透传混音并在阶段报告标记 unavailable/missing_stem（synth 组要求 other 与 piano 都在）；四个分轨消费阶段全部旁路时这两个阶段与分离一起跳过。
- 模型名进入 stem 产物目录与处理缓存身份：`htdemucs` 与 `htdemucs_6s` 的产物不混用，切换模型会使分离及后续阶段缓存重算。诊断进入 `<成品>.quality.json` 的 `stages.guitar` / `stages.synth`，`processing` 段在六轨运行时记录 `demucs_model` 与各组控制。
- 已知限制（能力评估见 docs/analysis/six_stem_eval_20260913.md；未做听感验证，不构成音质宣称）：htdemucs_6s 的混合残差比四轨大约 8–10dB（分解更不完整）；分出的 guitar 可能包含被误标的合成器/弦乐内容——六轨分组不等于乐器隔离。权重（HF 量化约 +53MB）在构建期预置进 runtime hf_home，安装后离线可用。

<!-- starcode:section cache-sidecar-and-format -->
## 处理缓存

应用内提供片段级「预览」（选择 5–45 秒片段按当前面板参数快速渲染试听，正式批处理不做实时试听）。调整参数后需要重新处理或重新渲染预览，再用外部播放器打开成品比较。

GUI 与 CLI 共用处理缓存和容量设置。默认开启，容量上限为 5 GiB；缓存位于 `%LOCALAPPDATA%\ShadowBuster\processing-cache`。设置界面提供关闭及 2 / 5 / 10 / 20 / 50 / 100 GiB 选项，显示已用空间，并支持二次确认后清空。超过容量时优先淘汰较久未使用的阶段结果；降低容量会立即淘汰超额结果，设为 0 会清空阶段结果并关闭缓存。清空不删除原始歌曲或输出目录中的成品。

CLI 的 `--no-cache` 仅对本次运行停用缓存读写，不删除已有缓存。开发与测试可用 `SB_PROCESSING_CACHE_DIR` 指定独立缓存目录。

同一输入通过文件内容 MD5 识别。每个阶段还检查上游结果、参数和算法／运行环境标识；修改后段参数可以复用前段结果，修改上游参数会使受影响的后续缓存失效。引擎源码（Soren_src 的 `*.py`，含 core_decrypted / soren_original）内容参与算法标识：算法更新或 dev runtime 重建后旧缓存自动失效，不会命中旧算法结果。母带统计旁车与母带成品一起缓存，缓存命中同样恢复统计（见下节）。首次处理仍需完整计算；缓存被淘汰或损坏时重新计算。缓存仅用于加速，不提供试听。

## 母带统计旁车

母带成功后，引擎把统计写到母带输出旁的 `<out>.mastering.json`：目标/实测 LUFS、真峰值、`target_status`（met / below_target / above_target）等。该旁车与成品一起进入处理缓存——缓存命中也能恢复统计，不会因命中而丢失指标；统计内容只来自引擎，缺失（母带被旁路、引擎未产出）时一律不生成，也绝不伪造旧缓存的统计。处理成功后统计旁车复制为输出目录里的 `<最终wav>.mastering.json`（成品同名加后缀）；本次运行无统计时会移除同名的过期旁车，避免旧渲染的指标被误读。GUI 既有进度日志会展示目标 LUFS / 实测 LUFS / 达标状态。旁车文件按字节复制，原样保留引擎输出（含 NaN 字面量），不改写、不丢字段。

## 内部音频格式（float32 链路）

内部链路（FFmpeg 中转、Lew 干湿混合、参考人声分离）统一使用 44.1kHz/双声道/32-bit float WAV，16-bit 截断台阶只存在于历史版本；最终量化只发生在母带的 PCM24 输出（含 TPDF dither）。转换后校验采样率/声道/可读性，失败即报错，绝不静默回退 PCM16。全链路旁路仍逐字节透传用户文件；Soren 被旁路时最终产物是内部 float 格式，`quality.json` 的 `processing.output_subtype` 如实记录实际 subtype（不伪装 PCM24）。缓存身份携带 `audio_format` 版本，旧 PCM16 时代的缓存产物不会与本版本混用。

## 中间文件

中间产物（Lew / 分轨 / 各阶段混音、bass/drums/reshape 报告、工作目录内的母带统计旁车）只在本次工作目录生成并随工作目录清理；失败时不复制半成品。成功后输出目录保留成品 WAV 与其统计旁车 `<最终wav>.mastering.json`（见上节）。历史遗留文件不自动删除，仅同名过期统计旁车在本次无统计时移除。

## 2026-09-19 无风格独立母带

`--style-mode off` 已切换到 ShadowBuster 自有终段，不再需要 Soren 资源、genre profile 或参考文件。当时的响度档为 soft −12.30、dynamic −11.14、normal −9.20、loud −6.70 LUFS；目标来自应用配置，不受 `--genre` 或 `--reference` 改变。关闭风格仍执行母带，`--bypass soren` 才旁路整个母带阶段（兼容名称暂时保留）。

输出为 44.1 kHz 立体声 PCM24，TPDF dither 只在输出边界施加；文件回读验证 True Peak ≤ −0.4 dBTP。限制器动态预算不足时允许低于目标，旁车记录实际响度与停止原因。`eq_only` 和用户参考同样使用独立终段；仅无参考的旧 styled 预置风格暂留旧引擎。本轮未重建已安装应用。

默认 adaptive 声场在分轨阶段处理 other、guitar、piano、drums 和 bass。120 Hz 以下保留低频定位，120–240 Hz 平滑过渡，人声轨保留原定位。已有立体声伴奏同相增加侧声，窄中置伴奏可生成侧声，混音的分频相位与能量保护限制最终增量。处理后的工作分轨同步传递；参考/EQ 后不再重复拓宽。宽度诊断见 reshape 报告的 `extra.width.accompaniment`。

DSP v10 以合并前混音的原 Side 为相位参考。预测新增 Side 会令局部侧边下降超过 0.5 dB 时，逐步削弱新增 Side 中相反方向的成分。工作分轨和混音共用同一变换，处理后沿用宽度预算。介入统计位于 `extra.width.local_side_phase`。

### 全局用户 EQ 与风格强度（2026-09-19 补充）

用户 EQ 独立于参考/风格开关。`--style-mode off --eq-profile Bright` 也执行 Bright；参考强度为 0、不可用参考回退或最终保护回退时，均保留用户 EQ。生产管线顺序为分轨空间处理 → 可选参考音色 → 用户 EQ → 密度/响度/峰值；旁路整个母带阶段仍跳过其中的 EQ。

2026-11-05 DSP v7：饱和支路的小信号增益归一为 1，不再隐含抬升低频基波；独立母带限制器采用快/慢恢复组合，80/150 ms 为慢恢复时间，短峰的快速恢复为其四分之一，记忆累积时间为 50 ms。控件及 CLI 参数名保持兼容，旧渲染缓存按引擎身份失效。详见 `docs/analysis/dsp_improvements_20261105.md`。

风格强度只缩放参考/风格处理，不缩放用户 EQ。无风格和 eq_only 时不生效；参考模式中 0 跳过匹配。实际采用量由安全保护限制，以旁车 `reference.requested_strength` / `accepted_strength` 为准，调高请求值可能触发减弱或回退，不能保证所有素材上单调增强。

2026-09-19 启动前复核：旁路 Lew 时，单声道输入也会先统一为双声道（全链路旁路仍逐字节透传）。GUI 的自动人声空气补偿只保留在旧预置风格路径；无风格、用户参考及母带旁路默认不再额外补偿旧 Soren 高频衰减，显式人声空气增益仍有效。
