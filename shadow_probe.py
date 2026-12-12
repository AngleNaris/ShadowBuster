"""Shadow Manager probes run before Qt or the single-instance lock."""
import json
import os
from pathlib import Path
import subprocess
import sys

from studio_backend import APP_VERSION


def _runs(command, timeout):
    try:
        result = subprocess.run(command, timeout=timeout, capture_output=True,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def runtime_checks(runtime):
    # Both the portable app and the installer ship this CPU runtime. Do not
    # let a developer Python, a shared GPU or a system FFmpeg hide a broken ZIP.
    python = runtime / "env/python.exe"
    ffmpeg = runtime / "ffmpeg/bin/ffmpeg.exe"
    imports = "import numpy, scipy, soundfile, torch, torchaudio, demucs, pedalboard"
    hub = runtime / "hf_home/hub"
    return [
        {"id": "python-runtime", "ok": python.is_file()},
        {"id": "audio-imports", "ok": python.is_file() and _runs(
            [str(python), "-I", "-B", "-c", imports], 60)},
        {"id": "ffmpeg", "ok": ffmpeg.is_file() and _runs([str(ffmpeg), "-version"], 10)},
        {"id": "apollo-assets", "ok": (runtime / "Apollo/lew_upscale.py").is_file()
         and (runtime / "Apollo/ckpts").is_dir()},
        {"id": "offline-models", "ok": all(
            any(p.stat().st_size > 1024 ** 2 for p in
                (hub / f"models--adefossez--{model}/snapshots").glob("*/*.safetensors"))
            for model in ("HTDemucs", "HTDemucs-6s"))},
    ]


def emit(report):
    line = json.dumps(report) + "\n"
    path = os.environ.get("SHADOW_PROBE_REPORT_FILE")
    if path:
        with open(path, "x", encoding="utf-8") as stream:
            stream.write(line)
    if sys.stdout is not None:
        sys.stdout.write(line)
    elif os.name == "nt":
        # PyInstaller windowed builds have no sys.stdout, even with a pipe.
        import ctypes
        kernel = ctypes.windll.kernel32
        kernel.GetStdHandle.restype = ctypes.c_void_p
        handle = ctypes.c_void_p(kernel.GetStdHandle(-11))
        data = line.encode("utf-8")
        written = ctypes.c_ulong()
        kernel.WriteFile(handle, data, len(data), ctypes.byref(written), None)


def main(args):
    root = Path(sys.executable if getattr(sys, "frozen", False) else __file__).parent
    checks = [{"id": "version", "ok": True}]
    if args[0] == "--shadow-self-test":
        checks.extend(runtime_checks(root / "runtime"))
    ok = all(check["ok"] for check in checks)
    emit({"schemaVersion": 1, "productId": "shadowbuster", "version": APP_VERSION,
          "ok": ok, "checks": checks})
    return 0 if ok else 1
