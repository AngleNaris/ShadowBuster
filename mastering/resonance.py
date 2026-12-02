"""Detect persistent narrow peaks and apply the same bounded dynamic EQ to both channels."""
from __future__ import annotations

import math

import numpy as np
from scipy import ndimage, signal

from . import DEFAULT_RESONANCE_AMOUNT

FFT_SIZE = 4096
HOP = 1024
BLOCK_SECONDS = 8.0
CONTEXT_SECONDS = 1.0
EVIDENCE_SECONDS = 0.8
MAX_ATTENUATION_DB = 2.5

# name, frequency range, local median width (FFT bins), minimum prominence (dB)
RESONANCE_BANDS = (
    ("low_mid_mud", 200.0, 600.0, 17, 9.0),
    ("upper_mid_glare", 2000.0, 5500.0, 35, 9.0),
)


def _exclude_harmonics(candidates, first_bin, power, support, other_power):
    """Protect harmonic families, including a simple two-partial instrument."""
    bins, frames = np.nonzero(candidates)
    bins += first_bin
    min_power = power[bins, frames] * 10 ** (-22 / 10)
    dominant_partner = np.maximum(min_power, 0.30 * other_power[bins - first_bin, frames])
    harmonic = np.zeros(len(bins), dtype=bool)
    for partial in range(1, 9):
        fundamental = bins / partial
        # Use the two lowest harmonic orders other than the candidate itself.
        first = 2 if partial == 1 else 1
        second = 3 if partial <= 2 else 2
        a = np.rint(fundamental * first).astype(int)
        b = np.rint(fundamental * second).astype(int)
        valid = (b < len(support)) & (fundamental >= 4)
        first_power = support[a[valid], frames[valid]]
        second_power = support[b[valid], frames[valid]]
        both_present = (first_power >= min_power[valid]) & (second_power >= min_power[valid])
        harmonic[valid] |= both_present | (first_power >= dominant_partner[valid])
        if partial == 1:
            harmonic[valid] |= second_power >= dominant_partner[valid]
    candidates[bins[harmonic] - first_bin, frames[harmonic]] = False


def _process_chunk(chunk, sr, amount, core_start, core_end):
    _, _, spectra = signal.stft(chunk.T, sr, nperseg=FFT_SIZE, noverlap=FFT_SIZE - HOP)
    frequencies = np.fft.rfftfreq(FFT_SIZE, 1.0 / sr)
    power = np.mean(np.abs(spectra) ** 2, axis=0)
    power_db = 10 * np.log10(np.maximum(power, 1e-24))
    total = power.sum(axis=0)
    # A dominant, isolated note is ambiguous even with a little noise underneath it.
    nearby = ndimage.uniform_filter1d(power, 13, axis=0, mode="constant") * 13
    centres = (power == ndimage.maximum_filter1d(power, 3, axis=0)) & (power > nearby * 0.28)
    support = ndimage.maximum_filter1d(np.where(centres, power, 0.0), 5, axis=0)
    audible = power > np.maximum(total * 0.00063, 1e-9)
    window = max(3, round(EVIDENCE_SECONDS * sr / HOP)) | 1
    core_frames = slice(core_start // HOP, (core_end + HOP - 1) // HOP)
    cap = MAX_ATTENUATION_DB * amount
    attenuation = np.zeros_like(power)
    peaks = {}

    for name, lo, hi, width, threshold in RESONANCE_BANDS:
        first, end = frequencies.searchsorted((lo, hi))
        if first >= end:
            continue
        band = slice(first, end)
        # Measure the spectral envelope with context on both sides of the target band.
        left = max(0, first - width // 2)
        extended = power_db[left:end + width // 2]
        baseline = ndimage.median_filter(extended, size=(width, 1), mode="nearest")
        excess = power_db[band] - baseline[first - left:end - left]
        other_power = total - nearby[band]
        candidates = centres[band] & audible[band] & (other_power > 0.20 * total) & (excess > threshold)
        _exclude_harmonics(candidates, first, power, support, other_power)

        # Require repeat evidence at the same frequency, allowing one bin of drift.
        present = ndimage.maximum_filter1d(candidates, 3, axis=0, mode="constant")
        occupancy = ndimage.uniform_filter1d(present.astype(float), window, axis=1, mode="constant")
        confidence = np.clip((occupancy - 0.60) / 0.25, 0.0, 1.0)
        cut = np.minimum((excess - threshold) * 0.35 * amount, cap)
        cut = np.where(candidates, cut * confidence, 0.0)
        # Cover the Hann main lobe and ease changes in gain between adjacent frames.
        cut = ndimage.maximum_filter1d(cut, 5, axis=0, mode="constant")
        cut = ndimage.gaussian_filter(cut, sigma=(0.9, 1.3), mode="constant")
        attenuation[band] = cut
        core = cut[:, core_frames]
        row, frame = np.unravel_index(np.argmax(core), core.shape)
        peaks[name] = (float(core[row, frame]), round(float(frequencies[first + row])))

    if not np.any(attenuation):
        return chunk[core_start:core_end], peaks
    multiplier = np.expm1(-attenuation * (math.log(10) / 20))
    _, delta = signal.istft(spectra * multiplier, sr, nperseg=FFT_SIZE, noverlap=FFT_SIZE - HOP)
    return chunk[core_start:core_end] + delta.T[core_start:core_end], peaks


def tame_resonances(audio: np.ndarray, sr: int = 44100, amount: float = DEFAULT_RESONANCE_AMOUNT):
    """Analyze the uncompressed master input. Zero strength or insufficient evidence is an identity."""
    data = np.asarray(audio, dtype=np.float64)
    if data.ndim != 2 or data.shape[1] not in (1, 2) or not len(data):
        raise ValueError("Resonance suppressor requires nonempty mono/stereo 2-D audio")
    if not np.isfinite(data).all():
        raise ValueError("Resonance suppressor input contains non-finite samples")
    if not math.isfinite(amount) or not 0.0 <= amount <= 1.0:
        raise ValueError(f"resonance amount must be finite within [0, 1], got {amount!r}")

    report = {"applied": False, "mode": "auto" if amount else "off", "amount": float(amount),
              "max_cap_db": MAX_ATTENUATION_DB * amount, "bands": {}}
    if amount == 0.0:
        return data.copy(), report
    peaks = {name: (0.0, None) for name, *_ in RESONANCE_BANDS}
    out = np.empty_like(data)
    if len(data) >= max(FFT_SIZE, EVIDENCE_SECONDS * 0.60 * sr) and np.any(data):
        block = max(FFT_SIZE, int(BLOCK_SECONDS * sr) // HOP * HOP)
        context = max(FFT_SIZE, int(CONTEXT_SECONDS * sr) // HOP * HOP)
        for start in range(0, len(data), block):
            end = min(start + block, len(data))
            lo = max(0, start - context)
            hi = min(len(data), end + context)
            out[start:end], chunk_peaks = _process_chunk(data[lo:hi], sr, amount, start - lo, end - lo)
            for name, peak in chunk_peaks.items():
                if peak[0] > peaks[name][0]:
                    peaks[name] = peak

    applied = any(peak > 0.05 for peak, _ in peaks.values())
    if not applied:
        out[:] = data
    report["applied"] = applied
    for name, lo, hi, *_ in RESONANCE_BANDS:
        peak, hz = peaks[name]
        report["bands"][name] = {"range_hz": [lo, hi], "max_attenuation_db": round(peak, 3) if applied else 0.0,
                                 "peak_hz": hz if applied and peak > 0.05 else None}
    return out, report
