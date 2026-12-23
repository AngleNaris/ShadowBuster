"""Offline only. Real, bounded STFT gain on a mix or an additive stem delta."""
from dataclasses import dataclass

import numpy as np
from scipy import ndimage, signal

from .corpus import SR

FFT = 2048
OPTS = dict(fs=SR, nperseg=FFT, noverlap=1536)


@dataclass(frozen=True)
class Config:
    route: str
    depth: float
    threshold: float = 10
    mode: str = 'guard'
    linked: bool = True
    band: tuple = (5000, 8000)


MATRIX = {
    'band': Config('mix', 3, mode='band'),
    'median': Config('mix', 3, mode='median'),
    'other3': Config('other', 3),
    'other6': Config('other', 6),
    'mix2': Config('mix', 2),
    'mix3': Config('mix', 3),
    'mix6': Config('mix', 6),
    'safe': Config('mix', 3, 16),
    'loose': Config('mix', 6, 6),
    'split': Config('mix', 3, linked=False),
    'wide': Config('mix', 3, band=(3100, 10000)),
}


def mask_db(power, depth, threshold, mode):
    if mode == 'band':
        return np.full_like(power, depth)
    db = 10*np.log10(np.maximum(power, 1e-18))
    excess = db - ndimage.median_filter(db, size=(1, 13, 1), mode='nearest')
    confidence = np.clip((excess - threshold)/8, 0, 1) * (db > -86)
    if mode == 'guard':
        # Penalize crowded, noise-like frames and sudden broadband attacks.
        level = power.mean(axis=1, keepdims=True) + 1e-18
        flatness = np.exp(np.log(power + 1e-18).mean(axis=1, keepdims=True)) / level
        density = (confidence > 0).mean(axis=1, keepdims=True)
        rise = np.diff(10*np.log10(level), prepend=10*np.log10(level[..., :1]), axis=2)
        onset = ndimage.maximum_filter1d(np.clip((rise-3)/8, 0, 1), 5, axis=2)
        crowded = np.clip((density-.055)/.16, 0, 1)
        confidence *= (1-.7*onset) * (1-.65*crowded) * (1-.5*flatness)
    # Cover the Hann main lobe and soften frame-to-frame gain changes.
    spread = ndimage.maximum_filter1d(confidence, 5, axis=1)
    return depth * ndimage.gaussian_filter1d(spread, .8, axis=2)


def suppress(x, depth=0, threshold=10, mode='guard', linked=True, band=(5000, 8000)):
    if not depth or len(x) < FFT:
        return x
    f, _, z = signal.stft(x.T, **OPTS)
    bins = np.flatnonzero((f >= band[0]) & (f <= band[1]))
    p = abs(z)**2
    if linked:
        p = p.mean(axis=0, keepdims=True)
    cut = mask_db(p[:, bins], depth, threshold, mode)
    if mode == 'guard':
        # Protect upper partials with strong lower support around a submultiple.
        support = ndimage.maximum_filter1d(p, 5, axis=1)
        lower = np.maximum(support[:, np.rint(bins/2).astype(int)],
                           support[:, np.rint(bins/3).astype(int)])
        peaks = support[:, bins] + 1e-18
        cut *= 1 - .88*np.clip((lower/peaks - .35)/1.65, 0, 1)
    cut *= np.clip(np.minimum(f[bins]-band[0], band[1]-f[bins])/100, 0, 1)[:, None]
    delta = np.zeros_like(z)
    delta[:, bins] = z[:, bins] * np.expm1(-np.log(10)/20 * cut)
    return x + signal.istft(delta, **OPTS)[1].T[:len(x)]


def apply(mix, other, cfg):
    source = other if cfg.route == 'other' else mix
    filtered = suppress(source, cfg.depth, cfg.threshold, cfg.mode, cfg.linked, cfg.band)
    return mix + (filtered - source) if cfg.route == 'other' else filtered
