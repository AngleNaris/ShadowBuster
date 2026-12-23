import json

import numpy as np
import pytest
import soundfile as sf

import processing_cli
import studio_backend as backend
from experiments.deshimmer.filter import MATRIX, apply
from experiments.deshimmer.corpus import make, SR
from mastering import pipeline
from mastering.finalizer import true_peak_db


def test_mix6_matches_full_stft_at_block_boundaries():
    from mastering.deshimmer import mix6
    x = np.tile(make(13).dirty.astype('float64'), (3, 1))
    result = mix6(x)
    np.testing.assert_allclose(result, apply(x, None, MATRIX['mix6']), atol=1e-10, rtol=0)
    assert np.max(abs(result - x)) > .001


def test_mastering_default_mix6_and_peak_guard(tmp_path, monkeypatch):
    source = tmp_path / 'source.wav'
    sf.write(source, make(13).dirty, SR, subtype='FLOAT')
    monkeypatch.setattr(pipeline, 'zl_limiter_available', lambda: False)
    def render(name, **opts):
        out = tmp_path / (name + '.wav')
        stats = pipeline.master_file(source, out, density='off', **opts)
        assert stats['readback_verified'] and stats['true_peak_dbtp'] <= -1
        return out.read_bytes(), stats
    default, stats = render('default')
    off, old = render('off', deshimmer='off')
    assert 'deshimmer' not in old
    enabled, _ = render('on', deshimmer='mix6')
    assert enabled == default != off and stats['deshimmer']['mode'] == 'mix6'
    assert sf.info(tmp_path / 'on.wav').frames == 6 * SR
    x = make(13).dirty.astype('float64')
    monkeypatch.setattr(pipeline, 'candidate', lambda *a, **kw: (x, x*.8, {'reference_bandwidth_hz': 20000}))
    monkeypatch.setattr(pipeline, 'violations', lambda *args: ['forced_rejection'])
    fallback, stats = render('fallback', reference='provided')
    assert stats['reference']['reason'] == 'final_output_budget'
    assert fallback == enabled
    # Force overshoot after limiting, exercise the real write/read path.
    monkeypatch.setattr(pipeline, 'mix6', lambda y: 2*y)
    _, trimmed = render('trim')
    assert trimmed['deshimmer']['trim_db'] < 0
    assert true_peak_db(sf.read(tmp_path / 'trim.wav')[0]) <= -1


@pytest.mark.parametrize('options', [dict(style_mode='styled'), dict(style_mode='off', bypass=['soren'])])
def test_conflicting_routes(tmp_path, options):
    source = tmp_path / 'in.wav'
    source.touch()
    with pytest.raises(ValueError, match='deshimmer'):
        backend.run_pipeline(source, tmp_path, deshimmer='mix6', **options)


def test_independent_stage_sends_effective_mode(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(backend, '_run_stream', lambda cmd, *a, **kw: calls.append(cmd))
    monkeypatch.setattr(backend, 'read_mastering_stats', lambda path: {})
    for options, expected in [({}, 'mix6'), ({'deshimmer': 'off'}, 'off')]:
        backend.stage_soren(tmp_path / 'in.wav', tmp_path / 'out.wav', style_mode='off', **options)
        cmd = calls[-1]
        assert cmd[cmd.index('--deshimmer') + 1] == expected


def test_cli_cache_and_mode(tmp_path, monkeypatch):
    monkeypatch.setenv('SB_PROCESSING_CACHE_DIR', str(tmp_path / 'cache'))
    source = tmp_path / 'in.wav'
    sf.write(source, make(13).dirty[:SR * 2], SR, subtype='FLOAT')
    outputs = []
    # Isolate the real mastering subprocess from model downloads. Bypassing
    # reshape pauses auto mode, but the CLI can explicitly request mix6.
    for i, mode in enumerate(['off', 'mix6', 'off', 'mix6']):
        dest = tmp_path / str(i)
        args = ['-i', str(source), '-o', str(dest), '--cpu', '--density', 'off',
                '--bypass', 'lew,bass,drums,reshape,vocals']
        if i:
            args += ['--deshimmer', mode]
        assert processing_cli.main(args) == 0
        out = dest / 'in_shadowbuster.wav'
        outputs.append(out.read_bytes())
        report = json.loads((dest / 'in_shadowbuster.wav.mastering.json').read_text(encoding='utf8'))
        assert ('deshimmer' in report) == (mode == 'mix6')
        quality = json.loads((dest / 'in_shadowbuster.wav.quality.json').read_text(encoding='utf8'))
        assert quality['processing']['deshimmer'] == mode
        assert sf.info(out).frames == 2 * SR
    assert outputs[0] == outputs[2] != outputs[1] == outputs[3]
