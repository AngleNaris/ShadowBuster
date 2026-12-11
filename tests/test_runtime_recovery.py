"""Regression coverage for desktop job ownership and output isolation."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
from unittest.mock import patch

import numpy as np
import pytest
import soundfile as sf

import draft_preview
import gpu_env
import main
from mastering import ffmpeg_runtime
import panel_params
import prepared_audio
import processing_cli
import runtime_process
import studio_backend as backend


BYPASS = ["lew", "bass", "drums", "reshape", "vocals", "soren"]


def test_work_parent_and_orphan_report_survive(tmp_path):
    song = tmp_path / "歌曲 #1.wav"
    sf.write(song, np.zeros((4410, 2)), 44100)
    target = tmp_path / "歌曲 #1_shadowbuster.wav"
    report = backend.quality_report_path(target)
    report.write_bytes(b"existing")
    out = backend.run_pipeline(song, tmp_path, work_dir=tmp_path, bypass=BYPASS)
    assert Path(out).name == "歌曲 #1_shadowbuster_v2.wav"
    assert Path(out).read_bytes() == song.read_bytes()
    assert report.read_bytes() == b"existing" and not target.exists()
    with pytest.raises(backend.PipelineError, match="用户取消"):
        backend.run_pipeline(song, tmp_path, work_dir=tmp_path, bypass=BYPASS, cancel=lambda: True)
    assert song.is_file() and not list(tmp_path.glob("sb-job-*"))


def test_late_output_collision_and_cancel(tmp_path, monkeypatch):
    src = tmp_path / "in.wav"
    src.write_bytes(b"new")
    choose = backend._versioned_output_path
    old = choose(tmp_path, "in")

    def race(directory, stem):
        path = choose(directory, stem)
        if path == old:
            old.write_bytes(b"peer")
        return path

    monkeypatch.setattr(backend, "_versioned_output_path", race)
    result = backend._publish_audio(src, tmp_path, "in", None)
    assert result.name == "in_shadowbuster_v2.wav"
    assert result.read_bytes() == b"new" and old.read_bytes() == b"peer"
    with pytest.raises(backend.PipelineError):
        backend._publish_audio(src, tmp_path, "stop", lambda: True)
    assert not list(tmp_path.glob("stop*")) and not list(tmp_path.glob(".sb-export-*"))


@pytest.mark.parametrize("conflict", ["missing.wav", "missing_shadowbuster.wav", "missing_shadowbuster.wav.quality.json"])
def test_failed_cli_does_not_write_json_into_audio_paths(tmp_path, conflict):
    args = ["-i", str(tmp_path / "missing.wav"), "-o", str(tmp_path), "--result-json", str(tmp_path / conflict)]
    assert processing_cli.main(args) == 1
    assert not (tmp_path / conflict).exists()


def test_ffmpeg_skips_old_path_and_propagates_to_demucs(tmp_path, monkeypatch):
    name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    old, new, shared = [tmp_path / folder / name for folder in ("old", "新 工具", "manager")]
    for path in (old, new, shared):
        path.parent.mkdir()
        path.touch()
    monkeypatch.delenv("SHADOW_RUNTIME_FFMPEG", raising=False)
    monkeypatch.delenv("SB_FFMPEG", raising=False)
    monkeypatch.delenv("SHADOW_RUNTIME_GPU_PYTHON", raising=False)
    monkeypatch.setenv("PATH", os.pathsep.join(str(p.parent) for p in (old, new)))
    monkeypatch.setattr(backend, "ASSETS", None)
    monkeypatch.setattr(backend.sys, "platform", "win32")
    monkeypatch.setattr(ffmpeg_runtime, "_supports_astats", lambda path, stamp: Path(path) != old)
    assert Path(backend.ffmpeg_bin()) == new
    with patch.object(backend, "_run_stream") as run:
        backend.stage_demucs(tmp_path / "input.wav", tmp_path)
    env = run.call_args.kwargs["env"]
    assert Path(env["SB_FFMPEG"]) == new
    assert Path(env["PATH"].split(os.pathsep)[0]) == new.parent
    monkeypatch.setenv("SHADOW_RUNTIME_FFMPEG", str(shared))
    assert Path(backend.ffmpeg_bin()) == shared
    monkeypatch.setattr(ffmpeg_runtime, "_supports_astats", lambda *a: False)
    with pytest.raises(backend.PipelineError, match="SB_FFMPEG"):
        backend.ffmpeg_bin()


def test_unicode_conversion_and_source_protection(tmp_path):
    src, dst = tmp_path / "中文 #1.wav", tmp_path / "成品.wav"
    sf.write(src, np.zeros(4800), 48000)
    original = src.read_bytes()
    with pytest.raises(backend.PipelineError, match="源文件"):
        backend.ffmpeg_convert(src, src)
    assert src.read_bytes() == original
    backend.ffmpeg_convert(src, dst)
    assert sf.info(dst).subtype == "FLOAT"
    assert sf.info(dst).frames == 4410


def test_progress_exception_reaps_child_and_next_job_runs(tmp_path):
    child = []

    def fail(_):
        child.extend(runtime_process._ACTIVE)
        raise ValueError("callback failed")

    code = "import time;print('LEW_PROGRESS 10',flush=True);time.sleep(30)"
    with pytest.raises(ValueError, match="callback failed"):
        backend._run_stream([sys.executable, "-c", code], tmp_path, on_progress=fail)
    assert len(child) == 1 and child[0].poll() is not None
    assert not runtime_process._ACTIVE
    assert backend._run_stream([sys.executable, "-c", "print(42,end='')"], tmp_path) == "42"
    with pytest.raises(backend.PipelineError, match="CUDA out of memory"):
        backend._run_stream([sys.executable, "-c", "import sys;sys.stderr.write('CUDA out of memory');sys.exit(1)"], tmp_path)


def test_cancel_silent_process(tmp_path):
    started = time.monotonic()
    with pytest.raises(backend.PipelineError, match="用户取消"):
        backend._run_stream([sys.executable, "-c", "import time; time.sleep(30)"], tmp_path,
                            cancel=lambda: time.monotonic() - started > .3)
    assert time.monotonic() - started < 15
    assert not runtime_process._ACTIVE


def test_shutdown_stops_capture_and_blocks_new_children(monkeypatch):
    monkeypatch.setattr(runtime_process, "_closing", False)
    result = []
    code = "import time; time.sleep(30)"
    thread = threading.Thread(target=lambda: result.append(runtime_process.capture([sys.executable, "-c", code])))
    thread.start()
    for _ in range(200):
        if runtime_process._ACTIVE:
            break
        time.sleep(.01)
    runtime_process.terminate_all()
    thread.join(5)
    assert not thread.is_alive() and result[0].returncode != 0
    assert not runtime_process._ACTIVE
    with pytest.raises(RuntimeError, match="正在关闭"):
        runtime_process.capture([sys.executable, "-c", "pass"])


def test_gpu_cancel_during_validation_cannot_activate(tmp_path, monkeypatch):
    (tmp_path / "python.exe").touch()
    cancelled = threading.Event()
    monkeypatch.setattr(gpu_env, "env_dir", lambda: tmp_path)
    monkeypatch.setattr(gpu_env, "installed_info", lambda **kw: None)
    monkeypatch.setattr(gpu_env, "validate_runtime", lambda *a, **kw: cancelled.set())
    monkeypatch.setattr(gpu_env, "assert_runtime_files", lambda *a: None)
    with patch.object(gpu_env, "_write_marker") as mark, pytest.raises(gpu_env.DownloadCancelled):
        gpu_env.revalidate_existing("1", "abc", cancel=cancelled.is_set)
    mark.assert_not_called()


def test_preview_rejection_keeps_cancel_and_start_failure_unlocks(tmp_path):
    song = tmp_path / "a.wav"
    song.touch()
    bridge = main.Bridge(None)
    bridge.cancel()
    with bridge._gpu_lock:
        bridge.previewRender(str(song), 0, 1, {})
        assert bridge._cancel_flag.is_set()
    with patch.object(threading.Thread, "start", side_effect=RuntimeError("cannot start")):
        bridge.previewRender(str(song), 0, 1, {})
        assert not bridge.process({"files": [str(song)]})
    assert not bridge._gpu_lock.locked() and not bridge._cache_gate.locked()


def test_late_draft_cannot_replace_selection_or_restore_failure(tmp_path, monkeypatch):
    song = tmp_path / "a.wav"
    song.touch()
    bridge = main.Bridge(None)
    monkeypatch.setattr(main, "collect_pipeline_kwargs", lambda p: ({}, []))

    def prepare(*args, **kw):
        session = kw["session"]
        session.configure(10, kw["cancel"], None)
        bridge.draftLookup(str(song), {}, 2)
        return {"notices": []}

    monkeypatch.setattr(draft_preview, "prepare", prepare)
    bridge.draftPrepare(str(song), 0, 1, {}, 1)
    bridge._preview_thread.join(3)
    assert bridge._draft_session_id is None and not bridge._gpu_lock.locked()
    assert json.loads(bridge.draftLookup(str(song), {}, 3))["id"] == 3
    session = bridge._draft_session
    try:
        with patch.object(main.backend, "run_batch", return_value=[]):
            assert bridge.process({"files": [str(song)], "output": str(tmp_path)})
            bridge.cancel()
            bridge._thread.join(3)
        assert not session.failed
        session.fail(RuntimeError("failed background"))
        assert bridge.draftLookup(str(song), {}, 4) == "null"
    finally:
        session.temp.cleanup()


def test_spec_failure_is_routed_and_drain_relinquishes_thread():
    bridge = main.Bridge(None)
    events = []
    bridge.previewOutputPeaks.connect(events.append)
    bridge._spec_thread = threading.current_thread()
    bridge._spec_queue = ["missing.wav", "good.wav"]
    with patch.object(main, "_spectrogram_payload", side_effect=[OSError("missing"), {"w": 1}]):
        bridge._spec_drain()
    assert list(map(json.loads, events)) == [{"path": "missing.wav", "error": "missing"},
                                           {"path": "good.wav", "spec": {"w": 1}}]
    assert bridge._spec_thread is None


def test_offline_demucs_retry_retains_weights_and_four_stem_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr(backend.sys, "platform", "darwin")
    monkeypatch.setattr(backend, "ASSETS", tmp_path)
    (tmp_path / ".offline-arm64").touch()
    weights = tmp_path / "torch_home/hub/checkpoints"
    weights.mkdir(parents=True)
    (weights / "955717e8-8726e21a.th").touch()
    assert panel_params.map_ui_params({})[0]["demucs_model"] == "htdemucs"
    with patch.object(backend, "ffmpeg_convert"), patch.object(prepared_audio, "demucs") as separate:
        prepared_audio.endpoints(backend, "song.wav", tmp_path, reconstruct=False)
        assert separate.call_args.kwargs["model"] == "htdemucs"
    with patch.object(backend, "_run_stream", side_effect=[backend.PipelineError("DEMUCS_MPS_UNSUPPORTED"), None]) as run:
        backend.stage_demucs("song.wav", tmp_path, device="mps")
    assert [call.args[0][-2:] for call in run.call_args_list] == [["mps", str(weights)], ["cpu", str(weights)]]


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js unavailable")
def test_webchannel_recovery():
    subprocess.run(["node", "tests/bridge_recovery.cjs"], cwd=Path(__file__).resolve().parents[1], check=True)


def test_reference_artifact_cleaned_on_failure(tmp_path, monkeypatch):
    import mastering.__main__ as entry
    created = []

    def fail(*args, **kwargs):
        artifact = kwargs["reference_cache_artifact"]
        artifact.write_text("temporary")
        created.append(artifact.parent)
        raise ValueError("mastering interrupted")

    monkeypatch.setattr(entry, "master_file", fail)
    monkeypatch.setattr(sys, "argv", ["mastering", "song.wav", "out.wav", "--reference", "ref.wav"])
    with pytest.raises(ValueError, match="mastering interrupted"):
        entry.main()
    assert created and not created[0].exists()


def test_shutdown_waits_for_job_cleanup(tmp_path, monkeypatch):
    bridge = main.Bridge(None)
    started, finished = threading.Event(), threading.Event()
    monkeypatch.setattr(main, "collect_pipeline_kwargs", lambda p: ({}, []))

    def batch(*args, **kw):
        started.set()
        bridge._cancel_flag.wait(2)
        finished.set()
        return []

    monkeypatch.setattr(backend, "run_batch", batch)
    assert bridge.process({"files": ["audio.wav"], "output": str(tmp_path)})
    assert started.wait(1)
    bridge.cancel()
    bridge.wait_for_cleanup()
    assert finished.is_set() and not bridge._gpu_lock.locked()
