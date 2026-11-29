"""Final FFmpeg compositor: combines animated video, TTS audio, optional BGM, and ASS subtitles."""

import subprocess
from pathlib import Path

import imageio_ffmpeg


def compose_final_video(
    video_path: Path,
    narration_wav: Path,
    output_mp4: Path,
    subtitle_ass: Path | None = None,
    bgm_file: Path | None = None,
    bgm_volume: float = 0.12,
) -> Path:
    """Mux video, narration, optional BGM, and burn in styled ASS subtitles."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    cmd = [ffmpeg_exe, "-y", "-loglevel", "error", "-nostats", "-i", str(video_path), "-i", str(narration_wav)]
    filter_parts: list[str] = []

    if subtitle_ass and subtitle_ass.exists():
        # Escape colons/backslashes for FFmpeg ass filter
        escaped_ass = str(subtitle_ass.resolve()).replace("\\", "/").replace(":", "\\:")
        filter_parts.append(f"[0:v]ass='{escaped_ass}'[vout]")
        v_map = "[vout]"
    else:
        v_map = "0:v"

    if bgm_file and bgm_file.exists():
        cmd.extend(["-stream_loop", "-1", "-i", str(bgm_file)])
        filter_parts.append(
            f"[2:a]volume={bgm_volume}[bgm];[1:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
        )
        a_map = "[aout]"
    else:
        a_map = "1:a"

    if filter_parts:
        cmd.extend(["-filter_complex", ";".join(filter_parts)])

    cmd.extend(
        [
            "-map",
            v_map,
            "-map",
            a_map,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            str(output_mp4),
        ]
    )

    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        tail = "\n".join((res.stderr or "").splitlines()[-30:])
        raise RuntimeError(f"FFmpeg compositing failed (exit {res.returncode}):\n{tail}")
    return output_mp4
