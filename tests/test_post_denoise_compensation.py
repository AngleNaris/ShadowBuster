import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apollo_scripts"))
from noise_profile import compensate_high_loss
from vocal_adjust import apply_vocal_defizz
from mastering.density import densify, PLUGIN

SR = 44100


def fixture():
    rng = np.random.default_rng(215)
    t = np.arange(3 * SR) / SR
    env = np.where((t > .7) & (t < 2.4), np.maximum(np.sin(2*np.pi*3*t), 0)**2, 0)
    voice = sum(np.sin(2*np.pi*220*i*t)/i for i in range(1, 16))
    hiss = signal.sosfilt(signal.butter(4, [6000, 16000], fs=SR, btype="bandpass", output="sos"),
                          rng.standard_normal(len(t)))
    # Modulated breath plus harmonics over a stationary hiss/electrical line.
    mono = env*(.28*voice + .14*hiss) + .008*hiss + .009*np.sin(2*np.pi*10120*t)
    return np.column_stack((mono, .93*mono)), env > .65


def band_db(audio, active, low, high):
    sos = signal.butter(6, [low, high], fs=SR, btype="bandpass", output="sos")
    selected = signal.sosfiltfilt(sos, audio, axis=0)[active]
    return 10*np.log10(np.mean(selected**2))


def test_zero_and_noise():
    x, _ = fixture()
    np.testing.assert_array_equal(apply_vocal_defizz(x, SR, 0), x)
    for sample in (x[:SR//2], np.zeros_like(x[:SR//2])):
        cleaned = sample*.75
        np.testing.assert_array_equal(compensate_high_loss(sample, cleaned, SR, 1), cleaned)


@pytest.mark.parametrize("amount", [.2, .4, .7, 1])
def test_active_gain_preserves_noise_floor_and_headroom(amount):
    from unittest.mock import patch
    x, active = fixture()
    with patch("vocal_adjust.compensate_high_loss", side_effect=lambda ref, clean, sr, amt: clean):
        old = apply_vocal_defizz(x, SR, amount)
    new = apply_vocal_defizz(x, SR, amount)
    np.testing.assert_array_equal(new[:SR//2], old[:SR//2])
    for lo, hi in ((6000, 8000), (8000, 12000), (12000, 16000)):
        baseline = band_db(old, active, lo, hi)
        assert baseline + .1*amount < band_db(new, active, lo, hi) <= band_db(x, active, lo, hi) + .02
    assert np.max(np.abs(new)) <= 1


@pytest.mark.skipif(not PLUGIN.is_file(), reason="ZL Compressor unavailable")
def test_low_density_does_not_consume_restored_air():
    x, active = fixture()
    restored = apply_vocal_defizz(x, SR, .7)
    low, report = densify(restored, "standard", SR, scope="low")
    assert report["applied"]
    assert abs(band_db(low, active, 8000, 12000) - band_db(restored, active, 8000, 12000)) < .02


def test_measured_two_db_loss_and_peak_budget():
    reference, active = fixture()
    cleaned = reference * 10**(-2/20)
    restored = compensate_high_loss(reference, cleaned, SR, 1)
    for lo, hi in ((6000, 8000), (8000, 12000), (12000, 16000)):
        change = band_db(restored, active, lo, hi) - band_db(cleaned, active, lo, hi)
        assert 1.5 < change < 2.03
    # Put the cleaned peak just below full scale so the same correction
    # would cross it without the peak budget.
    scale = .99999 / np.max(abs(cleaned))
    assert np.max(abs(restored * scale)) > 1
    limited = compensate_high_loss(reference * scale, cleaned * scale, SR, 1)
    assert .99999 <= np.max(abs(limited)) <= 1


def test_defizz_measures_against_deessed_vocal(monkeypatch):
    import vocal_adjust
    x, _ = fixture()
    deessed = vocal_adjust.apply_vocal_deesser(x, SR, .8)
    assert not np.array_equal(x, deessed)
    references = []

    def record(reference, cleaned, sr, amount):
        references.append(reference)
        return cleaned

    monkeypatch.setattr(vocal_adjust, "compensate_high_loss", record)
    vocal_adjust.apply_mid_prominence_control(x, x, SR, deess_amount=.8, defizz_amount=.7)
    np.testing.assert_array_equal(references[0], deessed)


def test_reshape_exports_compensated_stem_before_mix_budget(tmp_path, monkeypatch):
    import soundfile as sf
    import soundstage_reshape as shape
    reference, active = fixture()
    stems = tmp_path / "stems"
    stems.mkdir()
    for name in ("vocals", "drums", "other"):
        sf.write(stems / f"{name}.wav", reference if name == "vocals" else np.zeros_like(reference),
                 SR, subtype="FLOAT")
    # A known loss isolates compensation and the production mix/export wiring.
    monkeypatch.setattr(shape, "adaptive_denoise", lambda stem, *args, **kwargs: stem * .8)
    out = tmp_path / "mix.wav"
    work = tmp_path / "working"
    monkeypatch.setattr(sys, "argv", ["shape", "--in-mix", str(stems / "vocals.wav"),
                        "--out-wav", str(out), "--stems-dir", str(stems),
                        "--working-stems-dir", str(work), "--wet", "0",
                        "--noise-mode", "adaptive_all", "--other-denoise-amount", "1"])
    shape.main()
    actual = sf.read(out)[0]
    np.testing.assert_array_equal(sf.read(work / "vocals.wav")[0], actual)
    assert band_db(actual, active, 8000, 12000) > band_db(.8 * reference, active, 8000, 12000) + 1
    np.testing.assert_allclose(actual[:SR//2], .8 * reference[:SR//2], atol=3e-8)
