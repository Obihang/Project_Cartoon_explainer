"""2D Lip-Sync engine: supports Rhubarb Lip Sync binary with a fast CPU fallback."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf


def _analyze_rhubarb(wav_path: Path, fps: int, duration: float, rhubarb_bin: str) -> list[str]:
    """Run Rhubarb Lip Sync CLI and sample mouth cues at the target FPS."""
    proc = subprocess.run(
        [rhubarb_bin, "-f", "json", str(wav_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    data = json.loads(proc.stdout)
    cues = data.get("mouthCues", [])
    total_frames = max(1, int(round(duration * fps)))
    timeline = ["X"] * total_frames

    for cue in cues:
        val = cue.get("value", "X")
        if val not in ("X", "A", "B", "C", "D", "E", "F"):
            val = "C" if val in ("G", "H") else "X"
        start_f = max(0, int(cue["start"] * fps))
        end_f = min(total_frames, int(cue["end"] * fps))
        for f in range(start_f, end_f):
            timeline[f] = val
    return timeline


def _analyze_amplitude_visemes(wav_path: Path, fps: int) -> list[str]:
    """Fast CPU-only audio envelope + spectral brightness viseme analyzer."""
    samples, sr = sf.read(str(wav_path), dtype="float32")
    if samples.ndim > 1:
        samples = samples.mean(axis=1)

    hop = max(1, int(sr / fps))
    total_frames = max(1, int(np.ceil(len(samples) / hop)))

    # Normalize against 95th percentile RMS so quiet/loud voices both animate well
    rms_list: list[float] = []
    zcr_list: list[float] = []
    for i in range(total_frames):
        chunk = samples[i * hop : (i + 1) * hop]
        if len(chunk) == 0:
            rms_list.append(0.0)
            zcr_list.append(0.0)
            continue
        rms = float(np.sqrt(np.mean(chunk * chunk)))
        zcr = float(np.mean(np.abs(np.diff(np.signbit(chunk)))))
        rms_list.append(rms)
        zcr_list.append(zcr)

    rms_arr = np.array(rms_list, dtype="float32")
    ref = float(np.percentile(rms_arr, 95)) if len(rms_arr) else 1.0
    ref = max(ref, 1e-4)

    timeline: list[str] = []
    for idx, (rms, zcr) in enumerate(zip(rms_list, zcr_list)):
        norm = rms / ref
        if norm < 0.08:
            shape = "X"
        elif norm < 0.22:
            shape = "A" if (idx % 2 == 0) else "B"
        elif norm < 0.45:
            shape = "F" if zcr > 0.18 else "B"
        elif norm < 0.72:
            shape = "E" if zcr < 0.10 else "C"
        else:
            shape = "D"
        timeline.append(shape)

    return timeline


def generate_viseme_timeline(wav_path: Path, fps: int = 30) -> list[str]:
    """Return a list of mouth shape codes ('X', 'A'..'F') per video frame."""
    info = sf.info(str(wav_path))
    duration = float(info.duration)

    rhubarb_bin = shutil.which("rhubarb")
    if rhubarb_bin:
        try:
            return _analyze_rhubarb(wav_path, fps, duration, rhubarb_bin)
        except Exception as exc:
            print(f"Rhubarb failed ({exc}); using built-in CPU viseme analyzer.")

    return _analyze_amplitude_visemes(wav_path, fps)
