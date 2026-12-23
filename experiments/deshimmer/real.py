"""Compare local stereo masters with mix6. No reference labels, no audio export."""
import argparse
import csv
from pathlib import Path

import numpy as np
from scipy.signal import find_peaks
import soundfile as sf

from audio_metrics import integrated_lufs
from mastering.finalizer import true_peak_db
from .run import BAND, HIGH, MATRIX, SR, apply, db, features, timed


def concentration(energy):
    """Percentage of frames accounting for 90% of the removed band energy."""
    total = energy.sum()
    if not total:
        return 0.
    cumulative = np.cumsum(np.sort(energy)[::-1])
    return 100 * (1 + np.searchsorted(cumulative, .9 * total)) / len(energy)


def power(x):
    return (abs(features(x)) ** 2).mean(axis=0).T


def band(p, mask=BAND):
    return p[:, mask].sum(axis=1, dtype='d')


def compare(a):
    y, seconds, mib = timed(apply, a, None, MATRIX['mix6'])
    d = a - y
    p, q = power(a), power(y)
    before, after, removed = band(p), band(q), band(power(d))
    active = before > np.percentile(before, 95) * .001
    # Select once on baseline. A new peak elsewhere cannot change the scoring bin.
    centers = np.flatnonzero(BAND)[p[:, BAND].argmax(axis=1)]
    offsets = np.arange(-26, 27)

    def prominence(spectrum):
        local = spectrum[np.arange(len(p))[:, None], centers[:, None] + offsets]
        floor = np.median(local[:, abs(offsets) >= 12], axis=1)
        return 10 * np.log10((local[:, 22:31].max(axis=1) + 1e-18) / (floor + 1e-18))

    score = prominence(p)
    peaks = active & (score >= 10)
    drop = score - prominence(q)
    high = band(p, HIGH)
    attacks = find_peaks(np.diff(high, prepend=0), distance=5,
                         height=np.percentile(np.diff(high), 95))[0]
    attack = np.unique(np.minimum(np.r_[attacks, attacks+1], len(p)-1))
    t = np.arange(len(p)) * 1024 / SR
    windows = []
    for start in range(int(t[-1]) - 7):
        m = (t >= start) & (t < start+8)
        if active[m].mean() >= .9 and (m & peaks).sum() >= 20:
            windows.append((start, removed[m].sum(), np.median(drop[m & peaks])))
    return dict(frames=len(a), peak_frames=int(peaks.sum()),
                median_drop_db=np.median(drop[peaks]) if peaks.any() else None,
                hit_pct=100 * (drop[peaks] >= 2).mean() if peaks.any() else None,
                band_db=db(after.sum(), before.sum()),
                attack_db=db(band(q, HIGH)[attack].sum(), high[attack].sum()),
                removed_relative_db=db(np.sum(d*d, dtype='d'), np.sum(a*a, dtype='d')),
                removed_90_pct_frames=concentration(removed),
                removed_start_s=max(windows, key=lambda w: w[1])[0] if windows else None,
                peak_start_s=max(windows, key=lambda w: w[2])[0] if windows else None,
                **{name+'_lufs': integrated_lufs(x, SR)[0]
                   for name, x in [('a', a), ('b', y), ('removed', d)]},
                a_dbtp=true_peak_db(a), b_dbtp=true_peak_db(y), seconds=seconds, peak_mib=mib)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('masters', type=Path, nargs='+')
    parser.add_argument('--csv', type=Path, required=True, help='New CSV in track order')
    args = parser.parse_args()
    rows = []
    for index, path in enumerate(args.masters, 1):
        a, sr = sf.read(path, dtype='float32', always_2d=True)
        if sr != SR or a.shape[1] != 2 or not np.isfinite(a).all():
            parser.error('Expected finite 44100 Hz stereo masters')
        rows.append(dict(track=index, **compare(a)))
    with args.csv.open('x', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    main()
