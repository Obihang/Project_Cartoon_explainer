"""Multi-engine TTS module supporting local Kokoro-ONNX and Edge-TTS fallback."""

import asyncio
import hashlib
import shutil
import urllib.request
from pathlib import Path

import edge_tts
import numpy as np
import soundfile as sf

KOKORO_MODEL_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx"
)
KOKORO_VOICES_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"
)


def _ensure_kokoro_models(models_dir: Path) -> tuple[Path, Path]:
    """Download Kokoro ONNX model and voices once if not already cached."""
    models_dir.mkdir(parents=True, exist_ok=True)
    model_path = models_dir / "kokoro-v1.0.onnx"
    voices_path = models_dir / "voices-v1.0.bin"

    if not model_path.exists():
        print("Downloading Kokoro-v1.0 ONNX model (~80 MB, one-time)...")
        urllib.request.urlretrieve(KOKORO_MODEL_URL, model_path)
    if not voices_path.exists():
        print("Downloading Kokoro voices bundle (one-time)...")
        urllib.request.urlretrieve(KOKORO_VOICES_URL, voices_path)
    return model_path, voices_path


def _synthesize_kokoro(
    text: str,
    output_wav: Path,
    voice: str,
    speed: float,
    models_dir: Path,
) -> float:
    """Synthesize speech locally on CPU using kokoro-onnx."""
    from kokoro_onnx import Kokoro

    model_path, voices_path = _ensure_kokoro_models(models_dir)
    kokoro = Kokoro(str(model_path), str(voices_path))
    samples, sample_rate = kokoro.create(text, voice=voice, speed=speed, lang="en-us")
    sf.write(str(output_wav), samples, sample_rate)
    return float(len(samples)) / float(sample_rate)


async def _edge_tts_async(text: str, mp3_path: Path, voice: str) -> None:
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(mp3_path))


def _synthesize_edge(text: str, output_wav: Path, voice: str) -> float:
    """Synthesize speech via Edge-TTS and convert to WAV using imageio-ffmpeg."""
    import subprocess
    import imageio_ffmpeg

    temp_mp3 = output_wav.with_suffix(".mp3")
    asyncio.run(_edge_tts_async(text, temp_mp3, voice))

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-i",
            str(temp_mp3),
            "-ar",
            "24000",
            "-ac",
            "1",
            str(output_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    temp_mp3.unlink(missing_ok=True)
    data, sr = sf.read(str(output_wav))
    return float(len(data)) / float(sr)


def synthesize_scene_audio(
    text: str,
    output_wav: Path,
    engine: str = "kokoro",
    kokoro_voice: str = "af_heart",
    edge_voice: str = "en-US-GuyNeural",
    speed: float = 1.05,
    models_dir: Path = Path("assets/models"),
    cache_dir: Path | None = None,
) -> float:
    """Generate a WAV file for a scene (with optional SHA-1 disk cache) and return its duration."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    chosen = engine.lower()
    active_voice = kokoro_voice if chosen == "kokoro" else edge_voice
    cache_key = hashlib.sha1(f"{text}|{chosen}|{active_voice}|{speed}".encode("utf-8")).hexdigest()

    cached_wav: Path | None = None
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        cached_wav = cache_dir / f"{cache_key}.wav"
        if cached_wav.exists() and cached_wav.stat().st_size > 0:
            shutil.copy2(cached_wav, output_wav)
            print(f"      [TTS] cache hit ({cache_key[:8]})")
            return float(sf.info(str(output_wav)).duration)
        print(f"      [TTS] synthesizing ({cache_key[:8]})")

    used_requested_engine = True
    if chosen == "kokoro":
        try:
            dur = _synthesize_kokoro(text, output_wav, kokoro_voice, speed, models_dir)
        except Exception as exc:
            print(f"Kokoro TTS failed ({exc}); falling back to Edge-TTS...")
            used_requested_engine = False
            dur = _synthesize_edge(text, output_wav, edge_voice)
    else:
        dur = _synthesize_edge(text, output_wav, edge_voice)

    if used_requested_engine and cached_wav is not None and output_wav.exists():
        shutil.copy2(output_wav, cached_wav)
    return dur


def concatenate_wavs(wav_paths: list[Path], output_wav: Path, gap_sec: float = 0.25) -> list[tuple[float, float]]:
    """Concatenate scene WAVs with a short pause and return [(start, end), ...] per scene."""
    if not wav_paths:
        raise ValueError("No WAV files provided to concatenate.")

    chunks: list[np.ndarray] = []
    timings: list[tuple[float, float]] = []
    target_sr: int | None = None
    cursor = 0.0

    for idx, wav_path in enumerate(wav_paths):
        data, sr = sf.read(str(wav_path), dtype="float32")
        if data.ndim > 1:
            data = data.mean(axis=1)
        if target_sr is None:
            target_sr = sr
        elif sr != target_sr:
            # Simple linear resampling if sample rates differ
            new_len = int(len(data) * target_sr / sr)
            data = np.interp(
                np.linspace(0, len(data) - 1, new_len),
                np.arange(len(data)),
                data,
            ).astype("float32")

        dur = len(data) / float(target_sr)
        timings.append((cursor, cursor + dur))
        chunks.append(data)
        cursor += dur

        if idx < len(wav_paths) - 1 and gap_sec > 0:
            silence = np.zeros(int(gap_sec * target_sr), dtype="float32")
            chunks.append(silence)
            cursor += gap_sec

    combined = np.concatenate(chunks)
    sf.write(str(output_wav), combined, target_sr)
    return timings
