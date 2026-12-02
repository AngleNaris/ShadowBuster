"""UI 旋钮 → 处理语义固定映射（main.map_ui_params）的合同测试。

映射原则（不新增 UI 控件，面向非专业用户）：
  1. 高频降噪 fader > 0 → adaptive_all（跨分轨置信度降噪）；=0 → 兼容 other；
  2. 鼓身 punch → Kick/Bass 侧链 amount = 0.5×punch/10（有界）；
  3. 质量档 2 → 六轨（权重可用时）；权重缺失 → 明确回退四轨并给出提示；
  4. 显式隐藏参数（noise_mode/sidechain_amount/demucs_model）一律优先。
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

pytest.importorskip("PySide6.QtWebEngineWidgets")
import main as app_main  # noqa: E402


def test_denoise_fader_drives_adaptive_mode():
    mapping, notices = app_main.map_ui_params({"denoise": 0.2})
    assert mapping["noise_mode"] == "adaptive_all"
    assert mapping["vocal_defizz_amount"] == 1.0
    assert notices == []
    half, _ = app_main.map_ui_params({"denoise": 0.1})
    assert half["vocal_defizz_amount"] == 0.5
    high, _ = app_main.map_ui_params({"denoise": 0.8})
    assert high["vocal_defizz_amount"] == 1.0
    collected, _ = app_main.collect_pipeline_kwargs({})
    assert collected["vocal_defizz_amount"] == 1.0
    assert collected["noise_mode"] == "adaptive_all"


def test_zero_denoise_keeps_legacy_mode():
    mapping, _ = app_main.map_ui_params({"denoise": 0.0})
    assert mapping["noise_mode"] == "other"
    assert mapping["vocal_defizz_amount"] == 0.0


def test_punch_drives_bounded_sidechain():
    """v1.6.10 起 sidechain 由低频协调授权 u_low 派生（规格 §6.3）：
    clip(max(sub/4, punch/3, trans/0.5, sat/0.4), 0, 1)，amount = u_low/2
    （max_duck=6 时理论最大 duck = 3×u_low dB，精确对应规格 D=3.0×u_low）。
    听音定版默认（sub2/punch3/trans.4/sat.2）→ u_low=1.0 → amount 0.5。"""
    # 默认旋钮授权 1.0 → amount 0.5
    assert app_main.map_ui_params({})[0]["sidechain_amount"] == 0.5
    # 全零低频旋钮 → 授权 0 → 无暗中让位/去掩蔽（规格 §5.3）
    zero = app_main.map_ui_params(
        {"sub": 0, "punch": 0, "trans": 0, "sat": 0})[0]
    assert zero["sidechain_amount"] == 0.0
    assert zero["clarity_auth"] == 0.0
    # punch 满格授权满（sub=0 时仍由 punch 驱动）
    assert app_main.map_ui_params(
        {"sub": 0, "punch": 10})[0]["sidechain_amount"] == 0.5
    # 中间态：仅 sub=2 → u_low=0.5 → amount 0.25
    assert app_main.map_ui_params(
        {"sub": 2, "punch": 0, "trans": 0, "sat": 0})[0]["sidechain_amount"] == 0.25


def test_clarity_auth_follows_low_frequency_authorization():
    mapping, _ = app_main.map_ui_params(
        {"sub": 2, "punch": 0, "trans": 0, "sat": 0})
    assert mapping["clarity_auth"] == 0.5
    explicit = app_main.map_ui_params({"sub": 2, "clarity_auth": 0.0})[0]
    assert explicit["clarity_auth"] == 0.0          # 显式隐藏参数优先


def test_explicit_hidden_params_win():
    mapping, _ = app_main.map_ui_params(
        {"denoise": 0.5, "punch": 10, "noise_mode": "other", "sidechain_amount": 0.0})
    assert mapping["noise_mode"] == "other"
    assert mapping["sidechain_amount"] == 0.0


def test_quality_two_uses_six_stem_when_available():
    mapping, notices = app_main.map_ui_params({"quality": 2}, lambda: True)
    assert mapping["demucs_model"] == "htdemucs_6s"
    assert notices == []


def test_quality_two_does_not_silently_fall_back():
    mapping, notices = app_main.map_ui_params({"quality": 2}, lambda: False)
    assert mapping["demucs_model"] == "htdemucs_6s"
    assert notices == []


def test_standard_quality_uses_six_stem():
    mapping, notices = app_main.map_ui_params({"quality": 1}, lambda: False)
    assert mapping["demucs_model"] == "htdemucs_6s"
    assert notices == []


def test_gui_always_uses_six_stem():
    mapping, notices = app_main.map_ui_params(
        {"quality": 2, "demucs_model": "htdemucs"}, lambda: False)
    assert mapping["demucs_model"] == "htdemucs_6s"
    assert notices == []


def test_mapping_carries_full_noise_and_sidechain_contract():
    mapping, _ = app_main.map_ui_params({})
    assert mapping["noise_low_hz"] == 8000.0
    assert mapping["noise_high_hz"] == 20000.0
    assert mapping["noise_max_attenuation_db"] == 6.0
    assert mapping["sidechain_attack_ms"] == 5.0
    assert mapping["sidechain_release_ms"] == 150.0
    assert mapping["sidechain_max_duck_db"] == 6.0


def test_vocal_comp_and_air_default_on_with_mastering_mirror():
    mapping, _ = app_main.map_ui_params({})
    assert mapping["vocal_comp_amount"] == 0.4
    assert mapping["vocal_deess_amount"] == 0.4
    assert mapping["vocal_defizz_amount"] == 0.0
    # 镜像母带 8kHz 高架衰减（−1.5dB → 人声 +1.5dB，只补不削，封顶 2dB）
    assert mapping["vocal_air_db"] == 1.5
    assert mapping["vocal_air_db"] <= 2.0


def test_explicit_vocal_params_win():
    mapping, _ = app_main.map_ui_params(
        {"vocal_comp_amount": 0.0, "vocal_deess_amount": 0.0,
         "vocal_defizz_amount": 0.6, "vocal_air_db": 0.5})
    assert mapping["vocal_comp_amount"] == 0.0
    assert mapping["vocal_deess_amount"] == 0.0
    assert mapping["vocal_defizz_amount"] == 0.6
    assert mapping["vocal_air_db"] == 0.5


@pytest.mark.parametrize('params', [
    {'style_mode': 'off'}, {'style_mode': 'eq_only'},
    {'style_mode': 'styled', 'reference': 'user.wav'},
    {'style_mode': 'styled', 'bypass': ['soren']},
])
def test_independent_mastering_does_not_compensate_legacy_tone(params):
    assert app_main.map_ui_params(params)[0]['vocal_air_db'] == 0
    assert app_main.map_ui_params({**params, 'vocal_air_db': 1.2})[0]['vocal_air_db'] == 1.2


def test_guitar_fader_zero_is_neutral_and_six_stem():
    mapping, notices = app_main.map_ui_params({"guitar": 0.0}, lambda: True)
    assert "guitar_gain_db" not in mapping
    assert mapping["demucs_model"] == "htdemucs_6s"
    assert notices == []


def test_guitar_fader_drives_bounded_controls_and_six_stem():
    mapping, notices = app_main.map_ui_params({"guitar": 1.0}, lambda: True)
    assert mapping["demucs_model"] == "htdemucs_6s"
    assert mapping["guitar_gain_db"] == 0.75
    assert mapping["guitar_mud_cut_db"] == 2.5
    assert mapping["guitar_presence_db"] == 4.0
    assert mapping["guitar_harsh_cut_db"] == 1.5
    assert mapping["guitar_width_db"] == 0.0
    assert notices == []
    half, _ = app_main.map_ui_params({"guitar": 0.5}, lambda: True)
    assert half["guitar_presence_db"] == 2.0 and half["guitar_gain_db"] == 0.0


def test_guitar_without_weights_does_not_change_model():
    mapping, notices = app_main.map_ui_params({"guitar": 0.5}, lambda: False)
    assert mapping["demucs_model"] == "htdemucs_6s"
    assert notices == []


def test_explicit_guitar_stem_params_win():
    mapping, _ = app_main.map_ui_params(
        {"guitar": 1.0, "guitar_gain_db": -1.0}, lambda: True)
    assert mapping["guitar_gain_db"] == -1.0
    assert mapping["guitar_presence_db"] == 4.0   # 其余分项仍由推子驱动


def test_auto_clarity_always_on_for_gui():
    """发闷必然有害：GUI 映射恒开自动清晰（有界 ±2dB、置信度门控）。
    显式隐藏参数 False 仍可关闭；CLI 默认行为不受影响（后端默认仍为关）。"""
    mapping, _ = app_main.map_ui_params({})
    assert mapping["bass_auto_clarity"] is True
    explicit, _ = app_main.map_ui_params({"bass_auto_clarity": False})
    assert explicit["bass_auto_clarity"] is False
    import studio_backend as backend
    import inspect
    default_off = inspect.signature(backend.run_pipeline).parameters["bass_auto_clarity"].default
    assert default_off is False


def test_width_knob_fraction_maps_to_db():
    """宽度旋钮语义（2026-09-28）：0-1 授权比例 → Side 增益 dB，100% = +12dB。"""
    assert app_main.width_knob_to_db(0.5) == 6.0
    assert app_main.width_knob_to_db(1.0) == 12.0
    assert app_main.width_knob_to_db(0.0) == 0.0
    assert app_main.width_knob_to_db(1.5) == 12.0     # 越界钳制
    assert app_main.width_knob_to_db(-0.2) == 0.0
    kwargs, _ = app_main.collect_pipeline_kwargs({"space_width": 0.5})
    assert kwargs["space_width_db"] == 6.0
    kwargs, _ = app_main.collect_pipeline_kwargs({})
    assert kwargs["space_width_db"] == app_main.backend.DEFAULTS["space_width_db"]


def test_p2_knob_mappings_and_low_side_default():
    """饱和控制偶次谐波，共振修复和低频 Side 收束各自使用母带默认值。"""
    default_map, _ = app_main.map_ui_params({})
    assert default_map["bass_sat_even"] == 0.5         # 默认 sat=0.2 → 0.5
    assert default_map["resonance_amount"] == 0.6
    assert default_map["low_side_amount"] == 0.7       # 母带低频收束默认 0.7

    # 饱和旋钮归零 → 偶次饱和归零；调高至 0.4+ → 1.0
    assert app_main.map_ui_params({"sat": 0.0})[0]["bass_sat_even"] == 0.0
    assert app_main.map_ui_params({"sat": 0.4})[0]["bass_sat_even"] == 1.0
    assert app_main.map_ui_params({"sat": 0.8})[0]["bass_sat_even"] == 1.0

    for mode in ("off", "light", "standard"):
        for scope in ("global", "none", "low", "mid", "high", "low,high"):
            params = {"density": mode, "density_scope": scope}
            assert app_main.collect_pipeline_kwargs(params)[0]["resonance_amount"] == 0.6
    assert app_main.map_ui_params({"resonance_amount": 0})[0]["resonance_amount"] == 0.0

    # 显式隐藏参数覆盖优先
    explicit, _ = app_main.map_ui_params(
        {"bass_sat_even": 0.0, "resonance_amount": 0.3, "low_side_amount": 0.0})
    assert explicit["bass_sat_even"] == 0.0
    assert explicit["resonance_amount"] == 0.3
    assert explicit["low_side_amount"] == 0.0
