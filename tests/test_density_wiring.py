"""「密度」从界面到母带子进程的连线：UI 分段 → GUI 映射 → 后端命令 / CLI。"""
from pathlib import Path

import pytest

import processing_cli
import studio_backend as backend
from mastering.density import DENSITY_MODES

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
APP = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")


def test_ui_offers_every_density_mode_with_light_default():
    for mode in DENSITY_MODES:
        assert f'data-density="{mode}"' in HTML
    assert 'data-density="light" aria-pressed="true"' in HTML
    assert 'loadValue("density", "light")' in APP
    # 进入处理参数与预设快照
    assert "density: getDensity()" in APP and "density: getDensity," in APP
    assert "density: setDensity," in APP


@pytest.mark.parametrize("argv, expected", [([], "light"), (["--density", "off"], "off")])
def test_cli_forwards_density(tmp_path, monkeypatch, argv, expected):
    assert backend.DEFAULTS["density"] == "light"
    seen = {}
    monkeypatch.setattr(backend, "run_batch", lambda inputs, out, **kw: seen.update(kw) or [])
    src = tmp_path / "a.wav"
    src.write_bytes(b"")
    processing_cli.main(["-i", str(src), "-o", str(tmp_path / "out"), "--density-scope", "high,low"] + argv)
    assert seen["density"] == expected
    assert seen["density_scope"] == "low,high"


@pytest.mark.parametrize("mode", DENSITY_MODES)
def test_independent_mastering_command_carries_density(monkeypatch, mode):
    calls = []
    monkeypatch.setattr(backend, "_run_stream", lambda cmd, *a, **k: calls.append(cmd))
    monkeypatch.setattr(backend, "read_mastering_stats", lambda path: {})
    backend.stage_soren("in.wav", "out.wav", style_mode="off", density=mode, density_scope="low,high")
    cmd = calls[-1]
    assert cmd[cmd.index("--density") + 1] == mode
    assert cmd[cmd.index("--density-scope") + 1] == "low,high"


@pytest.mark.parametrize("flags, expected", [([], 0.6), (["--resonance-amount", "0"], 0)])
def test_cli_resonance_default_and_explicit_zero_reach_mastering(tmp_path, monkeypatch, flags, expected):
    src = tmp_path / "in.wav"
    src.touch()
    calls = []
    def run_batch(inputs, out, **options):
        backend.stage_soren(inputs[0], tmp_path / "out.wav", style_mode="off",
                            resonance_amount=options["resonance_amount"])
        return []
    monkeypatch.setattr(backend, "run_batch", run_batch)
    monkeypatch.setattr(backend, "_run_stream", lambda cmd, *a, **k: calls.append(cmd))
    monkeypatch.setattr(backend, "read_mastering_stats", lambda path: {})
    assert processing_cli.main(["-i", str(src), "-o", str(tmp_path), *flags]) == 0
    cmd = calls[0]
    assert float(cmd[cmd.index("--resonance-amount") + 1]) == expected


def test_loud_mastering_command_carries_original_source_and_ffmpeg(monkeypatch, tmp_path):
    calls = []
    original = tmp_path / "original.wav"
    monkeypatch.setattr(backend, "ffmpeg_bin", lambda: "verified-ffmpeg")
    monkeypatch.setattr(backend, "_run_stream", lambda cmd, *a, **k: calls.append((cmd, k["env"])))
    monkeypatch.setattr(backend, "read_mastering_stats", lambda path: {})
    backend.stage_soren("in.wav", "out.wav", style_mode="off", loudness="loud", section_source=original)
    cmd, env = calls[-1]
    assert cmd[cmd.index("--section-source") + 1] == str(original.resolve())
    assert env["SB_FFMPEG"] == "verified-ffmpeg"


def test_gui_mapping_forwards_density():
    pytest.importorskip("PySide6.QtWebEngineWidgets")
    import main as app_main
    assert app_main.collect_pipeline_kwargs({})[0]["density"] == "light"
    assert app_main.collect_pipeline_kwargs({"density": "standard"})[0]["density"] == "standard"
    assert app_main.collect_pipeline_kwargs({"density_scope": "low,high"})[0]["density_scope"] == "low,high"


def test_packaged_mastering_uses_bundled_runtime_not_gpu_env(tmp_path, monkeypatch):
    """GPU 环境只替换 PYTHON；母带子进程须用安装包内置运行时（含 pedalboard）。"""
    bundled = tmp_path / "env" / "python.exe"
    bundled.parent.mkdir()
    bundled.write_bytes(b"")
    monkeypatch.setattr(backend, "ASSETS", tmp_path)
    monkeypatch.setattr(backend, "PYTHON", Path("C:/gpu-env/python.exe"))
    calls = []
    monkeypatch.setattr(backend, "_run_stream", lambda cmd, *a, **k: calls.append(cmd))
    monkeypatch.setattr(backend, "read_mastering_stats", lambda path: {})
    backend.stage_soren("in.wav", "out.wav", style_mode="off")
    assert Path(calls[-1][0]) == bundled
    monkeypatch.setattr(backend, "ASSETS", None)
    backend.stage_soren("in.wav", "out.wav", style_mode="off")
    assert Path(calls[-1][0]) == Path("C:/gpu-env/python.exe")
