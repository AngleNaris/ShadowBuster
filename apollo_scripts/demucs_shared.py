"""Demucs model runner for the Manager-selected Python. Preserve floating-point stem levels."""
import sys
from pathlib import Path

import soundfile as sf
import torch
from demucs.apply import apply_model
from demucs.audio import convert_audio
from demucs.pretrained import get_model


def separate(source, output, model_name, device, bundled_repo=None):
    if bundled_repo is None:
        model = get_model(model_name).cpu().eval()
    else:
        if model_name != "htdemucs":
            raise ValueError("The offline runtime only includes the htdemucs checkpoint")
        model = get_model("955717e8", repo=bundled_repo).cpu().eval()
    samples, rate = sf.read(source, dtype="float32", always_2d=True)
    audio = convert_audio(torch.from_numpy(samples.T.copy()), rate, model.samplerate, model.audio_channels)
    reference = audio.mean(0)
    mean, deviation = reference.mean(), reference.std()
    normalized = (audio - mean) / deviation.clamp_min(1e-8)
    with torch.inference_mode():
        stems = apply_model(model, normalized[None], device=device, progress=True)[0].cpu()
    directory = output / model_name / source.stem
    directory.mkdir(parents=True, exist_ok=True)
    for stem, name in zip(stems, model.sources):
        sf.write(directory / (name + ".wav"), (stem * deviation + mean).T.numpy(), model.samplerate, subtype="FLOAT")


if __name__ == "__main__":
    audio_file, output_dir, model_id, device, *repo = sys.argv[1:]
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "mps" and not torch.backends.mps.is_available():
        sys.exit("DEMUCS_MPS_UNSUPPORTED: MPS not available")
    try:
        separate(Path(audio_file), Path(output_dir), model_id, device, Path(repo[0]) if repo else None)
    except (NotImplementedError, RuntimeError) as exc:
        message = str(exc).lower()
        if device == "mps" and "mps" in message and any(
            marker in message for marker in ("not implemented", "not supported", "does not support")
        ):
            sys.exit(f"DEMUCS_MPS_UNSUPPORTED: {exc}")
        raise
