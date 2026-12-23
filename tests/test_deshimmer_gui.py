"""Workbench preference, effective job and shared CLI slot contracts."""
from pathlib import Path

import pytest

import panel_presets
import processing_cli
import studio_backend
from panel_params import collect_pipeline_kwargs


def test_switch():
    html = (Path(__file__).parents[1] / 'ui/index.html').read_text(encoding='utf8')
    control = html.split('id="label-denoise"')[1].split('id="val-denoise"')[0]
    assert 'id="deshimmer"' in control and '抑制金属声' in control
    assert 'role="switch"' in control and 'aria-checked="true"' in control
    params = {'style_mode': 'off', 'denoise': 0}
    assert collect_pipeline_kwargs(params)[0]['deshimmer'] == 'mix6'
    params['deshimmer'] = 'off'
    assert collect_pipeline_kwargs(params)[0]['deshimmer'] == 'off'


@pytest.mark.parametrize('stage', ['reshape', 'soren'])
def test_bypass(stage):
    params = {'style_mode': 'styled', 'reference': 'ref.wav', 'deshimmer': 'mix6', 'bypass': [stage]}
    assert collect_pipeline_kwargs(params)[0]['deshimmer'] == 'off'
    params['bypass'] = []
    assert collect_pipeline_kwargs(params)[0]['deshimmer'] == 'mix6'


def test_slot(tmp_path, monkeypatch):
    monkeypatch.setenv('SB_PROCESSING_CACHE_DIR', str(tmp_path / 'cache'))
    source = tmp_path / 'in.wav'
    source.touch()
    jobs = []

    def capture(inputs, output, **kwargs):
        jobs.append(kwargs)
        return [(str(source), 'out.wav', None)]

    monkeypatch.setattr(studio_backend, 'run_batch', capture)

    def job(params, *extra):
        panel_presets.slots('save', 1, {'params': params})
        args = ['-i', str(source), '-o', str(tmp_path / 'out'), '--preset-slot', '1']
        assert processing_cli.main(args + list(extra)) == 0
        return jobs[-1]

    assert job({})['deshimmer'] == 'mix6'
    assert job({'deshimmer': 'off'})['deshimmer'] == 'off'
    assert job({'eq': 'Bright'})['style_mode'] == 'eq_only'
    assert job({'deshimmer': 'mix6'}, '--deshimmer=off')['deshimmer'] == 'off'
    assert job({'deshimmer': 'off'}, '--deshimmer', 'mix6')['deshimmer'] == 'mix6'
    assert job({'bypass': ['reshape']})['deshimmer'] == 'off'
    assert job({}, '--bypass', 'reshape')['deshimmer'] == 'off'
    assert job({}, '--style-mode', 'styled')['deshimmer'] == 'off'
