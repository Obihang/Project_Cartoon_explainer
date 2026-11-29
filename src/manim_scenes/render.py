"""Renderer entry point for optional Manim Community Edition scenes."""

import io
import subprocess
from contextlib import redirect_stderr
from pathlib import Path

import imageio_ffmpeg

from src.manim_scenes.common import configure_manim_aspect


def render_manim_scene(
    template: str,
    duration: float,
    out_path: Path,
    aspect: str = "9:16",
    draft: bool = False,
) -> Path:
    """Render a named Manim scene template to out_path at exact target size/fps."""
    try:
        import manim  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            f"Manim is not installed ({exc}). Install optional deps with: pip install -r requirements-manim.txt"
        ) from exc

    from src.manim_scenes.bonds_compare import BondsCompareScene
    from src.manim_scenes.diamond_lattice import DiamondLatticeScene
    from src.manim_scenes.graphite_layers import GraphiteLayersScene

    registry = {
        "diamond_lattice": DiamondLatticeScene,
        "graphite_layers": GraphiteLayersScene,
        "bonds_compare": BondsCompareScene,
    }
    scene_cls = registry.get(template)
    if scene_cls is None:
        raise ValueError(f"Unknown Manim template '{template}'. Valid: {sorted(registry)}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_mp4 = out_path.with_name(f"{out_path.stem}_manim_raw.mp4")

    stderr_buf = io.StringIO()
    try:
        with manim.tempconfig(
            {
                "media_dir": str(out_path.parent / "_manim_media"),
                "output_file": str(raw_mp4),
                "verbosity": "WARNING",
                "progress_bar": "none",
            }
        ):
            target_w, target_h = configure_manim_aspect(manim.config, aspect=aspect, draft=draft)
            target_fps = 20 if draft else 30
            with redirect_stderr(stderr_buf):
                scene = scene_cls(duration=duration, aspect=aspect, show_labels=False)
                scene.render()
    except Exception as exc:
        tail = "\n".join(stderr_buf.getvalue().splitlines()[-30:])
        raise RuntimeError(f"Manim render failed for '{template}': {exc}\n{tail}") from exc

    if not raw_mp4.exists():
        # Fallback: locate rendered mp4 under _manim_media if Manim wrote to default subdir
        candidates = list((out_path.parent / "_manim_media").rglob(f"{raw_mp4.stem}.mp4"))
        if not candidates:
            tail = "\n".join(stderr_buf.getvalue().splitlines()[-30:])
            raise RuntimeError(f"Manim did not produce output mp4 for '{template}'.\n{tail}")
        raw_mp4 = candidates[0]

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_exe,
        "-y",
        "-loglevel",
        "error",
        "-nostats",
        "-i",
        str(raw_mp4),
        "-vf",
        f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,crop={target_w}:{target_h},fps={target_fps}",
        "-t",
        f"{duration:.3f}",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-pix_fmt",
        "yuv420p",
        str(out_path),
    ]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        tail = "\n".join((res.stderr or "").splitlines()[-30:])
        raise RuntimeError(f"FFmpeg re-encode failed for Manim scene '{template}':\n{tail}")

    return out_path
