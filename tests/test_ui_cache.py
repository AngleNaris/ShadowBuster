"""处理缓存设置 UI + 桥接：静态契约测试（不触碰 DSP/后端/CLI/缓存实现）。"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (ROOT / "ui" / "style.css").read_text(encoding="utf-8")
MAIN = (ROOT / "main.py").read_text(encoding="utf-8")


def cache_module():
    start = APP.index("─── 处理缓存：容量选择")
    end = APP.index("// 主题色 swatches", start)
    return APP[start:end]


def open_settings_body():
    start = APP.index("function openSettings")
    end = APP.index("function closeSettings", start)
    return APP[start:end]


def test_settings_row_reuses_shared_set_row_contracts():
    m = re.search(r'<span class="set-label">处理缓存</span>', HTML)
    assert m, "cache settings row present"
    row = HTML[HTML.rindex('<div class="set-row">', 0, m.start()):HTML.index("</div>\n        </div>", m.start())]
    # 状态行复用 set-status 契约（同 GPU 状态行）
    assert 'id="cache-status"' in row
    # 容量选择复用 dropdown 共享契约（与流派/响度同结构）
    for fragment in (
        '<div class="dropdown" id="dd-cache-cap">',
        'class="dd-trigger" id="dd-cache-cap-trigger" aria-haspopup="listbox"',
        '<div class="dd-panel" id="dd-cache-cap-panel" role="listbox" aria-label="缓存容量">',
    ):
        assert fragment in row
    # 清空按钮复用 set-btn 按钮契约
    assert '<button class="btn btn-ghost set-btn" id="btn-cache-clear" disabled>清空缓存</button>' in row


def test_capacity_options_and_used_display():
    module = cache_module()
    caps_block = module.split("const CACHE_CAPS = [", 1)[1].split("];", 1)[0]
    values = [int(v) for v in re.findall(r'\{ v: "(\d+)", label:', caps_block)]
    assert values == [0, 2, 5, 10, 20, 50, 100]     # 0 = 关闭
    assert '{ v: "0", label: "关闭" }' in caps_block
    # 已用量与条目数展示（后端 get_info 契约字段）
    assert "已用 ${fmtCacheBytes(cacheInfo.used_bytes)} · ${cacheInfo.entries} 条" in module
    assert "1073741824" in module                    # GiB 换算
    assert "已关闭，处理不写入缓存" in module          # 0 GiB 提示
    # 非档位容量补选项展示，不静默改值
    assert "function syncCacheCapacity(gb)" in module


def test_capacity_persistence_is_backend_not_localstorage():
    module = cache_module()
    # buildDropdown 的 storeKey 传 null：容量以后端为唯一持久化来源
    assert 'buildDropdown("dd-cache-cap", CACHE_CAPS, "5"' in module
    assert module.count("}, null);") == 1
    assert not re.search(r"localStorage\.(getItem|setItem|removeItem)", module)
    assert "saveValue(" not in module


def test_settings_open_refreshes_status_and_loads_capacity():
    body = open_settings_body()
    assert 'cacheMessage = "";' in body
    assert "if (api && api.refreshCacheInfo) api.refreshCacheInfo();" in body
    assert "renderCache();" in body
    # 信号处理：info 同步容量与已用，cleared/busy/error 各有文案
    module = cache_module()
    assert "function onCacheStatus(raw)" in module
    assert 'r.type === "info" || r.type === "cleared"' in module
    assert '"busy"' in module and '"error"' in module
    # 桥接信号守卫连接（旧后端 / 静态预览不崩）
    assert "if (api.cacheStatus) api.cacheStatus.connect((raw) => onCacheStatus(raw));" in APP


def test_clear_uses_two_step_inline_confirmation():
    module = cache_module()
    assert 'cacheClearBtn.textContent = "确认清空？";' in module
    assert 'setTimeout(disarmCacheClear, 4000)' in module   # 未确认自动复位
    assert 'cacheClearBtn.classList.add("set-btn--danger")' in module
    # 复位恢复原始文案
    assert 'cacheClearBtn.textContent = "清空缓存";' in module
    # CSS 高亮契约
    assert ".set-btn--danger" in CSS


def test_clear_and_capacity_refused_during_processing_ui_side():
    module = cache_module()
    assert "cacheTrigger.disabled = state.processing || cacheBusy;" in module
    assert "cacheClearBtn.disabled = state.processing || cacheBusy || !clearable;" in module
    # 处理状态切换时同步缓存行可用性
    assert APP.count("renderCache();   // 处理期间禁用缓存清空与容量修改") == 1
    assert APP.count("renderCache();   // 恢复缓存行（清空 / 改容量）可用") == 1


def test_dropdown_programmatic_set_and_dialog_positioning():
    # 共享下拉组件获得程序化 set（不触发 onChange / 不持久化），
    # 并支持 transformed 祖先（设置弹窗）内 fixed 浮层的包含块换算。
    # （锚点用仍在使用 buildDropdown 的 cacheCap；2026-09-28 流派下拉已移除）
    fn = APP[APP.index("function buildDropdown("):APP.index("const cacheCap = buildDropdown")]
    assert "get.set = (v)" in fn
    assert "cs.transform !== \"none\"" in fn
    assert "r.left - hr.left" in fn
    # 仅行内尺寸适配，无新页面私有组件
    assert ".set-action .dropdown { width: 118px; flex: none; }" in CSS


def test_bridge_cache_signal_and_slots():
    assert "cacheStatus = Signal(str)" in MAIN
    for slot in ("def refreshCacheInfo(self)", "def setCacheCapacity(self, gb)", "def clearCache(self)"):
        assert slot in MAIN
    # 结果 JSON 经信号回传（含错误与拒绝分支）
    assert 'self._cache_emit({"type": "info", **self._cache_payload(pc)})' in MAIN
    assert '{"type": "cleared", **self._cache_payload(pc)}' in MAIN
    assert '{"type": "busy", "op": op}' in MAIN
    assert '{"type": "error", "op": op, "msg": str(e)[:160]}' in MAIN
    # get_info 契约字段映射
    assert '"capacity_gb"' in MAIN and '"used_bytes"' in MAIN and '"entries"' in MAIN


def test_bridge_refuses_cache_ops_during_processing_and_synchronizes_start():
    # 缓存操作与批处理启动共用非阻塞闸门：任一方持有时另一方直接拒绝
    assert "self._cache_gate = threading.Lock()" in MAIN
    assert "if not self._cache_gate.acquire(blocking=False):" in MAIN
    assert MAIN.count('self._cache_emit({"type": "busy", "op": op})') >= 1
    assert "if self._thread and self._thread.is_alive():" in MAIN
    # process() 同样以闸门拒绝在缓存操作进行中启动
    proc = MAIN[MAIN.index('def process(self, params)'):MAIN.index("def cancel(self)")]
    assert "self._cache_gate.acquire(blocking=False)" in proc
    assert 'self._cache_emit({"type": "busy", "op": "process"})' in proc
    # 线程启动成功后立即放行闸门（批处理运行期由 is_alive 检查兜底）
    assert proc.index("self._thread.start()") < proc.index("self._cache_gate.release()")


def test_no_cache_deletion_outside_helper():
    # 桥接层只调用 pipeline_cache 助手函数，绝不自行删除文件
    assert MAIN.count("import pipeline_cache as pc") == 2
    assert sorted(set(re.findall(r"pc\.(\w+)", MAIN))) == ["clear_cache", "get_info", "set_capacity_gb"]
    cache_fn = MAIN[MAIN.index("def _cache_op_worker"):MAIN.index("class StudioWindow")]
    assert "pc.clear_cache()" in cache_fn
    assert "rmtree" not in cache_fn and "unlink" not in cache_fn


def test_help_states_draft_audition_once_with_shared_note():
    note = "在文件列表上方点击草稿准备缓存，即可全曲播放、拖动进度并实时调参。草稿为近似效果，正式成品以导出为准。"
    assert APP.count(note) == 1                       # 单一共享文案，随面板注入
    assert "const AUDITION_NOTE" in APP
    assert "helpBody.innerHTML = c.html + AUDITION_NOTE;" in APP
    # 不再有暗示实时试听的旧表述
    for phrase in ("听过再调", "打开试试", "试效果", "建议戴耳机比较"):
        assert phrase not in APP
    # 面板文案改为：处理后生成成品，再用外部播放器比较
    assert "处理完成后用播放器比较，再调下一项" in APP
    assert "比较成品时建议戴耳机" in APP
    # 文案保持加粗高亮
    assert "<b>" in APP[APP.index("const AUDITION_NOTE"):APP.index("const AUDITION_NOTE") + 200]


def test_asset_versions_bumped_for_cache_busting():
    # UI 改版（报告页按设计图重做 + 14 项复查 + 二次修正 + 四轮：分段纵轴/Δ 合并/固定量程/配色统一
    # + 播放器文件框改为整框按钮并加两翼刻度、换曲改为带子滚动
    # + 播放键只在播放时点亮、源胶囊描边完整、版本菜单可再次点击收回
    # + 缓存失败只闪红线、KPI 去箭头且图标中性、频谱换视图整幅渐变
    # + 缓存进度只长在底部 3px 线上、扫光收进同一行，指针贯穿整条时间轴（含范围选择带），
    #   键盘焦点不再画任何外框）：63/60 那批缓存也须失效，继续递增。
    # + 旁路/缺参考失效态统一变淡并锁参、母带面板风格强度与响度换位。
    # + 报告页移除曲线缩放、频谱变化区只留淡入淡出并修复首入位图被占位提示盖回。
    # + 报告页顶部信息行（文件名/格式/图例/分析时间）与四张摘要 KPI 卡整块移除；
    #   首卡与播放器的间距收到 12px，与卡片间距一致。
    # + 母带面板新增「密度」分段（EQ | 密度 | 响度 同排，面板保持两行）。
    # + 密度/压缩范围原位翻转卡、报告页量化明细、实时 DAW 仪表 Tab。
    # + 仪表视图三频极坐标声场动态（填充/描边/外侧点阵）与响度走势精简。
    # + 母带参考音频支持一键清除（#btn-ref-clear）；响度走势图切歌/切版本不清空轨迹。
    # + 夜间 KFL 2.0.0 精磨：预设卡标题防碰撞、隐藏按钮防泄漏、弹窗按钮主题统一与居中、
    #   队列悬停浮现（MIN-7）、无圆角推子帽（RAD-4）、统一 Escape/焦点流与持久化修复。
    assert 'style.css?v=102' in HTML
    assert 'draft_audio.js?v=10' in HTML
    assert 'app.js?v=102' in HTML
