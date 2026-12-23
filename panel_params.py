"""Panel parameter mapping shared by the workbench and agent CLI."""
import studio_backend as backend
from apollo_scripts.low_freq_policy import low_frequency_authorization, sidechain_amount_from_authorization


def map_ui_params(params, six_stem_available=None):
    """UI 旋钮 → 处理语义的固定映射（不新增旋钮；面向非专业用户）。

    - 高频降噪 fader > 0 → noise_mode="adaptive_all"（Stage3 跨分轨置信度降噪：
      只在高置信度识别到稳定嘶声时衰减，无嘶声的歌几乎不动；六轨运行同时覆盖
      guitar/synth 组）。fader=0 → 兼容路径 other。显式隐藏参数 noise_mode 优先。
    - 鼓身 punch（0–10）同时驱动 Kick/Bass 有界让位：amount = 0.5×punch/10
      （默认鼓身 2 → 0.1；上限 6dB、仅 20–180Hz，不会挖空低音）。
      显式隐藏参数 sidechain_amount 优先；attack/release/max_duck 固定默认。
    - 人声压缩默认 0.4（有界宽带、空气感不受频谱损失）；人声空气高架仅在旧预置风格母带路径默认
      镜像补偿 8kHz 高架衰减（封顶 2dB），独立母带与母带旁路默认不补偿。显式隐藏参数 vocal_comp_amount / vocal_air_db 优先。
    - 吉他推子（声场面板，0–1，0=中性）：presence/mud/harsh/小幅电平联动；
      始终使用六轨；吉他比例不改变分离模型。
      显式隐藏参数 guitar_*/synth_* 分项优先。
    返回 (mapping, notices)；mapping 可直接 ** 解包进 run_batch。
    """
    def explicit(key):
        value = params.get(key)
        return None if value is None else float(value)

    def with_default(key, default):
        value = explicit(key)
        return default if value is None else value

    denoise = float(params.get("denoise", 0.0) or 0.0)
    punch = float(params.get("punch", backend.DEFAULTS["punch_db"]) or 0.0)
    guitar = float(params.get("guitar", 0.0) or 0.0)
    try:
        quality = int(params.get("quality", 1))
    except (TypeError, ValueError):
        quality = 1

    noise_mode = params.get("noise_mode") or (
        "adaptive_all" if denoise > 0 else "other")
    # 低频协调授权（规格 §6.3/§6.4）：Kick/Bass 让位与 auto-clarity 深度都由
    # 低频旋钮派生的 u_low 缩放——全零低频旋钮 → 授权 0 → 辅助完全不动
    # （不存在不可关闭的暗中去掩蔽）。显式隐藏参数仍优先。
    sub = float(params.get("sub", backend.DEFAULTS["sub_db"]) or 0.0)
    trans = float(params.get("trans", backend.DEFAULTS["trans"]) or 0.0)
    sat = float(params.get("sat", backend.DEFAULTS["sat"]) or 0.0)
    low_auth = low_frequency_authorization(sub, punch, trans, sat)
    sidechain_amount = explicit("sidechain_amount")
    if sidechain_amount is None:
        sidechain_amount = sidechain_amount_from_authorization(low_auth)
    clarity_auth = explicit("clarity_auth")
    if clarity_auth is None:
        clarity_auth = low_auth

    # Only the retained legacy preset engine has the fixed high-shelf cut.
    # Independent no-style/reference mastering must not inherit its compensation.
    vocal_comp_amount = with_default("vocal_comp_amount", 0.4)
    vocal_deess_amount = with_default("vocal_deess_amount", 0.4)
    # 高频降噪推子（0–1，界面默认 0.2）同步驱动人声去嘶声/去电噪：
    # 0% = 0.0（完全关闭）；10% = 0.5；20% 及以上 = 1.0（满额保护性清理）。
    vocal_defizz_amount = explicit("vocal_defizz_amount")
    if vocal_defizz_amount is None:
        vocal_defizz_amount = min(1.0, max(0.0, round(denoise / 0.2, 4)))
    # P2-2 非对称 2 次偶次低频饱和：映射到「饱和」旋钮（0% → 0.0，默认 20% → 0.5，≥40% → 1.0）。
    bass_sat_even = explicit("bass_sat_even")
    if bass_sat_even is None:
        bass_sat_even = min(1.0, max(0.0, round(sat / 0.4, 4)))
    # P2-3 低频 Side 温和收束（Mono-Maker）：母带默认 0.7（90 Hz），显式隐藏参数可覆盖/关闭。
    low_side_amount = with_default("low_side_amount", 0.7)
    legacy_mastering = (params.get("style_mode", backend.DEFAULTS["style_mode"]) == "styled"
                        and not params.get("reference") and "soren" not in (params.get("bypass") or ()))
    vocal_air_db = with_default(
        "vocal_air_db", min(2.0, round(-backend.SOREN_HIGH_SHELF_MID_DB, 4))
        if legacy_mastering else 0.0)
    # 自动清晰恒开（发闷必然有害；有界 ±2dB 且有置信度门控）。显式 False 优先。
    bass_auto_clarity = params.get("bass_auto_clarity")
    bass_auto_clarity = True if bass_auto_clarity is None else bool(bass_auto_clarity)

    # 吉他推子（0–1，0=中性）：更清楚（presence）+ 少浑浊（mud）+ 少毛刺
    # （harsh）+ 电平小幅跟随。离线四轨运行时没有独立吉他轨。
    demucs_model = backend.default_demucs_model()
    notices = []
    if demucs_model == "htdemucs" and guitar > 0:
        notices.append("当前四轨模型不支持独立吉他增强")
        guitar = 0

    mapping = {
        "noise_mode": noise_mode,
        "noise_low_hz": with_default("noise_low_hz", 8000.0),
        "noise_high_hz": with_default("noise_high_hz", 20000.0),
        "noise_max_attenuation_db": with_default("noise_max_attenuation_db", 6.0),
        "sidechain_amount": sidechain_amount,
        "sidechain_attack_ms": with_default("sidechain_attack_ms", 5.0),
        "sidechain_release_ms": with_default("sidechain_release_ms", 150.0),
        "sidechain_max_duck_db": with_default("sidechain_max_duck_db", 6.0),
        "clarity_auth": clarity_auth,
        "demucs_model": demucs_model,
        "vocal_comp_amount": vocal_comp_amount,
        "vocal_deess_amount": vocal_deess_amount,
        "vocal_defizz_amount": vocal_defizz_amount,
        "vocal_air_db": vocal_air_db,
        "bass_auto_clarity": bass_auto_clarity,
        "bass_sat_even": bass_sat_even,
        "resonance_amount": with_default("resonance_amount", backend.DEFAULTS["resonance_amount"]),
        "low_side_amount": low_side_amount,
    }
    if guitar > 0:
        mapping.update(guitar_gain_db=round(1.5 * guitar - 0.75, 4),
                       guitar_mud_cut_db=round(2.5 * guitar, 4),
                       guitar_presence_db=round(4.0 * guitar, 4),
                       guitar_harsh_cut_db=round(1.5 * guitar, 4),
                       guitar_width_db=0.0)
    # 显式隐藏参数一律覆盖映射值（含 guitar/synth 各分项）。
    for key in ("guitar_gain_db", "guitar_mud_cut_db", "guitar_presence_db",
                "guitar_harsh_cut_db", "guitar_width_db",
                "synth_gain_db", "synth_mud_cut_db", "synth_presence_db",
                "synth_harsh_cut_db", "synth_width_db"):
        if params.get(key) is not None:
            mapping[key] = float(params[key])
    return mapping, notices


def width_knob_to_db(value):
    """宽度旋钮 0-1 授权比例 → DSP 的 Side 增益 dB（100% = +12dB）。

    旋钮授权增长量（2026-09-28 语义修订）；DSP 内的占比上限是唯一固定保护，
    不随旋钮变化。隐藏参数显式传 dB 时绕过本映射。"""
    return min(12.0, max(0.0, round(float(value) * 12.0, 4)))


def collect_pipeline_kwargs(params):
    """面板参数 → run_pipeline kwargs（批处理与预览共用同一组装与映射）。

    默认值一律取 backend.DEFAULTS（单一来源，ENG-01）：GUI / CLI / 后端
    不传参时解析出同一套产品默认，不存在隐藏的第二默认。"""
    params = dict(params or {})
    d = backend.DEFAULTS
    params.setdefault("denoise", d["space_denoise"])
    mapping, notices = map_ui_params(params)

    def _stem_params(prefix):
        return {f"{prefix}_{name}": float(params.get(f"{prefix}_{name}", 0.0) or 0.0)
                for name in ("gain_db", "mud_cut_db", "presence_db",
                             "harsh_cut_db", "width_db")}

    kwargs = dict(
        sub_db=float(params.get("sub", d["sub_db"])),
        sat=float(params.get("sat", d["sat"])),
        punch_db=float(params.get("punch", d["punch_db"])),
        trans=float(params.get("trans", d["trans"])),
        space_wet=float(params.get("space", d["space_wet"])),
        space_denoise=float(params.get("denoise", d["space_denoise"])),
        space_width_db=(width_knob_to_db(params["space_width"])
                        if params.get("space_width") is not None
                        else float(d["space_width_db"])),
        vocal_gain_db=float(params.get("vocal", d["vocal_gain_db"])),
        bypass=[b for b in (params.get("bypass") or []) if b],
        quality=int(params.get("quality", d["quality"])),
        guidance=float(params.get("guidance", d["guidance"])),
        genre=params.get("genre", d["genre"]),
        style_mode=params.get("style_mode", d["style_mode"]),
        style_blend=float(params.get("style_blend", d["style_blend"])),
        loudness=params.get("loudness", d["loudness"]),
        density=params.get("density", d["density"]),
        density_scope=params.get("density_scope", d["density_scope"]),
        eq_profile=params.get("eq", d["eq_profile"]),
        reference=params.get("reference") or None,
        device=backend.auto_device(),
    )
    # 旁路仅影响本次任务，保留预设内的开关选择。
    independent = kwargs["style_mode"] != "styled" or kwargs["reference"]
    kwargs["deshimmer"] = (params.get("deshimmer", d["deshimmer"])
                           if independent and not {"reshape", "soren"}.intersection(kwargs["bypass"])
                           else "off")
    kwargs.update(mapping)
    kwargs.update(_stem_params("synth"))
    return kwargs, notices
