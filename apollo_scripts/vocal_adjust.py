"""Vocal balance control relative to the pre-enhancement vocal/accompaniment balance.

平衡增益按立体声注入（v·(g−1)），不再把 Mid 单独灌进两个声道。Mid 拿到的增益与
旧实现逐样本相同（平衡目标、活动门限、误差统计全部不变），Side 同时按同一增益
跟随人声自身的侧向能量——这正是旧中置注入缺的那部分：它只给 Mid 加能量，S/M 被
稀释，母带链再按比例展宽后听感就是"处理完声场反而收窄"。
"""
import argparse
import json
import shutil
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import ndimage, signal

from audio_validation import finite_range, validate_audio_pair
from noise_profile import compensate_high_loss
from bass_enhance import _ar_envelope

FRAME_SECONDS = 0.100
HOP_SECONDS = 0.050
# Historical fixed target retained only for explicitly requested legacy callers.
# Production defaults use each original recording via REFERENCE_MODE.
DEFAULT_BALANCE_TARGET_DB = -3.0  # Explicit legacy target only.
from vocal_config import REFERENCE_MODE, GAIN_LIMIT_DB


def _audio(value, name):
    value = np.asarray(value)
    if value.ndim != 2 or value.shape[1] not in (1, 2):
        raise ValueError(f"{name} must be mono/stereo 2-D audio")
    if not len(value) or not np.isfinite(value).all():
        raise ValueError(f"{name} must contain nonempty finite audio")
    return value.astype(np.float64, copy=False)


def _rate(sr):
    if not np.isfinite(sr) or sr <= 0 or int(sr) != sr:
        raise ValueError("sample rate must be a positive integer")
    return int(sr)


def _mid(audio):
    return audio.mean(axis=1)


def mid_rms_windows(audio, sr, frame_seconds=FRAME_SECONDS, hop_seconds=HOP_SECONDS):
    """Include the final partial window without inventing a negative start index."""
    x = _mid(_audio(audio, "audio"))
    return _power_rms_windows(x * x, sr, frame_seconds, hop_seconds)


def _power_rms_windows(sample_power, sr, frame_seconds=FRAME_SECONDS,
                       hop_seconds=HOP_SECONDS):
    sr = _rate(sr)
    finite_range(frame_seconds, "frame_seconds", 0.001, 1)
    finite_range(hop_seconds, "hop_seconds", 0.001, frame_seconds)
    frame = max(1, round(sr * frame_seconds))
    hop = max(1, round(sr * hop_seconds))
    starts = np.arange(0, max(1, len(sample_power) - frame + 1), hop)
    last = max(0, len(sample_power) - frame)
    if starts[-1] != last:
        starts = np.append(starts, last)
    ends = np.minimum(starts + frame, len(sample_power))
    power = np.r_[0.0, np.cumsum(sample_power)]
    rms = np.sqrt(np.maximum(0, (power[ends] - power[starts]) / (ends - starts)))
    return (starts + ends) / (2 * sr), rms


def vocal_activity_metrics(mix, vocals, sr, frame_seconds=FRAME_SECONDS, hop_seconds=HOP_SECONDS):
    """Shared offline calibration/control windows, not a semantic vocal detector.

    ``active`` is sustained vocal Mid energy excluding obvious (< -30 dB)
    leakage. ``ratio_valid``/``valid`` also require measurable accompaniment.
    ``gate`` holds reliable activity 150 ms then releases to zero in 250 ms.
    Separated instruments can still pass; acapella/Side-only vocals cannot
    supply a reliable Mid balance target. Arrays share ``centers`` in seconds.
    """
    m, v = _audio(mix, "mix"), _audio(vocals, "vocals")
    sr = _rate(sr)
    validate_audio_pair(m, v, sr)
    centers, vr = mid_rms_windows(v, sr, frame_seconds, hop_seconds)
    _, ar = mid_rms_windows(m - v, sr, frame_seconds, hop_seconds)
    on = max(1e-6, float(np.percentile(vr, 95)) * .10)
    off = on * .5
    ratio = np.full(len(vr), np.nan)
    good = (vr > 1e-12) & (ar > 1e-12)
    ratio[good] = 20 * np.log10(vr[good] / ar[good])
    leakage = good & (ratio < -30)
    active = np.zeros(len(vr), dtype=bool)
    state = False
    for i, x in enumerate(vr):
        state = bool(x >= (off if state else on) and not leakage[i])
        active[i] = state

    def segments(mask):
        edges = np.diff(np.r_[False, mask, False].astype(int))
        return zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1))

    # Offline lookahead rejects isolated windows, rather than delaying every
    # onset by a confirmation timer. Sub-100 ms clips conservatively bypass.
    for start, end in segments(active):
        duration = min(len(m) / sr, centers[end-1] - centers[start] + hop_seconds)
        if duration < .100 - 1e-9:
            active[start:end] = False
    ratio_valid = active & (ar > np.maximum(1e-6, vr * .01)) & good
    gate = np.zeros(len(centers))
    for start, end in segments(ratio_valid):
        # Smooth onset; steady audio starting at the file boundary needs no fade.
        attack = (np.ones(end-start) if start == 0 else
                  np.clip((centers[start:end] - centers[start] + hop_seconds) / .100, 0, 1))
        gate[start:end] = np.maximum(gate[start:end], attack)
        last = centers[end-1]
        stop = np.searchsorted(centers, last + .150 + .250, side="right")
        release = np.clip((centers[end:stop] - last - .150) / .250, 0, 1)
        tail = attack[-1] * (1 - release * release * (3 - 2 * release))
        gate[end:stop] = np.maximum(gate[end:stop], tail)
    return {"centers": centers, "vocal_rms": vr, "accompaniment_rms": ar,
            "ratio_db": ratio, "active": active, "ratio_valid": ratio_valid,
            "valid": ratio_valid, "gate": gate, "leakage": leakage,
            "on_threshold": on, "off_threshold": off}


def reference_mid_prominence_metrics(reference_mix, reference_vocals, sr,
                                      current_mix=None, current_vocals=None,
                                      frame_seconds=FRAME_SECONDS, hop_seconds=HOP_SECONDS):
    """Ratios are residual estimates, not a separation confidence score."""
    rm = _audio(reference_mix, "reference-mix")
    rv = _audio(reference_vocals, "reference-vocals")
    validate_audio_pair(rm, rv, sr)
    cm = rm if current_mix is None else _audio(current_mix, "current-mix")
    cv = rv if current_vocals is None else _audio(current_vocals, "current-vocals")
    validate_audio_pair(rm, cm, sr)
    validate_audio_pair(cm, cv, sr)
    def rms(x):
        return mid_rms_windows(x, sr, frame_seconds, hop_seconds)
    centers, vr = rms(rv)
    _, ar = rms(rm - rv)
    _, vc = rms(cv)
    _, ac = rms(cm - cv)
    def ratio(v, a):
        result = np.full(len(v), np.nan)
        good = (v > 1e-12) & (a > 1e-12)
        result[good] = 20 * np.log10(v[good] / a[good])
        return result
    # Activity is relative to vocal energy, never correlation with a loud accompaniment.
    active = vr >= max(1e-6, float(vr.max()) * 0.05)
    ref_floor = np.maximum(1e-6, vr * 0.01)
    cur_floor = np.maximum(1e-6, vc * 0.01)
    valid = active & (ar > ref_floor) & (ac > cur_floor) & (vc > 1e-8)
    return {"centers": centers, "reference_ratio_db": ratio(vr, ar),
            "current_ratio_db": ratio(vc, ac), "active": active, "valid": valid}


def _json_numbers(values):
    return [float(v) if np.isfinite(v) else None for v in values]


# ── 人声有界压缩（opt-in，amount=0 精确恒等）───────────────────────────
# 设计约束：宽带动态增益（不改频谱 → 空气感不受频谱损失）；增益衰减有硬上限；
# 包络有限斜率（attack 15ms / release 150ms），不逐样本抽动；阈值取活动窗口
# 电平的 P55（只压更响的部分，不抬安静的句子）；立体声联动同一曲线。
VOCAL_COMP_MAX_GR_DB = 4.5
VOCAL_COMP_ATTACK_S = 0.015
VOCAL_COMP_RELEASE_S = 0.150


def apply_vocal_compression(vocals, sr, amount, report=None):
    """Bounded broadband vocal compression; returns input exactly when amount == 0.

    Threshold sits at the P55 of active window levels, so only the louder
    portion above the median gets reduced. The reduction is a single linked
    gain curve applied to both channels — spectral content (including air)
    is untouched by design.
    """
    v = _audio(vocals, "vocals")
    sr = _rate(sr)
    amount = finite_range(amount, "vocal-comp-amount", 0.0, 1.0)
    if amount == 0:
        if report is not None:
            report.update({"applied": False, "amount": 0.0})
        return v
    centers, rms = _power_rms_windows(np.mean(v * v, axis=1), sr)
    level_db = 20 * np.log10(np.maximum(rms, 1e-9))
    active = rms > 1e-6
    if not active.any():
        if report is not None:
            report.update({"applied": False, "reason": "silence", "amount": float(amount)})
        return v
    threshold_db = float(np.percentile(level_db[active], 55))
    over = np.clip(level_db - threshold_db, 0, None)
    # 0.4 ≈ 2.2:1 表观压缩比；amount 线性缩放强度与上限。
    gr_db = np.minimum(over * 0.4 * amount, VOCAL_COMP_MAX_GR_DB * amount)
    gr_db[~active] = 0.0
    # 有限斜率包络（attack/release 一阶），插值到样本；立体声共用同一曲线。
    # 复用 bass_enhance._ar_envelope（Numba JIT，fastmath=False），与原循环逐位等价。
    sample_gr = np.interp(np.arange(len(v)) / sr, centers, gr_db,
                          left=gr_db[0] if len(gr_db) else 0.0, right=0.0)
    pole_a = -np.expm1(-1.0 / (sr * VOCAL_COMP_ATTACK_S))
    pole_r = -np.expm1(-1.0 / (sr * VOCAL_COMP_RELEASE_S))
    smoothed = _ar_envelope(sample_gr, pole_a, pole_r)
    out = v * (10 ** (-smoothed / 20.0))[:, None]
    if not np.isfinite(out).all():
        raise RuntimeError("vocal compression produced non-finite samples")
    if report is not None:
        report.update({"applied": True, "amount": float(amount),
                       "threshold_db": threshold_db,
                       "max_gr_db": float(VOCAL_COMP_MAX_GR_DB * amount),
                       "gr_p50_db": float(np.percentile(smoothed, 50)),
                       "gr_p95_db": float(np.percentile(smoothed, 95)),
                       "gr_max_db": float(smoothed.max()),
                       "attack_s": VOCAL_COMP_ATTACK_S, "release_s": VOCAL_COMP_RELEASE_S,
                       "scope": "broadband linked gain on vocal stem; spectrum untouched"})
    return out


# ── 人声有界去齿音（De-Esser，opt-in，amount=0 精确恒等）──────────────────
# 经典分频相对齿音检测（5–9.5 kHz 齿音带 vs 300–3500 Hz 主体带）：
#   - 正常元音歌唱时主体带能量远高于齿音带，不触发（保留人声亮度与空气感）；
#   - 仅当齿音带相对主体带超过 −6 dB 阈值时，平滑衰减齿音带分量（≤4.0×amount dB）；
#   - 立体声功率域联动检测（左右共用单条衰减曲线，反相不抵消），零相位带通精确重组，
#     带外频率（含 >10 kHz 空气感与中低频主体）不受影响。
VOCAL_DEESS_LO_HZ = 5000.0
VOCAL_DEESS_HI_HZ = 9500.0
VOCAL_DEESS_REF_LO_HZ = 300.0
VOCAL_DEESS_REF_HI_HZ = 3500.0
VOCAL_DEESS_RATIO_THRESHOLD_DB = -6.0
VOCAL_DEESS_MAX_GR_DB = 4.0
VOCAL_DEESS_ENV_MS = 5.0
VOCAL_DEESS_ATTACK_S = 0.002
VOCAL_DEESS_RELEASE_S = 0.040


def apply_vocal_deesser(vocals, sr, amount, report=None):
    """Bounded split-band vocal de-esser; exact identity when amount == 0."""
    v = _audio(vocals, "vocals")
    sr = _rate(sr)
    amount = finite_range(amount, "vocal-deess-amount", 0.0, 1.0)
    if amount == 0.0 or sr * 0.45 <= VOCAL_DEESS_LO_HZ:
        if report is not None:
            report.update({"applied": False, "amount": float(amount)})
        return v
    sib_hi = min(VOCAL_DEESS_HI_HZ, sr * 0.45)
    sib_sos = signal.butter(2, [VOCAL_DEESS_LO_HZ, sib_hi], btype="bandpass", fs=sr, output="sos")
    ref_sos = signal.butter(2, [VOCAL_DEESS_REF_LO_HZ, min(VOCAL_DEESS_REF_HI_HZ, sr * 0.45)],
                            btype="bandpass", fs=sr, output="sos")
    sib = signal.sosfiltfilt(sib_sos, v, axis=0, padlen=0)
    ref = signal.sosfiltfilt(ref_sos, v, axis=0, padlen=0)
    win = max(1, round(sr * VOCAL_DEESS_ENV_MS / 1000.0))
    kernel = np.ones(win, dtype=np.float64) / win
    sib_pow = np.convolve(np.mean(sib * sib, axis=1), kernel, mode="same")
    ref_pow = np.convolve(np.mean(ref * ref, axis=1), kernel, mode="same")
    sib_rms = np.sqrt(np.maximum(sib_pow, 0.0))
    ref_rms = np.sqrt(np.maximum(ref_pow, 0.0))
    floor = max(1e-6, float(np.percentile(sib_rms, 95)) * 0.05)
    active = sib_rms > floor
    if not active.any():
        if report is not None:
            report.update({"applied": False, "reason": "no_sibilance", "amount": float(amount)})
        return v
    ratio_db = 20.0 * np.log10((sib_rms + 1e-12) / (ref_rms + 1e-12))
    over = np.clip(ratio_db - VOCAL_DEESS_RATIO_THRESHOLD_DB, 0.0, None)
    target_gr = np.where(active, np.minimum(over * 0.5 * amount, VOCAL_DEESS_MAX_GR_DB * amount), 0.0)
    if float(target_gr.max()) <= 1e-9:
        if report is not None:
            report.update({"applied": False, "reason": "below_threshold", "amount": float(amount)})
        return v
    pole_a = -np.expm1(-1.0 / (sr * VOCAL_DEESS_ATTACK_S))
    pole_r = -np.expm1(-1.0 / (sr * VOCAL_DEESS_RELEASE_S))
    gr_db = _ar_envelope(target_gr, pole_a, pole_r)
    gain = 10.0 ** (-gr_db / 20.0)
    out = v + (gain[:, None] - 1.0) * sib
    if not np.isfinite(out).all():
        raise RuntimeError("vocal de-esser produced non-finite samples")
    if report is not None:
        report.update({"applied": True, "amount": float(amount),
                       "band_hz": [VOCAL_DEESS_LO_HZ, sib_hi],
                       "max_gr_db": float(VOCAL_DEESS_MAX_GR_DB * amount),
                       "gr_p95_db": float(np.percentile(gr_db, 95)),
                       "gr_max_db": float(gr_db.max()),
                       "scope": "split-band linked sibilance attenuation; band-outside untouched"})
    return out


# ── 人声 AI 嘶声 / 电噪平滑抑制（De-Fizz，opt-in，amount=0 精确恒等）───────
# 针对 AI 神经声码器（Suno 类）伴随人声调制的宽带“莎莎声 / 电流声”：
#   - 仅作用 ≥5 kHz（4.5–5.5 kHz 余弦过渡），4.5 kHz 以下人声主体/清晰度零触碰；
#   - 识别高谱平坦度（SFM > 0.35）噪声态内容，并重点压平 7.5 kHz 以上反常高于
#     5.5–7.5 kHz 基准的 AI 声码器高频隆起（如 8.5–11.5 kHz 白噪峰）；
#   - 保留真实谐波峰（tonal_guard），并对增益掩码做时频二维高斯平滑，杜绝“水声”；
#   - 立体声人声在 ≥5 kHz 出现低相干（LR_coh < 0.25）的高平坦度侧向电噪时，
#     仅对 Side 施加额外有界衰减，保持中置人声清晰与左右对称。
VOCAL_DEFIZZ_LO_HZ = 5000.0
VOCAL_DEFIZZ_HI_HZ = 18000.0
VOCAL_DEFIZZ_FFT = 2048
VOCAL_DEFIZZ_HOP = 512
VOCAL_DEFIZZ_BLOCK_S = 8.0
VOCAL_DEFIZZ_CONTEXT_S = 1.0
VOCAL_DEFIZZ_BASE_MAX_DB = 5.0
VOCAL_DEFIZZ_HUMP_MAX_DB = 4.5
VOCAL_DEFIZZ_TOTAL_MAX_DB = 9.0
VOCAL_DEFIZZ_SIDE_MAX_DB = 4.0


def _defizz_chunk(chunk, sr, amount):
    """Process one (frames, ch) chunk with smooth harmonic-preserving fizz attenuation."""
    n_ch = chunk.shape[1]
    nperseg = min(VOCAL_DEFIZZ_FFT, len(chunk))
    if nperseg < 16:
        return chunk.copy(), 0.0, 0.0
    noverlap = min(nperseg - VOCAL_DEFIZZ_HOP, nperseg * 3 // 4)
    hop = max(1, nperseg - noverlap)
    noverlap = nperseg - hop
    spectra = [signal.stft(chunk[:, c], sr, nperseg=nperseg, noverlap=noverlap)[2]
               for c in range(n_ch)]
    f = np.fft.rfftfreq(nperseg, 1.0 / sr)
    hi_limit = min(VOCAL_DEFIZZ_HI_HZ, sr * 0.48)
    if hi_limit <= VOCAL_DEFIZZ_LO_HZ:
        return chunk.copy(), 0.0, 0.0

    power = np.mean([np.abs(Z) ** 2 for Z in spectra], axis=0)
    mag = np.sqrt(power)
    # 5.5-7.5 kHz 平均功率密度作为自然高频滚降基准，用于识别 ≥7.5 kHz 的 AI 异常隆起。
    ref_mask = (f >= 5500.0) & (f < min(7500.0, hi_limit))
    ref_density = (np.mean(power[ref_mask], axis=0)
                   if np.any(ref_mask) else np.zeros(power.shape[1]))
    # 活跃门限：静音段不乱动
    active_e = np.sum(power[(f >= 200.0) & (f < hi_limit)], axis=0)
    active_floor = max(1e-12, float(np.percentile(active_e, 95)) * 1e-4)
    active = active_e > active_floor

    att_db = np.zeros_like(mag)
    side_extra_db = np.zeros_like(mag)
    local_med = ndimage.median_filter(mag, size=(9, 1), mode="nearest")
    tonal_guard = np.clip((3.0 - mag / np.maximum(local_med, 1e-12)) / 2.0, 0.0, 1.0)
    tonal_guard = ndimage.gaussian_filter(tonal_guard, sigma=(1.0, 1.0), mode="nearest")

    for lo in np.arange(VOCAL_DEFIZZ_LO_HZ, hi_limit, 1000.0):
        hi = min(lo + 1000.0, hi_limit)
        sel = (f >= lo) & (f < hi)
        if np.count_nonzero(sel) < 4:
            continue
        pb = np.maximum(power[sel], 1e-24)
        band_density = np.mean(pb, axis=0)
        sfm = np.exp(np.mean(np.log(pb), axis=0)) / band_density
        fizz = np.clip((sfm - 0.35) / 0.25, 0.0, 1.0) * active
        if lo >= 7500.0 and np.any(ref_mask):
            hump_db = 10.0 * np.log10(band_density / np.maximum(ref_density, 1e-24))
            hump = np.clip((hump_db + 2.0) / 8.0, 0.0, 1.0)
        else:
            hump = 0.0
        band_att = np.minimum(
            (VOCAL_DEFIZZ_BASE_MAX_DB * fizz + VOCAL_DEFIZZ_HUMP_MAX_DB * fizz * hump) * amount,
            VOCAL_DEFIZZ_TOTAL_MAX_DB * amount,
        )
        att_db[sel] = band_att[None, :] * tonal_guard[sel]
        if n_ch == 2:
            zl, zr = spectra[0][sel], spectra[1][sel]
            denom = np.sqrt(np.maximum(np.sum(np.abs(zl) ** 2, axis=0)
                                       * np.sum(np.abs(zr) ** 2, axis=0), 1e-24))
            coh = np.sum((zl.conj() * zr).real, axis=0) / denom
            incoh = np.clip((0.25 - coh) / 0.35, 0.0, 1.0)
            s_att = (VOCAL_DEFIZZ_SIDE_MAX_DB * amount * fizz * incoh)
            side_extra_db[sel] = s_att[None, :] * tonal_guard[sel]

    # 时频二维平滑，彻底消除逐 bin 门限引起的水声/音乐噪声。
    att_db = ndimage.gaussian_filter(att_db, sigma=(2.5, 2.0), mode="nearest")
    side_extra_db = ndimage.gaussian_filter(side_extra_db, sigma=(2.5, 2.0), mode="nearest")

    # 4.5-5.5 kHz 余弦过渡，保证 <4.5 kHz 精确零触碰。
    lo_taper = 0.5 - 0.5 * np.cos(np.pi * np.clip((f - 4500.0) / 1000.0, 0.0, 1.0))
    hi_taper = 0.5 - 0.5 * np.cos(np.pi * np.clip((hi_limit - f) / 1000.0, 0.0, 1.0))
    taper = (lo_taper * hi_taper)[:, None]
    att_db = np.clip(att_db * taper, 0.0, VOCAL_DEFIZZ_TOTAL_MAX_DB * amount)
    side_extra_db = np.clip(side_extra_db * taper, 0.0, VOCAL_DEFIZZ_SIDE_MAX_DB * amount)

    if not np.any(att_db > 1e-6) and not np.any(side_extra_db > 1e-6):
        return chunk.copy(), 0.0, 0.0

    gain_common = 10.0 ** (-att_db / 20.0)
    if n_ch == 2:
        zm = 0.5 * (spectra[0] + spectra[1]) * gain_common
        zs = 0.5 * (spectra[0] - spectra[1]) * gain_common * (10.0 ** (-side_extra_db / 20.0))
        out_spectra = [zm + zs, zm - zs]
    else:
        out_spectra = [spectra[0] * gain_common]

    # Delta reconstruction keeps <4.5 kHz bit-exact untouched.
    outs = []
    for Z_orig, Z_new in zip(spectra, out_spectra):
        _, delta = signal.istft(Z_new - Z_orig, sr, nperseg=nperseg, noverlap=noverlap)
        if len(delta) < len(chunk):
            delta = np.pad(delta, (0, len(chunk) - len(delta)))
        outs.append(chunk[:, len(outs)] + delta[:len(chunk)])
    out = np.column_stack(outs)
    high_bins = (f >= VOCAL_DEFIZZ_LO_HZ) & (f < hi_limit)
    max_att = float(np.max(att_db[high_bins])) if np.any(high_bins) else 0.0
    max_side = float(np.max(side_extra_db[high_bins])) if np.any(high_bins) else 0.0
    return out, max_att, max_side


def apply_vocal_defizz(vocals, sr, amount, report=None):
    """Bounded harmonic-preserving AI vocal de-fizz / de-buzz; exact identity when amount == 0."""
    v = _audio(vocals, "vocals")
    sr = _rate(sr)
    amount = finite_range(amount, "vocal-defizz-amount", 0.0, 1.0)
    if amount == 0.0 or sr * 0.48 <= VOCAL_DEFIZZ_LO_HZ:
        if report is not None:
            report.update({"applied": False, "amount": float(amount)})
        return v
    if not np.any(v):
        if report is not None:
            report.update({"applied": False, "reason": "silence", "amount": float(amount)})
        return v
    block = max(VOCAL_DEFIZZ_FFT, int(VOCAL_DEFIZZ_BLOCK_S * sr) // VOCAL_DEFIZZ_HOP * VOCAL_DEFIZZ_HOP)
    context = int(VOCAL_DEFIZZ_CONTEXT_S * sr) // VOCAL_DEFIZZ_HOP * VOCAL_DEFIZZ_HOP
    out = np.empty_like(v)
    max_att = 0.0
    max_side = 0.0
    for start in range(0, len(v), block):
        end = min(start + block, len(v))
        lo = max(0, start - context)
        hi = min(len(v), end + context)
        processed, att_c, side_c = _defizz_chunk(v[lo:hi], sr, amount)
        out[start:end] = processed[start - lo:end - lo]
        max_att = max(max_att, att_c)
        max_side = max(max_side, side_c)
    if not np.isfinite(out).all():
        raise RuntimeError("vocal de-fizz produced non-finite samples")
    applied = max_att > 0.05 or max_side > 0.05
    if report is not None:
        report.update({"applied": bool(applied), "amount": float(amount),
                       "band_hz": [VOCAL_DEFIZZ_LO_HZ, min(VOCAL_DEFIZZ_HI_HZ, sr * 0.48)],
                       "max_broadband_att_db": round(max_att, 3),
                       "max_side_extra_att_db": round(max_side, 3),
                       "scope": "smooth harmonic-preserving >=5kHz fizz + incoherent Side attenuation"})
    return compensate_high_loss(v, out, sr, amount) if applied else v


# ── 人声空气 EQ（只加不削；与母带 8kHz 高架联动）───────────────────────
# 母带链（soren_original.high_shelf_gain_db_mid）在 8kHz 以上对人声 Mid 有
# −1.5dB 的固定收敛。空气补偿 = 该衰减的镜像（只补到不超过原空气感，不额外
# 增益超过 cap）；显式传入的 air_db 覆盖镜像值。任何路径都不会削减人声高频。
VOCAL_AIR_FC = 11000.0
VOCAL_AIR_MAX_DB = 2.0


def apply_vocal_air(vocals, sr, air_db, report=None):
    """High-shelf air lift on the vocal stem; boost-only by contract."""
    v = _audio(vocals, "vocals")
    sr = _rate(sr)
    air_db = finite_range(air_db, "vocal-air-db", 0.0, 6.0)
    if air_db == 0:
        if report is not None:
            report.update({"applied": False, "air_db": 0.0})
        return v
    shelf = _air_shelf(v, sr, VOCAL_AIR_FC, air_db)
    if not np.isfinite(shelf).all():
        raise RuntimeError("vocal air EQ produced non-finite samples")
    if report is not None:
        report.update({"applied": True, "air_db": float(air_db),
                       "fc_hz": VOCAL_AIR_FC, "boost_only": True})
    return shelf


def _air_shelf(x, sr, fc, gain_db, q=0.7071):
    """high-shelf：模拟原型 + 双线性 + filtfilt（与 stem_enhance 同设计族，
    任意 G>0 恒稳定；filtfilt 幅频取平方，单次按 gain_db/2 设计）。"""
    if gain_db == 0.0:
        return np.asarray(x, dtype=np.float64).copy()
    G = 10 ** (gain_db / 40.0)
    w0 = 2.0 * sr * np.tan(np.pi * fc / sr)
    g4 = G ** 0.25
    num = [np.sqrt(G), g4 * w0 / q, w0 * w0]
    den = [1.0 / np.sqrt(G), w0 / (g4 * q), w0 * w0]
    b, a = signal.bilinear(num, den, fs=sr)
    return signal.filtfilt(b, a, np.asarray(x, dtype=np.float64), axis=0, padlen=0)


def _spatial(audio):
    mid = _mid(audio)
    side = (audio[:, 0] - audio[:, -1]) * 0.5
    return {"mid_rms": float(np.sqrt(np.mean(mid * mid))),
            "side_rms": float(np.sqrt(np.mean(side * side)))}


def _masking_eq(residual, vocals, sr, metrics, frame_seconds=FRAME_SECONDS,
                hop_seconds=HOP_SECONDS):
    """Fixed bandpass deltas on residual Mid only; no coefficient modulation.

    Each unity-peak band gets half the linear 1.5 dB attenuation budget.
    This bounds the frozen-envelope frequency response, not instantaneous
    waveform amplitude or perceptual masking/separation accuracy.
    """
    centers = metrics["centers"]
    times = np.arange(len(residual)) / sr
    result = np.zeros(len(residual))
    envelopes = []
    band_reports = []
    budget = (1 - 10 ** (-1.5 / 20)) / 2
    for frequency in (1500.0, 3000.0):
        envelope = np.zeros(len(centers))
        if frequency < sr * .45:
            b, a = signal.iirpeak(frequency, Q=.8, fs=sr)
            accompaniment_band = signal.lfilter(b, a, _mid(residual))
            vocal_band = signal.lfilter(b, a, _mid(vocals))
            _, ar = mid_rms_windows(accompaniment_band[:, None], sr, frame_seconds, hop_seconds)
            _, vr = mid_rms_windows(vocal_band[:, None], sr, frame_seconds, hop_seconds)
            reliable = (metrics["ratio_valid"] &
                        (vr > np.maximum(1e-6, metrics["vocal_rms"] * .10)))
            request = np.where(reliable, np.clip((ar / np.maximum(vr, 1e-12) - .5) / 1.5, 0, 1), 0)
            previous = 0.0
            hold_until = -1.0
            for i, now in enumerate(centers):
                dt = min(HOP_SECONDS, now) if i == 0 else now - centers[i-1]
                if request[i] > 0:
                    hold_until = now + .200
                target = request[i] if request[i] > 0 else (previous if now < hold_until else 0)
                # Finite slew, not asymptotic release; zero within 500 ms.
                previous += np.clip(target - previous, -dt / .500, dt / .100)
                envelope[i] = np.clip(previous, 0, 1)
            sample_envelope = np.interp(times, np.r_[0, centers, centers[-1] + .700],
                                        np.r_[0, envelope, 0])
            result -= budget * accompaniment_band * sample_envelope
        envelopes.append(envelope)
        band_reports.append({"center_hz": frequency, "q": .8,
                             "max_envelope": float(envelope.max()),
                             "envelope": _json_numbers(envelope)})
    return result[:, None], {"bands": band_reports, "max_total_attenuation_db": 1.5,
        "linear_delta_budget": 2 * budget, "attack_ms": 100, "hold_ms": 200,
        "release_ms": 500, "scope": "accompaniment_residual_mid_only",
        "max_used_linear_budget": float(budget * np.max(np.sum(envelopes, axis=0))),
        "bound_interpretation": "Frozen-envelope frequency response; not instantaneous sample gain."}


def apply_mid_prominence_control(in_mix, vocals, sr, user_gain_db=0.0,
                                 reference_mix=None, reference_vocals=None,
                                 frame_seconds=FRAME_SECONDS, hop_seconds=HOP_SECONDS,
                                 vocal_scale=1.0, return_report=False,
                                 balance_target_db=None, balance_mode=None,
                                 comp_amount=0.0, air_db=None, deess_amount=0.0,
                                 defizz_amount=0.0):
    """Return unnormalized audio; reports measure estimated sources before mastering.

    vocal_scale follows ONLY global attenuation upstream. Separation leakage and
    unscaled stem deltas remain part of the accompaniment residual estimate.
    comp_amount: bounded broadband vocal compression (0 = off, exact).
    deess_amount: bounded split-band vocal de-esser (0 = off, exact).
    defizz_amount: bounded >=5kHz harmonic-preserving vocal de-fizz (0 = off, exact).
    air_db: boost-only high-shelf air lift; None = off (exact). The caller is
    responsible for any mastering-EQ coordination (UI mapping mirrors the
    mastering high-shelf cut so vocal air survives the final shelf).
    """
    mix = _audio(in_mix, "in-mix")
    raw_v = _audio(vocals, "vocals")
    sr = _rate(sr)
    user = finite_range(user_gain_db, "vocal-gain-db", -12, 12)
    target_db = None if balance_target_db is None else finite_range(
        balance_target_db, "balance-target-db", -np.finfo(float).max, np.finfo(float).max)
    scale = finite_range(vocal_scale, "vocal-scale", np.finfo(float).tiny, 1)
    validate_audio_pair(mix, raw_v, sr)
    if reference_vocals is not None and reference_mix is None:
        raise ValueError("reference-vocals requires reference-mix")
    v = raw_v * scale
    comp_report = {"applied": False}
    deess_report = {"applied": False}
    defizz_report = {"applied": False}
    air_report = {"applied": False}
    extra_delta = None
    comp_amount = finite_range(comp_amount, "vocal-comp-amount", 0.0, 1.0)
    deess_amount = finite_range(deess_amount, "vocal-deess-amount", 0.0, 1.0)
    defizz_amount = finite_range(defizz_amount, "vocal-defizz-amount", 0.0, 1.0)
    air_value = 0.0 if air_db is None else finite_range(
        float(air_db), "vocal-air-db", 0.0, 6.0)
    if comp_amount > 0:
        v = apply_vocal_compression(v, sr, comp_amount, report=comp_report)
    if deess_amount > 0:
        v = apply_vocal_deesser(v, sr, deess_amount, report=deess_report)
    if defizz_amount > 0:
        v = apply_vocal_defizz(v, sr, defizz_amount, report=defizz_report)
    if air_value > 0:
        v = apply_vocal_air(v, sr, air_value, report=air_report)
    if comp_amount > 0 or deess_amount > 0 or defizz_amount > 0 or air_value > 0:
        extra_delta = v - raw_v * scale
    # The current vocal and accompaniment estimates must describe the same
    # signal. Otherwise the removed vocal energy is mistaken for accompaniment.
    working_mix = mix if extra_delta is None else mix + extra_delta
    metrics = None
    auto_metrics = None
    sample_db = np.full(len(mix), user)
    limited = np.zeros(0, dtype=bool)
    original_mode = balance_mode == REFERENCE_MODE
    if balance_mode not in (None, REFERENCE_MODE):
        raise ValueError("unknown balance mode")
    if original_mode and (reference_mix is None or reference_vocals is None):
        raise ValueError("original reference mode requires explicit original mix and vocals")
    reference_median = None
    if target_db is not None or original_mode:
        finite_range(user, "Mid target dB", -6, 6)
        # Auto takes precedence, but supplied references must still be valid.
        if reference_mix is not None:
            rm = _audio(reference_mix, "reference-mix")
            rv = _audio(raw_v if reference_vocals is None else reference_vocals, "reference-vocals")
            validate_audio_pair(mix, rm, sr)
            validate_audio_pair(rm, rv, sr)
        auto_metrics = vocal_activity_metrics(working_mix, v, sr, frame_seconds, hop_seconds)
        centers, valid = auto_metrics["centers"], auto_metrics["ratio_valid"]
        ratio = auto_metrics["ratio_db"]
        if original_mode:
            reference_metrics = vocal_activity_metrics(rm, rv, sr, frame_seconds, hop_seconds)
            # The identical intersection mask evaluates BOTH medians, never
            # median(window differences). Original activity owns eligibility.
            valid = valid & reference_metrics["ratio_valid"]
            auto_metrics["ratio_valid"] = auto_metrics["valid"] = valid
            auto_metrics["gate"] = auto_metrics["gate"] * valid
            reference_median = float(np.median(reference_metrics["ratio_db"][valid])) if valid.any() else None
            target_db = reference_median if reference_median is not None else 0.0
        median_ratio = float(np.median(ratio[valid])) if valid.any() else None
        desired_gain = target_db + user - median_ratio if median_ratio is not None else 0.0
        fixed_gain = float(np.clip(desired_gain, -GAIN_LIMIT_DB, GAIN_LIMIT_DB))
        limited = valid & (abs(desired_gain - fixed_gain) > 1e-8)
        sample_db.fill(fixed_gain)
        vocal_delta = v * np.expm1(fixed_gain*np.log(10)/20)
        eq_delta, eq_report = _masking_eq(working_mix - v, v, sr, auto_metrics,
                                         frame_seconds, hop_seconds)
        delta = vocal_delta + eq_delta
    elif reference_mix is not None:
        finite_range(user, "Mid target dB", -6, 6)
        metrics = reference_mid_prominence_metrics(
            reference_mix, raw_v if reference_vocals is None else reference_vocals,
            sr, working_mix, v, frame_seconds, hop_seconds)
        valid = metrics["valid"]
        correction = np.zeros(len(valid))
        correction[valid] = (metrics["reference_ratio_db"][valid]
                             - metrics["current_ratio_db"][valid])
        desired = user + correction
        low, high = (0.0, 9.0) if user > 0 else (-9.0, 0.0)
        bounded = np.clip(user + np.clip(correction, -3, 3), low, high)
        limited = valid & (np.abs(bounded - desired) > 1e-8)
        if user == 0:
            bounded[:] = 0
            limited[:] = False
        # Smooth calibration, not the user's constant offset. 150 ms avoids
        # chasing individual syllables; interpolation keeps the envelope continuous.
        smooth = bounded.copy()
        centers = metrics["centers"]
        for index in range(1, len(smooth)):
            alpha = -np.expm1(-(centers[index] - centers[index - 1]) / 0.150)
            smooth[index] = smooth[index - 1] + alpha * (bounded[index] - smooth[index - 1])
        sample_db = np.interp(np.arange(len(mix)) / sr, centers, smooth)
        delta = v * np.expm1(sample_db * np.log(10) / 20)[:, None]
    else:
        # Standalone callers without a reference retain the legacy full-stem gain.
        delta = v * np.expm1(user * np.log(10) / 20)
    out = mix.copy() if (user == 0 and auto_metrics is None and extra_delta is None) \
        else working_mix + delta
    if not np.isfinite(out).all():
        raise ValueError("non-finite control output")
    if not return_report:
        return out
    report = {"schema_version": 1, "mode": "auto_fixed_target" if auto_metrics is not None else ("mid_ratio" if metrics is not None else "legacy_stem_gain"),
              "target_offset_db": user, "fixed_baseline_db": target_db, "vocal_scale": scale,
              "bypass": user == 0 and target_db is None and extra_delta is None,
              "comp": comp_report, "deess": deess_report, "defizz": defizz_report, "air": air_report,
              "sample_rate": sr, "frames": len(mix), "channels": mix.shape[1],
              "evaluation_endpoint": "pre_master", "source_model": "vocals plus accompaniment residual estimate",
              "actual_gain_min_db": float(sample_db.min()), "actual_gain_max_db": float(sample_db.max()),
              "gain_max_step_db": float(np.max(np.abs(np.diff(sample_db)), initial=0)),
              "before": _spatial(mix), "after": _spatial(out)}
    if auto_metrics is not None:
        estimated_v = v + vocal_delta
        estimated_a = working_mix - v + eq_delta
        _, after_vr = mid_rms_windows(estimated_v, sr, frame_seconds, hop_seconds)
        _, after_ar = mid_rms_windows(estimated_a, sr, frame_seconds, hop_seconds)
        measured = 20 * np.log10(np.maximum(after_vr, 1e-12) / np.maximum(after_ar, 1e-12))
        errors = measured[valid] - (target_db + user)
        report.update({"algorithm": "stable_mid_gain_residual_dynamic_eq_v1",
                       "fixed_vocal_mid_gain_db": fixed_gain,
                       "requested_target_db": target_db + user,
                       "median_input_ratio_db": median_ratio,
                       "gain_bounds_db": [-9, 9], "gain_is_activity_gated": False,
                       "limited_window_count": int(limited.sum()),
                       "eq": eq_report,
                       "eq_gate": "reliable vocal activity AND band vocal energy AND accompaniment masking; finite hold/release",
                       "estimated_ratio_error_p50_db": float(np.median(errors)) if len(errors) else None,
                       "estimated_absolute_ratio_error_p95_db": float(np.percentile(abs(errors), 95)) if len(errors) else None,
                       "reconstruction_max_error": float(np.max(abs(out - (estimated_v + estimated_a))))})
        report.update({"active_window_count": int(auto_metrics["active"].sum()),
                       "ratio_valid_window_count": int(auto_metrics["ratio_valid"].sum()),
                       "windows": {"center_seconds": _json_numbers(auto_metrics["centers"]),
                                   "active": auto_metrics["active"].tolist(), "ratio_valid": auto_metrics["ratio_valid"].tolist(),
                                   "ratio_db": _json_numbers(auto_metrics["ratio_db"]),
                                   "gain_db": _json_numbers(sample_db[::max(1, round(sr*hop_seconds))])},
                       "limitations": "Energy/confidence heuristic, not semantic VAD; leakage and acapella ratios are invalid."})
    if original_mode:
        report.update(schema_version=2, mode=REFERENCE_MODE, algorithm=REFERENCE_MODE,
                      target_source="original_input_htdemucs", median_reference_ratio_db=reference_median,
                      estimator="median(reference[matched_valid])-median(current[matched_valid])+offset",
                      reference_scale=1.0, reference_and_current_same_mask=True,
                      matched_valid_mask=valid.tolist(),
                      median_output_ratio_db=float(np.median(measured[valid])) if valid.any() else None,
                      median_target_error_db=float(np.median(measured[valid]) - target_db - user) if valid.any() else None)
    if metrics is not None:
        v_out = v + (out - working_mix)
        measured = reference_mid_prominence_metrics(reference_mix,
            raw_v if reference_vocals is None else reference_vocals, sr, out, v_out,
            frame_seconds, hop_seconds)
        target = metrics["reference_ratio_db"] + user
        errors = measured["current_ratio_db"] - target
        valid = metrics["valid"] & np.isfinite(errors)
        report.update({"frame_ms": frame_seconds * 1000, "hop_ms": hop_seconds * 1000,
                       "window_count": len(valid), "active_window_count": int(metrics["active"].sum()),
                       "valid_window_count": int(valid.sum()), "valid_coverage": float(valid.mean()),
                       "fallback_window_count": int((~valid).sum()), "limited_window_count": int(limited.sum()),
                       "absolute_error_p50_db": float(np.median(np.abs(errors[valid]))) if valid.any() else None,
                       "absolute_error_p95_db": float(np.percentile(np.abs(errors[valid]), 95)) if valid.any() else None,
                       "windows": {"center_seconds": _json_numbers(metrics["centers"]),
                                   "reference_ratio_db": _json_numbers(metrics["reference_ratio_db"]),
                                   "before_ratio_db": _json_numbers(metrics["current_ratio_db"]),
                                   "target_ratio_db": _json_numbers(target),
                                   "after_ratio_db": _json_numbers(measured["current_ratio_db"]),
                                   "error_db": _json_numbers(errors), "valid": valid.tolist()}})
    return out, report


def main():
    ap = argparse.ArgumentParser(description="Vocal Mid prominence relative to pre-enhancement balance")
    ap.add_argument("--vocals", required=True, type=Path)
    ap.add_argument("--in-mix", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--vocal-gain-db", type=float, default=0.0)
    ap.add_argument("--balance-target-db", type=float)
    ap.add_argument("--balance-mode", choices=[REFERENCE_MODE])
    ap.add_argument("--vocal-scale", type=float, default=1.0)
    ap.add_argument("--reference-mix", type=Path)
    ap.add_argument("--reference-vocals", type=Path)
    ap.add_argument("--report-json", type=Path)
    ap.add_argument("--vocal-comp-amount", type=float, default=0.0,
                    help="bounded broadband vocal compression 0-1 (0=off, exact)")
    ap.add_argument("--vocal-deess-amount", type=float, default=0.0,
                    help="bounded split-band vocal de-esser 0-1 (0=off, exact)")
    ap.add_argument("--vocal-defizz-amount", type=float, default=0.0,
                    help="bounded >=5kHz harmonic-preserving vocal de-fizz 0-1 (0=off, exact)")
    ap.add_argument("--vocal-air-db", type=float, default=None,
                    help="boost-only high-shelf air lift dB (e.g. mirror of the "
                         "mastering 8k high-shelf cut); omit to disable")
    args = ap.parse_args()
    vocals, sr = sf.read(args.vocals, always_2d=True)
    mix, sr2 = sf.read(args.in_mix, always_2d=True)
    try:
        if sr != sr2:
            raise ValueError("sample rate mismatch between vocals and mix")
        ref_mix = ref_vocals = None
        if args.reference_vocals and not args.reference_mix:
            raise ValueError("reference-vocals requires reference-mix")
        if args.reference_mix:
            ref_mix, rsr = sf.read(args.reference_mix, always_2d=True)
            ref_vocals, vsr = sf.read(args.reference_vocals or args.vocals, always_2d=True)
            if rsr != sr or vsr != sr:
                raise ValueError("reference files must use the same sample rate")
        out, report = apply_mid_prominence_control(
            mix, vocals, sr, args.vocal_gain_db, ref_mix, ref_vocals,
            vocal_scale=args.vocal_scale, return_report=True, balance_target_db=args.balance_target_db,
            balance_mode=args.balance_mode, comp_amount=args.vocal_comp_amount,
            air_db=args.vocal_air_db, deess_amount=args.vocal_deess_amount,
            defizz_amount=args.vocal_defizz_amount)
    except ValueError as exc:
        ap.error(str(exc))
    peak = float(np.abs(out).max())
    ceiling = 10 ** (-0.5 / 20)
    auto_mode = args.balance_target_db is not None or args.balance_mode == REFERENCE_MODE
    vocal_touched = args.vocal_gain_db != 0 or args.vocal_comp_amount > 0 or \
        args.vocal_deess_amount > 0 or args.vocal_defizz_amount > 0 or \
        (args.vocal_air_db is not None and args.vocal_air_db > 0)
    scale = 1.0 if auto_mode else (min(1.0, ceiling / peak) if peak and vocal_touched else 1.0)
    out *= scale
    bypass = args.vocal_gain_db == 0 and not auto_mode and \
        args.vocal_comp_amount == 0 and args.vocal_deess_amount == 0 and \
        args.vocal_defizz_amount == 0 and (args.vocal_air_db is None or args.vocal_air_db == 0)
    if bypass:
        if args.in_mix.resolve() != args.out.resolve():
            shutil.copyfile(args.in_mix, args.out)
    else:
        sf.write(args.out, out.astype(np.float32), sr, subtype="FLOAT")
    report_path = args.report_json or args.out.with_suffix(".vocal.json")
    written, _ = sf.read(args.out, always_2d=True)
    oversampled = signal.resample_poly(written, 4, 1, axis=0, window=("kaiser", 8.6), padtype="constant")
    report.update({"reference_mix_path": str(args.reference_mix) if args.reference_mix else None,
                   "reference_vocals_path": str(args.reference_vocals) if args.reference_vocals else None,
                   "current_mix_path": str(args.in_mix), "current_vocals_path": str(args.vocals),
                   "alignment": "common 44100-Hz decode/sample origin; exact frame/rate validation, no time stretching",
                   "output_global_scale": scale, "sample_peak": float(np.abs(written).max()),
                   "true_peak_4x": float(max(np.abs(written).max(), np.abs(oversampled).max()))})
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    comp_txt = (f"comp=on(amount={args.vocal_comp_amount}, "
                f"gr_p95={report['comp'].get('gr_p95_db', 0):.2f}dB, "
                f"gr_max={report['comp'].get('gr_max_db', 0):.2f}dB)"
                if report['comp'].get('applied') else "comp=off")
    air_txt = (f"air=on(+{report['air'].get('air_db', 0):.2f}dB@{report['air'].get('fc_hz', 0):.0f}Hz)"
               if report['air'].get('applied') else "air=off")
    print(f"Vocal control: mode={report['mode']} algorithm={report.get('algorithm', 'compatible')} "
          f"fixed_gain={report.get('fixed_vocal_mid_gain_db')} target={args.vocal_gain_db:+.1f}dB | "
          f"{comp_txt} {air_txt} | global scale={scale:.8f} | {report_path}")


if __name__ == "__main__":
    main()
