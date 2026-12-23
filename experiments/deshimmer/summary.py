"""Summarize paired CSV rows and draw a dependency-free SVG."""
import csv
from statistics import median
from pathlib import Path

OUT = Path(__file__).resolve().parents[2]/'docs/research/deshimmer'


def summarize(rows, split, method):
    data = [r for r in rows if r['method'] == method and r['split'] == split]
    clean = [r for r in data if r['defect'] == 'clean']
    dirty = [r for r in data if r['defect'] != 'clean']
    peaks = [r for r in dirty if r['drop_db'] and r['defect'] != 'whistle']
    assert (len(clean), len(dirty), len(peaks)) == (12, 12, 9)

    def values(key, group=data):
        return [float(r[key]) for r in group]

    def med(key, group=data):
        return median(values(key, group))

    def worst(key, group=clean):
        return max(map(abs, values(key, group)))

    def single(defect, key):
        return next(float(r[key]) for r in dirty if r['defect'] == defect)

    drop = med('drop_db', peaks)
    loss = median(map(abs, values('band_db', clean)))
    return dict(split=split, method=method, drop=drop, clean_abs=loss,
                gate=int(drop >= 2 and loss <= .5),
                hits=sum(x >= 2 for x in values('drop_db', peaks)),
                other_drop=med('drop_db', [r for r in peaks if r['route'] == 'other']),
                whistle=single('whistle', 'drop_db'), hiss=single('hiss', 'error_gain_db'),
                grit=single('grit', 'error_gain_db'), dirty_gain=med('error_gain_db', dirty),
                peak_gain=med('error_gain_db', peaks), clean_max=worst('band_db'),
                clean_snr=med('snr_db', clean), clean_min_snr=min(values('snr_db', clean)),
                attack=worst('attack_db'), ess=worst('ess_db'), hat=worst('hat_db'),
                worst_frame=min(min(values(k+'_worst_db', clean)) for k in ('attack','ess','hat')),
                seconds=med('seconds'), peak_mib=max(values('peak_traced_mib')))


def plot(results):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="830" height="570" viewBox="0 0 830 570">',
             '<rect width="100%" height="100%" fill="#fcfbf7"/>',
             '<g font-family="Segoe UI, sans-serif" font-size="14" fill="#172f44">',
             '<text x="20" y="32" font-size="20">Holdout · 9 peak cases / 12 clean mixes</text>',
             '<text x="140" y="69">Median prominence drop (dB) →</text>',
             '<text x="495" y="69">Median absolute 5–8 kHz change (dB)</text>']
    for i, r in enumerate(results):
        y = 97+31*i
        parts.append(f'<text x="20" y="{y}">{r["method"]}</text>')
        for key, left, scale, color in [('drop', 150, 65, '#147b77'), ('clean_abs', 495, 84, '#b15e28')]:
            v = r[key]
            x = left + min(0, v*scale)
            parts.append(f'<rect x="{x}" y="{y-12}" width="{abs(v*scale)}" height="13" fill="{color}"/>')
            parts.append(f'<text x="{left+max(0,v*scale)+7}" y="{y}">{v:.3f}</text>')
    for x, label in [(280, '≥ 2 dB'), (537, '≤ 0.5 dB')]:
        parts.append(f'<path d="M{x} 78V512" stroke="#536273" stroke-dasharray="3 5" opacity=".6"/>')
        parts.append(f'<text x="{x}" y="542">{label}</text>')
    return '\n'.join(parts+['</g></svg>'])


def main():
    with (OUT/'metrics.csv').open(encoding='utf8') as f:
        rows = list(csv.DictReader(f))
    methods = list(dict.fromkeys(r['method'] for r in rows))
    results = [summarize(rows, s, m) for s in ('dev', 'hold') for m in methods]
    with (OUT/'summary.csv').open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(results)
    (OUT/'comparison.svg').write_text(plot([r for r in results if r['split']=='hold']), encoding='utf8')


if __name__ == '__main__':
    main()
