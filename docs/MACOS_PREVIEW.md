# ShadowBuster arm64 local preview

The macOS PyInstaller bundle contains the Qt shell and FFmpeg when specified.
The complete offline build still needs the existing Apollo and Soren inputs
documented in `BUILD.md`. A clean checkout cannot produce that full runtime.
The following preview uses a workspace-local external Python and cached
Demucs weights. It does not claim to replace the complete runtime.

1. Install `packaging/requirements-macos-preview.txt` into a local arm64 Python
   environment. Export `SB_SHELL_PY` and `SB_PYTHON` to the absolute interpreter
   path, `SB_FFMPEG` to a standalone arm64 executable named `ffmpeg`, and
   `TORCH_HOME` and `HF_HOME` to writable workspace directories.
2. Run `SB_SHELL_ONLY=1 bash packaging/build_macos.sh`. The build generates a
   padded square ICNS, uses the same image in the live Dock tile, and verifies
   strict ad-hoc signing.
3. From the bundled executable, start the UI or run
   `--cli --cpu -i INPUT.wav -o OUTPUT_DIR --demucs-model htdemucs --bypass lew,bass,drums,reshape,soren --vocal-gain-db 1 --no-cache`.
   This exercises real four-stem separation, the vocal DSP stage and a WAV
   export. The supported Mac baseline is CPU. `SB_DEVICE=mps` opts into MPS and
   falls back only on an unavailable backend or unsupported MPS operation.
   Use `SB_TRACE=1` with `SB_TRACE_FILE` to confirm a retry.
4. Do not modify the signed app after building it. Manager distribution is
   pending support for safe in-bundle relative symlinks. No Finder static icon,
   public signing or notarization claim is made.

The preview has no ONNX model path. CoreML is not an alternative execution
provider for its existing PyTorch Demucs checkpoints.
