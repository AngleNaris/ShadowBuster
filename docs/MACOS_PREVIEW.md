# ShadowBuster arm64 offline bundle

The release-shaped local build packages the Qt shell, FFmpeg, standalone
CPython, PyTorch and the htdemucs four-stem checkpoint. The same bundle
contains the Apollo/Lew checkpoint and inference source, Soren model,
profiles and secured genres, and the native ZL VST3 bundles. The build uses
preseeded inputs and does not download models. Review redistribution rights
for model, codec and plugin inputs before publishing any bundle.

## Build from local inputs

Set these paths to known local build artifacts before calling the staging script.

| Variable | Input |
| --- | --- |
| `SB_INFER_PY` | arm64 standalone CPython venv with Demucs, torch, torchaudio, NumPy/SciPy, soundfile, librosa, numba, statsmodels, sklearn, cryptography, matchering, resampy and pedalboard |
| `SB_APOLLO` | Apollo component with `look2hear` and `ckpts/lew/apollo_model_uni.ckpt` |
| `SB_SOREN` | Soren component with `test_model.py`, `model`, `profiles` and `secured_genres` |
| `SB_TORCH_HOME` | Cache with the pinned `hub/checkpoints/955717e8-8726e21a.th` |
| `SB_MAC_PLUGINS` | Parent directory of the two arm64 ZL VST3 bundles |
| `SB_FFMPEG` | Standalone arm64 FFmpeg executable |
| `SB_SHELL_PY` | PyInstaller and PySide6 build interpreter |

```sh
packaging/stage_portable_macos.sh "$SB_MAC_RUNTIME_STAGE"
bash packaging/build_macos.sh
codesign --verify --deep --strict dist/ShadowBuster.app
```

The stage path must be new. The build copies the Python installation and
dependencies into `Contents/Resources/runtime`, without a `pyvenv.cfg`, venv
launchers or external symlinks. It reseals the final bundle ad hoc. The old
`runtime_sync_macos.sh` development venv is not relocatable and cannot be used
as a distributable runtime input.

## Offline use

Copy the bundle to a new directory and invoke
`ShadowBuster.app/Contents/MacOS/ShadowBuster --cli --cpu -i INPUT.wav -o OUTPUT_DIR --no-cache`.
For a separation-and-vocal-DSP baseline, add
`--bypass lew,bass,drums,reshape,soren --vocal-gain-db 1`. For a Lew and Soren
spot check, use `--bypass bass,drums,reshape --style-mode styled`.
The offline build defaults to htdemucs and loads the local checkpoint only.
Six-stem htdemucs_6s is not included and is rejected with an explicit message.
CPU is the macOS separation baseline. `SB_DEVICE=mps` opts into MPS where
supported. This is neither a CoreML path nor a Developer ID/notarization claim.

`SB_SHELL_ONLY=1` still builds a developer shell preview without packaging the
inference runtime. That preview needs external runtime inputs and is not a
distributable offline bundle.
