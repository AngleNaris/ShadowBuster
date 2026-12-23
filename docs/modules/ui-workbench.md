<!-- starcode:context-document
{
  "schemaVersion": 1,
  "id": "ui-workbench",
  "title": "桌面工作台、实时仪表、试听播放器与 KFL 视觉基线规格与契约",
  "applicability": {
    "modules": ["ui-workbench", "ui", "kfl-baseline"],
    "paths": ["main.py", "panel_params.py", "panel_presets.py", "draft_preview.py", "mastering/draft_levels.py", "ui/*"]
  },
  "dependsOn": ["workspace"],
  "sections": [
    {
      "id": "shell-and-bridge",
      "title": "外壳、前后端桥接与共享参数持久化",
      "global": true
    },
    {
      "id": "ui-regions-and-interactions",
      "title": "四大界面区域与交互契约",
      "global": false
    },
    {
      "id": "kfl-visual-baseline",
      "title": "KFL 视觉与交互基线（Inherit 路径）",
      "global": true
    }
  ]
}
-->

<!-- starcode:section shell-and-bridge -->
# 模块规格与契约：桌面工作台、实时仪表、试听播放器与 KFL 视觉基线（`ui-workbench`）

> 绑定模块：`main.py`、`panel_params.py`、`panel_presets.py`、`draft_preview.py`、`mastering/draft_levels.py`、`ui/index.html`、`ui/style.css`、`ui/app.js`、`ui/draft_audio.js`
> KFL 模式与路径：**Inherit（继承既有成熟视觉系统）**｜Starcode G1/G2/VIS/FLOW 视觉与交互契约权威载体
> 上级入口：[`PROJECT.md`](../../PROJECT.md)

---

## 1. 外壳与前后端桥接架构

### 1.1 QtWebEngine 外壳契约（`main.py`）

- **技术实现**：PySide6 + `QMainWindow`（`StudioWindow`）+ `DropAwareWebEngineView` + `QWebChannel`（注册 `bridge` 对象）加载本地 `ui/index.html`。
- **窗口尺寸契约**：`MIN_WINDOW = (840, 600)`、`DEFAULT_WINDOW = (1000, 860)`；首次启动按屏幕居中自适应，后续经 `QSettings("AngleNaris", "ShadowBuster")` 记忆几何；支持 `SB_WINDOW_GEOMETRY=WxH` 供自动化视觉探针固定窗口。
- **Windows 合成与主题**：
  - 启动创建 `QApplication` 前在 Windows 强制默认 `QSG_RHI_BACKEND=opengl`，修复系统边框缩放后 D3D 交换链停留在旧尺寸导致页面裁切与命中偏移的问题。
  - 原生窗口底色与 DWM 标题栏颜色通过 `apply_native_theme(window, mode)` 与 CSS `--c-bg`（深 `#141218` / 浅 `#f1f0f1`）同步。
- **存储隔离与单实例**：命名 `QWebEngineProfile("ShadowBusterProfile")` 将 `webview-storage` 统一归置于处理缓存根目录（与旧版目录一次性自动迁移），应用安装目录保持只读整洁；启动阶段通过本地 socket 保障单实例。
- **核心桥接能力（`Bridge` Slots / Signals）**：
  - 批处理与取消：`process(params)` / `cancel()` → `stageChanged` / `fileProgress` / `fileFinished` / `logLine` / `done` / `failed` / `qualitySummary`。
  - 试听与草稿：`playerWaveform` / `audioInfo` / `draftLookup` / `draftPrepare` / `draftReadChunk` / `previewLoad` / `previewLoadOutput` / `previewRender`。
  - 共享状态与系统：`panelPresets(op, slot, payload)`（直连 SQLite 9 槽）、`refreshCacheInfo` / `setCacheCapacity` / `clearCache`、`checkGpuEnv` / `startGpuInstall` / `cancelGpuInstall` / `probeDevice` / `restartApp`、`checkUpdate`、`setNativeTheme`、`routeDrop`（支持 OS 拖放音频入队或精准落点到输出目录/参考音频框）。
  - 冒烟门禁：`--gui-smoke-test`（由 `packaging/verify_gui.ps1` 与 `gui_smoke.py` 驱动），校验窗口渲染、DOM 元素完整、QWebChannel 桥接就绪与 `appVersion() == APP_VERSION`。

### 1.2 共享参数映射与持久化（`panel_params.py` / `panel_presets.py`）

**抑制金属声** 位于 03 声场的「高频降噪」行，默认开启。点击或聚焦后按空格切换，双击恢复开启。独立于两个百分比推子。只在成品母带生效，实时草稿不模拟这一步。关闭声场或母带时显示为关且不可操作，重新启用后恢复原选择。

`sb_param_deshimmer` 和预设的 `params.deshimmer` 保存用户选择（`mix6` 或 `off`）。旧预设缺字段按开启处理。任务和质量报告记录本次实际生效的模式。CLI 的 `--preset-slot` 使用同一槽位，显式 `--deshimmer off` 可覆盖。见[离屏实测](../review-shots/deshimmer-gui-20261223/)。

- 面板旋钮状态持久化至 WebView `localStorage`（前缀 `sb_param_*`），首帧由 `index.html` 内联 `<script>` 同步读取 `ui_mode` 与 `ui_accent` 防止主题闪烁。
- **9 槽参数预设**（`#preset-pads`，槽位 1–9）：左键空槽保存、左键已存槽应用、右键已存槽进入 4 秒待确认态（显示 `✕`，再右键删除、左键覆盖）；数据统一存于 `<cache-root>/settings/preset-slots.sqlite`，与 `--cli preset` / `--preset-slot` 实时互通。
- **UI 隐式联动映射（`panel_params.map_ui_params`）**：
  - 高频降噪推子 `> 0` → 自动启用 `noise_mode="adaptive_all"` 且同步驱动人声去嘶声 `vocal_defizz_amount = clamp(denoise / 0.2, 0, 1)`。
  - 四个低频旋钮（`sub / punch / trans / sat`）共同派生 `u_low` → 自动缩放 Kick/Bass 侧链与恒开的 `bass_auto_clarity`。
  - 饱和旋钮同步派生非对称 2 次偶次谐波 `bass_sat_even = clamp(sat / 0.4, 0, 1)`。
  - 人声压缩默认 `0.4`、去齿音默认 `0.4`；低频 Side 收束 `low_side_amount` 默认 `0.7`；吉他旋钮（0–1）自动映射 `gain / mud / presence / harsh`；桌面端始终固定 `htdemucs_6s`。

---

<!-- starcode:section ui-regions-and-interactions -->
## 2. 四大界面区域与交互契约

### 2.1 顶部栏与常驻统一试听播放器（`#player`）

- **顶栏（`.topbar`）**：左侧品牌按钮（图标 + `SHADOWBUSTER`，点击打开设置弹窗）；右侧滑块导航切换三视图：**效果器**（默认）/ **仪表** / **报告**。
- **统一播放器**：常驻于三视图上方，提供：
  - 传输控制：回到开头、播放/暂停（空格快捷键）、循环开关（`#draft-loop`）、高精度时间读数（`00:00.000 / 00:00`）。
  - 音源切换（`#player-sources`）：原声 / 草稿（实时 AudioWorklet 近似 DSP）/ 成品版本下拉菜单（`#player-version-menu`）。**硬性交互契约**：切源/切版本期间绝不中断播放；点击草稿按钮自动准备/取消，准备中锁定 `BUSTER!`；原声与草稿缓存就绪后共用 AudioWorklet 时钟。
  - 歌曲选择器与待处理队列弹窗（`#player-file-picker` → `#player-file-menu`）：顶部不单独重复显示冗余歌名栏；队列支持拖放添加、添加按钮、清空按钮。
  - 差值监听（`#player-delta`，Δ = 草稿减去同步原声，仅就绪草稿可用）与监听音量旋钮（0–100%，不影响导出）。
  - 波形时间轴 + 循环带（`#player-loop-lane`，支持拖拽新建/拉伸/移动，双击或 `Enter` 打开精确分:秒编辑弹窗 `#player-loop-editor`）；时间轴颜色表达缓存准备状态，辅以 `.sr-only` 读屏播报。
- **草稿引擎边界（`draft_preview.py` + `ui/draft_audio.js` + `mastering/draft_levels.py`）**：
  - 超过 45 秒的歌曲先围绕播放位置或循环起点准备最多 16 秒，按整秒对齐并预留约 2 秒前文，随后后台补齐整曲。短曲一次准备。播放器从试听位置起按 1 秒分块读取。
  - 草稿直接使用原曲分轨，跳过 Lew 高频重建及重建音频的二次分轨。正式导出遵循用户的 Lew 设置。
  - 实时宽度作用于五条伴奏轨。每轨先滤除低频，再扩展已有侧声或给窄中置内容生成侧声。草稿用短时能量和互相关限制抵消及过度扩宽，正式导出按时频区域执行保护。
  - **重要边界**：草稿 AudioWorklet 仅提供近似方向试听（包含伴奏空间逐样本近似与 `draft_levels.py` 响度对齐），不模拟 ZL 密度压缩与完整时频掩码保护，**绝不替代正式导出成品**。

### 2.2 效果器视图（`#pane-process`）

- **输出与预设行（`.files`）**：输出目录选择卡（支持拖入目录）+ 9 槽预设垫（`#preset-pads`）。
- **四块机架面板（`.racks`）**，每块均带编号、标题、可拖动帮助浮层按钮（`?`）与右上角硬件旁路开关（`role="switch"`）：
  1. **`01 高频`（`lew`）**：质量档（0/1/2）、重建引导（0–2，默认 1.5）、人声增益（−6..+6 dB，默认 0）、吉他增强（0–100%，默认 0%）。
  2. **`02 低频`（`bass`）**：Sub 提升（0–12 dB，默认 2）、鼓身（0–10 dB，默认 3）、瞬态（0–100%，默认 40%）、谐波饱和（0–100%，默认 20%）。
  3. **`03 声场`（`space`）**：左侧扇形宽度计量旋钮（0–100% → 0–12 dB，默认 50% / 6 dB），右侧双推子「声场」（0–100%，默认 60%）与「高频降噪」（0–100%，默认 20%）。
  4. **`04 母带`（`soren`）**：**两行 22 栅格（`11+11` / `8+6+8`）**，与左侧声场面板逐行对齐：
     - 第一行：「参考音频」（带一键清除 `×` 按钮，支持 `Backspace/Delete` 清除）｜「风格强度」（0–100%，默认 85%；未选参考音频时自动失效禁用）。
     - 第二行：「EQ 风格」（平直/温暖/明亮/融合）｜「密度」（关/轻/标准，默认轻；右上角翻转按钮原位 3D 翻转背面选择压缩范围：`全` 或 `低 / 中 / 高` 自由多选）｜「响度」（轻柔/动态/标准/响亮，默认标准）。
- **阶段流水线（`.pipeline`）**：6 阶段状态灯（高频 → 分离低频 → 低频增强 → 鼓增强 → 声场·人声 → 母带）。
- **底部固定停靠（`.dock`）**：全宽主操作按钮 `BUSTER!`（处理中切换为停止按钮 + 进度填充 + 剩余文件数）。

### 2.3 实时仪表视图（`#pane-meter`，v1.6.16 新增）

采用 2×2 DAW 仪表网格（`.mt-grid`），**监听前采样**（不受监听音量旋钮影响）：
1. **实时频谱（RTA，`#mt-rta`）**：Mid / Side / Peak 实时频谱 + 「重置峰值」按钮 + 当前音源状态标签。
2. **响度与峰值（`#mt-bars`）**：BS.1770 K 加权瞬时响度 M（400 ms）、短时响度 S（3 s）、短时峰值 S Max、峰值保持 dBFS、瞬时动态 Crest 及 L/R 峰值与 M/S 电平柱。
3. **分频声场动态（`#mt-scope`）**：低频（20–250 Hz）、中频（250–4 kHz）、高频（4–20 kHz）三幅实时极坐标声场图（填充 + 光滑描边 + 外侧点阵）+ 综合宽度/平衡读数 + 左右平衡条。
4. **响度走势（`#mt-history`）**：20 秒连续 M/S LUFS 轨迹，切换音频或版本时保留轨迹并绘制切源参考线，便于直觉对比不同版本响度差异。

### 2.4 处理报告视图（`#pane-report`）与弹窗

- **报告网格（`.rp-grid`）**：直接从「频率响应对比」起步（顶部 `#rp-head` 与四张摘要 KPI 卡 `#rp-summary` 已于 2026-10-21 正式移除）：
  1. 频率响应对比（1/3 倍频程曲线，输入 vs 输出）
  2. 响度与动态（哑铃对比行）
  3. 立体声场对比（低/中/高三频段声场钻石图）
  4. 频谱变化（原始 / 处理后 / 变化 Δ 三态平滑淡入淡出热力图）
  5. 处理量化明细条（`.rp-fig--proc`）：展示限幅压减（峰值/P95/预算保护）、软削峰、自动共振抑制（仅触发时展示频率与削减量）、低频 Side 收束、自适应低切与动态余量 PLR。
- **弹窗组件**：错误弹窗（`#err-modal`，支持一键复制错误，成功运行不弹冗余日志）、可拖动非模态参数说明浮层（`#help-dialog`）、设置弹窗（`#settings-modal`：版本、GitHub 检查更新、Windows GPU 环境按需下载/续传/取消/重启、缓存已用与容量下拉 0/2/5/10/20/50/100 GiB + 二次确认清空、5 套预设主题色 + 自定义取色器、深浅模式切换）。

---

<!-- starcode:section kfl-visual-baseline -->
## 3. KFL 视觉与交互基线（Starcode 绑定段 · Inherit 路径）

> 本节遵循 Kasidia Frontend Law（KFL）模板作为 Starcode 接入后的持久化视觉契约；未记录新授权前，一切 UI 修改默认走 **Inherit** 路径。

### 3.1 Context

- **Mode / stage**：Change（稳定产品迭代）/ 既有基线已确立，待 Starcode 按切片继承
- **Scope**：`ui/index.html`、`ui/style.css`、`ui/app.js`、`ui/draft_audio.js` 及 `main.py` 窗口壳层
- **Visual path**：**Inherit**（继承已验收运行的桌面成品 UI 与 `docs/screenshot.jpg` 基线；局部修改无需重新生成探索概念图）
- **Authorization**：已有人工视觉/交互签收记录的基线版本（如 `v1.6.10`–`v1.6.16` 对应 `docs/analysis/` 浏览器探针与实听/截图记录）；`v1.6.17`–`v1.6.19` 以冻结 GUI 自动冒烟（`--gui-smoke-test`）延续既有视觉契约，不把自动冒烟等同于人工视觉签收

| Topic | Established facts / source |
| --- | --- |
| Task and primary action | AI 音乐与有损音频批量修复、实时对比试听、仪表/报告审阅；主操作为底部固定全宽 `BUSTER!` 按钮 |
| Supported platforms, inputs and window range | 桌面端专属（Windows 主发、macOS 兼容）；键鼠 + 滚轮 + 拖放 + 键盘无障碍；窗口最小 `840×600`、默认 `1000×860`（**不含手机/平板 320/375px 窄屏范围**） |
| Real content/data | 真实音频队列、波形、Web Audio 实时频谱/响度与 `.quality.json` / `.mastering.json` 报告数据 |
| Brand, themes and geometry | ShadowBuster；暗黑哥特硬件合成器机架风；全站容器与常规控件直角 `--radius: 0px`（仅圆形硬件件 `.knob`/`.screw` 保留 `50%`；推子帽 `.fader-cap` 与 GPU 进度条已收敛至 `0px`）；深/浅双模式 + 5 预设强调色（`violet/indigo/ember/moss/amber`，默认 `ember`）+ 自定义色 |
| Existing system & references | 当前已运行的 `ui/` 实现、[`docs/screenshot.jpg`](../screenshot.jpg) 与历次浏览器验证记录 |
| Icon family, language and text direction | 内联极简几何 `<svg viewBox="0 0 24 24" / "0 0 16 16">` 图标；简体中文（`zh-CN`），LTR；字体 `"Segoe UI", "Microsoft YaHei", system-ui, sans-serif` |
| Scope and choices to preserve | 见下方 Preserved Choices 列表，后续切片不得回退或擅自改写 |

### 3.2 核心 Design Tokens（`ui/style.css`）

- **色彩基元**：`:root` / `violet` 基础暗色为 `--c-bg: #141218`、`--c-panel: #211f26`、`--c-panel-2: #2a2733`、`--c-key: #27242e`、`--c-border: #35323f`、`--c-text: #e6e0e9`、`--c-text-dim: #9a91a8`、`--c-text-faint: #6b6378`、`--c-accent: #4f378b`、`--c-support: #3d6fb4`、`--c-ok: #3fbf7f`、`--c-err: #ff4d4f`；**默认主题 `ember` 覆盖为 `--c-bg: #161213`、`--c-accent: #7a2740`、`--c-accent-hi: #a83b58`、`--c-panel: #282022`、`--c-border: #3e3235`**；浅色模式基色 `#f1f0f1`。
- **间距与动效**：`--s-1: 4px` / `--s-2: 8px` / `--s-3: 10px` / `--s-4: 12px` / `--s-5: 18px` / `--s-6: 24px`；`--radius: 0px`；`--ease: cubic-bezier(0.25, 0.6, 0.35, 1)`、`--dur: 160ms`、`--dur-slow: 420ms`。
- **硬件材质契约**：`.hdw` 共享拉丝纹理 `--panel-tex` / `--panel-tex-2` + `--inset-well` 内凹阴影 + 四角 `.screw` 装饰螺丝。

### 3.3 已批准保留决议（Preserved Choices — 严禁回退）

| 日期 / 来源 | 决议内容与理由 | 契约守卫测试 |
| --- | --- | --- |
| 2026-09-19 (`scrollbar_style_20260919.md`) | **全局滚动条只用 `::-webkit-scrollbar`**（8px 槽宽、直角 `border-radius: 0`、无上下箭头、`--c-bg` 轨道、`--c-border` 滑条），**禁止写 `scrollbar-width`/`scrollbar-color`**（否则 Chromium 回退系统圆角箭头样式） | `test_scrollbar_contract` |
| 2026-09-21 (`player_*.md`) | 播放器不单独展示重复歌名行；时间轴用颜色表达缓存状态并配 `.sr-only` 文本；切源/切版本**绝不中断播放**；取消活跃按钮多余外环（`4e70457`） | `tests/draft_player.cjs` |
| 2026-10-20 (`ui_disabled_state_20261020.md`) | 旁路面板与缺依赖组件（如无参考音频时的风格强度）统一 `.is-disabled`（opacity 0.45）+ `inert` + `aria-disabled`，指针/滚轮/键盘全面拦截；面板头旁路开关与帮助按钮始终可点 | `tests/test_ui_disabled_state.py` |
| 2026-10-21 (`report_header_kpi_removal_20261021.md`) | 报告页移除 `#rp-head` 与四张摘要 KPI 卡 `#rp-summary`，直接从频率响应对比曲线起排；顶部间距对齐 `.rp-grid` 的 12px 间距 | `tests/test_ui_quality_summary.py` |
| 2026-11-05 (`density_compression_20261104.md`) | 母带面板严格维持**两行 22 栅格**（`11+11` / `8+6+8`）防 860px 默认窗口溢出并保持与左侧声场面板对齐；压缩范围采用密度卡原位翻转，不拆成第三行 | `tests/test_density_wiring.py` |
| 2026-11-26 (`v1.6.16`) / 2026-12-08 | 仪表视图采用监听前采样（不受监听音量影响），切换音源保留 20s 响度走势并标切源线；静态资源版本采用查询串递增（当前 `style.css?v=102`、`app.js?v=101`、`draft_audio.js?v=8`）防 WebView 旧缓存；队列条目移除键按 `MIN-7` 仅 `:hover`/`:focus-within` 0px 浮现，9 槽采样器预设以 `data-kfl-action-exempt` 登记为已批准硬件例外 | `tests/test_ui_cache.py` / `tests/test_ui_kfl_polish.py` |

### 3.4 Rule Checklist（基线继承状态）

| Rule ID | Scope | Level & Source | Status | Disposition | Evidence / Rationale |
| --- | --- | --- | --- | --- | --- |
| GOV-1 | 全局桌面 UI | required: 用户/项目基线优先 | pass | conforms | 严格沿用已验收的暗黑哥特机架系统与历史用户决议 |
| CON-1 / CON-2 | 队列、仪表、报告 | required: 真实数据与无虚假成功 | pass | conforms | 报告/仪表均绑定真实 `.quality.json` / Web Audio 信号，缺数据以 `—` 或待机态呈现 |
| RAD | 全站容器、按键、滚动条 | required: 项目确立的无圆角契约 | pass | conforms | `--radius: 0px`、`::-webkit-scrollbar` 0px、`.fader-cap` 与 `.gpu-progress` 均归零 `0px`（仅圆形硬件件 `.knob` / `.screw` 为 `50%`），宿主 KFL 2.0.0 `--geometry square` 零违规 |
| STA | 旁路、缺参考、草稿加载、错误弹窗 | required: 真实交互状态 | pass | conforms | `tests/test_ui_disabled_state.py` + Chrome 836×861 探针验收 |
| VER-1 / VER-2 | 桌面窗口范围（≥840×600） | required: 真实截图与交互验证 | pass（历史签收切片） | conforms | 有人工/浏览器视觉截图签收记录的切片覆盖 `v1.6.10`–`v1.6.16` 对应单据；`v1.6.19` 为**冻结 GUI 自动冒烟通过**（`--gui-smoke-test`），未另行人工视觉签收；**新 UI 切片必须补跑实拍截图，不得复用旧图或冒烟日志充当视觉验收** |
| MIN-5 | 顶栏导航、传输键、帮助/清除图标 | default: 场景化图标/文本选择 | pass | conforms | 导航纯文本、主动作图标+文本、紧凑工具键图标配 `title`/`aria-label` |

### 3.5 已知小瑕疵（待后续清理）

- `ui/index.html` 中低频面板 4 颗旋钮的静态 `<output>` 占位文本仍保留历史字面量（`+6 dB / +2 dB / 30% / 30%`），而 `data-default` 已为新默认值（`2 / 3 / 0.4 / 0.2`），运行时由 `app.js` 立即覆写。后续微调 UI 时建议同步静态 HTML 占位文本避免静态检查困惑（见 [`PROGRESS.md`](../../PROGRESS.md) TD-03）。
