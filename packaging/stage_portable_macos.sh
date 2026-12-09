#!/usr/bin/env bash
# Bundle preinstalled arm64 standalone CPython, DSP assets and cached weights.
set -euo pipefail
cd "$(dirname "$0")/.."
stage="${1:?Supply a new runtime staging directory}"
[[ ! -e "$stage" ]]
base="$("${SB_INFER_PY:?}" -c 'import sys; print(sys.base_prefix)')"
ver="$("$SB_INFER_PY" -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')"
site="$("$SB_INFER_PY" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"
ckpt="${SB_TORCH_HOME:?}/hub/checkpoints/955717e8-8726e21a.th"
[[ -s "$ckpt" && -s "${SB_APOLLO:?}/ckpts/lew/apollo_model_uni.ckpt" && -s "${SB_SOREN:?}/model/genre_model.joblib" ]]
mkdir -p "$stage"/{env/bin,env/lib,Apollo,Soren_src,ffmpeg/bin,plugins,mastering,torch_home/hub/checkpoints,hf_home}
cp -L "$base/bin/python$ver" "$stage/env/bin/python"
ditto "$base/lib/python$ver" "$stage/env/lib/python$ver"
ditto "$site" "$stage/env/lib/python$ver/site-packages"
for lib in "$base"/lib/*.dylib; do
    [[ ! -e "$lib" ]] || cp -L "$lib" "$stage/env/lib/"
done
for dir in look2hear ckpts; do ditto "$SB_APOLLO/$dir" "$stage/Apollo/$dir"; done
for dir in model profiles secured_genres; do ditto "$SB_SOREN/$dir" "$stage/Soren_src/$dir"; done
cp apollo_scripts/*.py packaging/macos/lew_upscale.py "$stage/Apollo/"
cp packaging/soren_core.py "$stage/Soren_src/core_decrypted.py"
cp packaging/soren_original.py "$SB_SOREN/test_model.py" "$stage/Soren_src/"
cp mastering/*.py "$stage/mastering/"
cp audio_metrics.py pipeline_cache.py audio_worker.py "$stage/"
for name in "ZL Compressor" "ZL Limiter"; do
    ditto "${SB_MAC_PLUGINS:?}/$name.vst3" "$stage/plugins/$name.vst3"
done
cp -L "${SB_FFMPEG:?}" "$stage/ffmpeg/bin/ffmpeg"
# Pin the same published checkpoint verified in the earlier arm64 preview.
printf '%s  %s\n' 8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4 "$ckpt" | shasum -a 256 -c >/dev/null
cp "$ckpt" "$stage/torch_home/hub/checkpoints/"
"$stage/env/bin/python" -IB - "$stage" <<'PY'
import pathlib, shutil, sys
root = pathlib.Path(sys.argv[1]).resolve()
assert pathlib.Path(sys.prefix).resolve() == root / "env"
for path in root.rglob("*"):
    if path.is_symlink() and (path.readlink().is_absolute() or not path.resolve(strict=True).is_relative_to(root)):
        raise SystemExit(f"Non-portable link: {path.relative_to(root)}")
for module in ("torch", "torchaudio", "demucs", "soundfile", "sklearn", "cryptography", "pedalboard", "librosa", "statsmodels", "numba", "matchering", "resampy"):
    imported = __import__(module)
    assert pathlib.Path(imported.__file__).resolve().is_relative_to(root), module
for cache in list(root.rglob("__pycache__")):
    shutil.rmtree(cache)
PY
# Import the actual Soren entry with its local models and exercise librosa's
# lazy feature imports before marking this runtime as buildable.
(
    cd "$stage/Soren_src"
    ../env/bin/python -B core_decrypted.py --help >/dev/null
    ../env/bin/python -IB -c 'import librosa; assert callable(librosa.feature.melspectrogram)'
)
touch "$stage/.offline-arm64"
