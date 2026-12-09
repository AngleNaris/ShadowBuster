from pathlib import Path

import pytest

import studio_backend as backend


@pytest.mark.parametrize("reason, retries", [
    ("DEMUCS_MPS_UNSUPPORTED: MPS not available", True),
    ("invalid input", False),
    ("用户取消", False),
])
def test_only_unsupported_mps_is_retried(tmp_path, monkeypatch, reason, retries):
    calls = []
    monkeypatch.setattr(backend.sys, "platform", "darwin")
    monkeypatch.setattr(backend, "ASSETS", None)

    def run(argv, *args, **kwargs):
        calls.append(argv)
        if len(calls) == 1:
            raise backend.PipelineError(reason)

    monkeypatch.setattr(backend, "_run_stream", run)
    if retries:
        backend.stage_demucs(Path("样本 录音.wav"), tmp_path, device="mps")
    else:
        with pytest.raises(backend.PipelineError):
            backend.stage_demucs(Path("样本 录音.wav"), tmp_path, device="mps")
    assert [args[-1] for args in calls] == (["mps", "cpu"] if retries else ["mps"])
