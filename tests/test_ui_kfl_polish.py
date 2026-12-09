"""UI 交互精磨与 KFL 2.0.0 回归守卫测试（不触碰任何后端 Python DSP 代码）。"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (ROOT / "ui" / "style.css").read_text(encoding="utf-8")


def test_actual_units_snapshot_persists_version_2():
    """saveValue 必须写入 version: 2，避免重启时再次将 space_width 除以 12。"""
    save_fn = APP[APP.index("function saveValue("):APP.index("function loadNumber(")]
    assert "version: 2, values: actualUnits" in save_fn
    assert "version: 1, values: actualUnits" not in save_fn


def test_fader_keyboard_stepping_uses_snap_to_step():
    fader_fn = APP[APP.index("function bindFader("):APP.index("/* ─── 声场宽度")]
    assert "value = snapToStep(value + delta, min, max, step);" in fader_fn


def test_drop_output_refreshes_preview_and_report():
    drop_fn = APP[APP.index("window.__sbDropAt"):APP.index("/* ─── 主按钮")]
    out_branch = drop_fn[drop_fn.index('if (card === $("output-card"))'):]
    assert "refreshPreviewOutputs();" in out_branch
    assert "refreshReportVersions();" in out_branch


def test_escape_priority_and_modal_focus_guards():
    assert "if (errModal && !errModal.hidden) { e.preventDefault(); hideErrorModal(); return; }" in APP
    assert "if (settingsModal.classList.contains(\"open\")) { e.preventDefault(); closeSettings(); return; }" in APP
    assert "if (helpOpen) { e.preventDefault(); closeHelp(); return; }" in APP
    assert "function isSpaceHijackBlocked(target)" in APP
    assert '$("settings-close")?.focus({ preventScroll: true })' in APP


def test_guitar_help_documented_under_lew_rack():
    lew_help = APP[APP.index("lew: {"):APP.index("bass: {")]
    bass_help = APP[APP.index("bass: {"):APP.index("space: {")]
    assert "<h3>吉他</h3>" in lew_help
    assert "<h3>吉他</h3>" not in bass_help


def test_kfl_visual_and_min7_contracts():
    # MIN-7: 队列条目删除按钮仅在 hover / focus-within 时浮现（含粗指针兜底）
    assert ".file-item:hover .fi-x,\n.file-item:focus-within .fi-x { opacity: 1; pointer-events: auto; }" in CSS
    assert "@media (pointer: coarse)" in CSS
    # 预设 9 槽硬件豁免声明
    assert 'id="preset-pads"' in HTML and "data-kfl-action-exempt=" in HTML
    # 隐藏按钮不因 .btn { display: inline-flex } 泄漏
    assert ".btn[hidden] { display: none !important; }" in CSS
    # 弹窗按钮主题统一 + 循环编辑弹窗居中
    assert '<button class="btn btn-ghost" id="err-copy"' in HTML
    assert '<button class="btn btn-primary" type="submit">应用循环</button>' in HTML
    assert ".player-loop-editor { margin: auto;" in CSS
    # RAD-4 纯直角契约：推子帽与 GPU 进度条归零圆角
    fader_cap = CSS.split(".fader-cap {", 1)[1].split("}", 1)[0]
    assert "border-radius: 0;" in fader_cap
    assert ".gpu-progress { height: 5px; border-radius: 0;" in CSS
    # 预设卡顶部留足标签高度避免与 1 号槽碰撞
    file_card = CSS.split(".file-card {", 1)[1].split("}", 1)[0]
    assert "padding: 24px 8px 8px;" in file_card
    # 报告中频声场标题避免右缘裁切
    assert 'range: "250–4k Hz"' in APP
    # 零 focus-visible 外框、保留克制色板焦点提示
    assert re.search(r"\.knob:focus-visible[^{]*\{[^}]*border-color:\s*var\(--c-accent-hi\)", CSS, re.S)
