"""Run from the repository root with python -m experiments.deshimmer.run."""
import contextlib
from concurrent.futures import ProcessPoolExecutor
import csv
import io
from pathlib import Path
import sys
import tempfile
from time import perf_counter
import tracemalloc
from unittest.mock import patch

import numpy as np
from scipy import signal
import soundfile as sf

from audio_metrics import measure_audio
from mastering.resonance import tame_resonances
from .corpus import make, trajectory, SR
from .filter import MATRIX, apply

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/research/deshimmer'
F = np.fft.rfftfreq(4096, 1/SR)
BAND = (F >= 5000) & (F < 8000)
HIGH = (F >= 3000) & (F < 12000)


def baseline(case, dirty):
    # Run the actual stage including compensation, budget and working stem I/O.
    with tempfile.TemporaryDirectory() as folder, patch.object(
            sys, 'path', [str(ROOT/'apollo_scripts'), *sys.path]):
        import soundstage_reshape
        d = Path(folder)
        for k, stem in case.stems.items():
            x = stem + case.noise if dirty and k == case.route else stem
            sf.write(d/f'{k}.wav', x, SR, subtype='FLOAT')
        sf.write(d/'in.wav', case.dirty if dirty else case.clean, SR, subtype='FLOAT')
        argv = ['reshape', '--in-mix', str(d/'in.wav'), '--out-wav', str(d/'out.wav'),
                '--stems-dir', str(d), '--working-stems-dir', str(d/'working'),
                '--wet', '0', '--noise-mode', 'adaptive_all', '--other-denoise-amount', '.5']
        with patch.object(sys, 'argv', argv), contextlib.redirect_stdout(io.StringIO()):
            soundstage_reshape.main()
        return tuple(sf.read(p, dtype='float32')[0] for p in (d/'out.wav', d/'working/other.wav'))


def features(x):
    return signal.stft(x.T, SR, nperseg=4096, noverlap=3072)[2]


def db(a, b):
    return 10*np.log10((float(a)+1e-20)/(float(b)+1e-20))


def prominence(z, case):
    if case.defect in ('grit', 'hiss'):
        return None
    times = np.arange(z.shape[-1])*1024/SR
    frames = np.flatnonzero((times > .62) & (times < 5.38))
    if case.defect == 'bursts':
        frames = frames[abs(times[frames] % .27 - .135) < .042]
    centers = np.rint(trajectory(case.index, times[frames])*4096/SR).astype(int)
    local = abs(z[:, centers[:, None]+np.arange(-26, 27), frames[:, None]])**2
    power = local.mean(axis=0)
    peak = power[:, 22:31].max(axis=1)
    floor = np.median(power[:, np.abs(np.arange(-26, 27)) >= 12], axis=1)
    return float(np.median(10*np.log10((peak+1e-18)/(floor+1e-18))))


def energy(z):
    return np.sum(abs(z)**2, dtype=np.float64)


def measure(case, y, ref, raw, base, masks):
    z = features(y)
    e = z-ref
    m = measure_audio(y, SR)
    score = prominence(z, case)
    row = dict(prom_db=score, drop_db=None if score is None else prominence(base, case)-score,
               band_db=db(energy(z[:, BAND]), energy(ref[:, BAND])),
               air_db=db(energy(z[:, F >= 12000]), energy(ref[:, F >= 12000])),
               band_vs_base=db(energy(z[:, BAND]), energy(base[:, BAND])),
               error_gain_db=db(energy(raw[:, HIGH]-ref[:, HIGH]), energy(e[:, HIGH])),
               high_error_db=db(energy(e[:, HIGH]), energy(ref[:, HIGH])),
               snr_db=db(energy(case.clean), energy(y-case.clean)),
               spectral_cos=float(np.sum(abs(z)*abs(ref), dtype='d')/np.sqrt(energy(z)*energy(ref))),
               lufs=m['integrated_lufs'], dbtp=m['true_peak_4x_dbtp'],
               mono_db=m['mono_fold_down_loss_db'], corr=m['stereo_correlation'],
               side_mid_db=m['side_mid']['db'])
    for name, mask in masks.items():
        band = HIGH if name == 'attack' else BAND
        a, b = z[:, band][:, :, mask], ref[:, band][:, :, mask]
        row[name+'_db'] = db(energy(a), energy(b))
        row[name+'_peak_db'] = db(np.max(abs(a)**2), np.max(abs(b)**2))
        row[name+'_worst_db'] = np.min(10*np.log10(
            ((abs(a)**2).sum(axis=(0, 1))+1e-18)/((abs(b)**2).sum(axis=(0, 1))+1e-18)))
    return row


def timed(fn, *args):
    tracemalloc.start()
    start = perf_counter()
    result = fn(*args)
    elapsed = perf_counter()-start
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return result, elapsed, peak / 2**20


def render(case, dirty, folder):
    x = case.dirty if dirty else case.clean
    ref, raw = features(case.clean), features(x)
    t = np.arange(raw.shape[-1])*1024/SR
    pos = t % case.beat
    masks = {'attack': pos < .042, 'hat': abs(pos - .5*case.beat) < .026,
             'ess': abs(pos-.73*case.beat) < .037}
    (a, other), seconds, memory = timed(baseline, case, dirty)
    base = features(a)
    for name in ('raw', 'base', 'resonance', *MATRIX):
        if name == 'raw':
            y, sec, mem = x, 0., 0.
        elif name == 'base':
            y, sec, mem = a, seconds, memory
        elif name == 'resonance':
            (y, _), sec, mem = timed(tame_resonances, a, SR, 1.)
        else:
            y, sec, mem = timed(apply, a, other, MATRIX[name])
        metrics = measure(case, y, ref, raw, base, masks)
        if not dirty:
            metrics.update(drop_db=None, prom_db=None, error_gain_db=None)
        yield dict(id=case.index, split=case.split, style=case.style, route=case.route,
                   defect=case.defect if dirty else 'clean', method=name, **metrics,
                   seconds=sec, peak_traced_mib=mem)
        if folder:
            sf.write(folder/f'{name}.wav', y, SR, subtype='FLOAT')
            if name not in ('raw', 'base'):
                sf.write(folder/f'{name}_removed.wav', a-y, SR, subtype='FLOAT')


def run_pair(index):
    rows = []
    case = make(index)
    for dirty in (False, True):
        folder = OUT/'listen'/f'{index:02}_{case.style}'/(case.defect if dirty else 'clean')
        folder.mkdir(parents=True, exist_ok=True)
        rows.extend(render(case, dirty, folder))
    print(index, case.style, case.defect, flush=True)
    return rows


def main():
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [row for pair in pool.map(run_pair, range(24)) for row in pair]
    with (OUT/'metrics.csv').open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    main()
