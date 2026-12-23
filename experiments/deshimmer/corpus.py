"""Original, deterministic music surrogates. No recordings or model inference."""
from dataclasses import dataclass

import numpy as np
from scipy import signal

SR = 44100
T = np.arange(6 * SR) / SR
TAU = 2 * np.pi
STYLES = ('soprano', 'baritone', 'hats', 'strings', 'synth', 'dense',
          'sibilant', 'attacks', 'high_strings', 'wide_synth', 'ride', 'full')
DEFECTS = ('fixed', 'drift', 'hopping', 'whistle', 'residual', 'cluster',
           'vocal_peak', 'bursts', 'moving', 'compound', 'hiss', 'grit')


@dataclass
class Case:
    index: int
    split: str
    style: str
    defect: str
    route: str
    stems: dict
    clean: np.ndarray
    dirty: np.ndarray
    noise: np.ndarray
    beat: float


def trajectory(index, t):
    # Only the generator and scorer see this annotation.
    offset = 93 * (index // 12)
    hop = np.array([5230, 7160, 6110, 6750])[(t * 3).astype(int) % 4]
    return (6100, 6350 + 640 * np.sin(2.3*t), hop, 3500,
            5700 + 180*t, 7040, 5320, 6650 + 180*np.sin(8*t),
            7490 - 320*t, 5830 + 270*np.sin(4*t), 0, 0)[index % 12] + offset + 0*t


def band_noise(rng, lo, hi):
    sos = signal.butter(4, [lo, hi], btype='bandpass', fs=SR, output='sos')
    n = signal.sosfilt(sos, rng.normal(size=len(T)))
    return n / n.std()


def make(index):
    rng = np.random.default_rng(20261223 + index)
    i = index % 12
    beat = rng.uniform(.38, .56)
    t = T
    pos = t % beat
    key = rng.choice([98, 110, 123.47, 130.81, 146.83])
    notes = rng.choice([0, 2, 3, 5, 7, 10, 12], 20)
    root = key * 2 ** (notes[(t / beat).astype(int)] / 12)
    env = np.minimum(1, pos/.017) * np.minimum(1, (beat-pos)/.06)
    fade = np.clip(np.minimum(t, 6-t)/.04, 0, 1)

    def pan(wave, p=0):
        return (wave * fade)[:, None] * np.sqrt([1-p, 1+p])

    def phase(freq):
        return TAU * np.cumsum(freq) / SR

    # Voiced harmonic excitation with formants, breath and timed frication.
    f0 = root * (1 if i in (1, 5, 7, 10) else 2) * (1 + .006*np.sin(32*t))
    ph = phase(f0)
    voice = np.zeros_like(t)
    for h in range(1, 39):
        weight = sum(np.exp(-.5*((h*f0-f)/w)**2) for f, w in
                     [(700, 160), (1510, 220), (2850, 350), (4800, 470)])
        voice += (.22 + weight) * (h*f0 < 20000) * np.sin(h*ph) / h**1.15
    ess = np.exp(-.5*((pos - .73*beat)/.027)**2)
    vox = pan(env*voice + (.018 + ess*(.23 if i == 6 else .095))*band_noise(rng, 5100, 11000))
    kick = np.sin(TAU*(54*pos + 2.2*(1-np.exp(-pos/.012)))) * np.exp(-pos/.081)
    snare = np.exp(-pos/.068) * ((t//beat) % 2) * band_noise(rng, 850, 8400)
    hat_age = pos % (beat/2)
    hats = np.exp(-hat_age/(.14 if i == 10 else .042)) * band_noise(rng, 5200, 16500)
    drums = pan(kick + .36*snare) + pan(hats*(.62 if i in (2, 10) else .23), -.37)
    bass = pan(np.sin(phase(root/2))*env*np.exp(-pos/.38))
    other = np.zeros_like(vox)
    bright = i in (4, 9)
    for detune, p in [(1, -.56), (1.498, .61), (2.005, .27)]:
        freq = root * (6 if i in (3, 8) else 3) * detune
        phi = phase(freq * (1 + (.0 if bright else .005)*np.sin(29*t+p)))
        tone = sum(np.sin(h*phi + p*h) * (h*freq < 18500) / h**(.72 if bright else 1.1)
                   for h in range(1, 22))
        other += pan(tone * env * (.43 if bright else np.sqrt(pos/beat)), p)
    scales = [1.3 if i in (0, 1, 6) else .5, 1.1 if i in (2, 7, 10) else .52,
              .42, .47 if i in (3, 4, 5, 8, 9, 11) else .16]
    stems = dict(zip(('vocals', 'drums', 'bass', 'other'),
                     [a*s for a, s in zip((vox, drums, bass, other), scales)]))
    mix = sum(stems.values())
    mix += .08 * np.roll(mix, 3307, axis=0)[:, ::-1] * fade[:, None]
    gain = .59 / abs(mix).max()
    clean = (mix * gain).astype('f')
    stems = {k: (v * gain).astype('f') for k, v in stems.items()}

    gate = np.clip(np.minimum(t-.55, 5.45-t)/.018, 0, 1)
    if i in (7, 11):
        gate *= np.exp(-.5*((t % .27 - .135)/(.034 if i == 7 else .008))**2)
    defect = np.zeros_like(clean)
    if i < 10:
        hz = trajectory(index, t)
        tone = np.sin(phase(hz))
        if i == 5:
            tone += .58*np.sin(phase(hz-540)) + .41*np.sin(phase(hz+420))
        defect += pan(tone * gate, .92 if i in (4, 8) else -.2) * (.013 + .004*(index % 3))
    if i >= 9:
        for p in (-1, 1):
            defect += pan(band_noise(rng, 3900, 12600)*gate, p) * (.024 if i == 11 else .006)
    route = {4: 'residual', 6: 'vocals', 11: 'drums'}.get(i, 'other')
    return Case(index, 'dev' if index < 12 else 'hold', STYLES[i], DEFECTS[i],
                route, stems, clean, clean + defect, defect, beat)
