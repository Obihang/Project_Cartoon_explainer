"""Renderer entry point for optional Manim Community Edition scenes with SHA-1 caching."""

import hashlib
import io
import json
import shutil
import subprocess
from contextlib import redirect_stderr
from pathlib import Path
from typing import Any

import imageio_ffmpeg

from src.manim_scenes.common import configure_manim_aspect
from src.manim_scenes.schema import validate_visual_params


def manim_cache_key(
    template: str,
    params: dict[str, Any] | None,
    duration: float,
    aspect: str,
    draft: bool,
) -> str:
    """Compute a deterministic SHA-1 cache key for a rendered Manim clip."""
    payload = json.dumps(
        {
            "template": template,
            "params": params or {},
            "duration": round(float(duration), 1),
            "aspect": aspect,
            "draft": bool(draft),
        },
        sort_keys=True,
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def render_manim_scene(
    template: str,
    duration: float,
    out_path: Path,
    aspect: str = "9:16",
    draft: bool = False,
    params: dict[str, Any] | None = None,
    cache_dir: Path | None = None,
) -> Path:
    """Render a named Manim scene template (or example) to out_path at exact target size/fps."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    key = manim_cache_key(template, params, duration, aspect, draft)
    cached_mp4 = (cache_dir / f"{key}.mp4") if cache_dir is not None else None
    if cached_mp4 is not None and cached_mp4.exists() and cached_mp4.stat().st_size > 0:
        shutil.copy2(cached_mp4, out_path)
        return out_path

    try:
        import manim  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            f"Manim is not installed ({exc}). Install optional deps with: pip install -r requirements-manim.txt"
        ) from exc

    from src.manim_scenes.examples.bonds_compare import BondsCompareScene
    from src.manim_scenes.examples.diamond_lattice import DiamondLatticeScene
    from src.manim_scenes.examples.graphite_layers import GraphiteLayersScene
    from src.manim_scenes.library import LIBRARY_SCENES

    example_registry = {
        "diamond_lattice": DiamondLatticeScene,
        "graphite_layers": GraphiteLayersScene,
        "bonds_compare": BondsCompareScene,
    }

    is_library = template in LIBRARY_SCENES
    if is_library:
        validated = validate_visual_params(template, params)
        if validated is None:
            raise ValueError(f"Invalid params for Manim template '{template}': {params}")
        scene_cls = LIBRARY_SCENES[template]
    elif template in example_registry:
        validated = None
        scene_cls = example_registry[template]
    else:
        raise ValueError(f"Unknown Manim template '{template}'. Valid: {sorted(LIBRARY_SCENES)}")

    raw_mp4 = out_path.with_name(f"{out_path.stem}_manim_raw.mp4")
    stderr_buf = io.StringIO()
    try:
        with manim.tempconfig(
            {
                "media_dir": str(out_path.parent / "_manim_media"),
                "output_file": str(raw_mp4),
                "verbosity": "WARNING",
                "progress_bar": "none",
                "ffmpeg_executable": imageio_ffmpeg.get_ffmpeg_exe(),
            }
        ):
            target_w, target_h = configure_manim_aspect(manim.config, aspect=aspect, draft=draft)
            target_fps = 20 if draft else 30
            with redirect_stderr(stderr_buf):
                if is_library:
                    scene = scene_cls(params=validated, duration=duration, aspect=aspect)
                else:
                    scene = scene_cls(duration=duration, aspect=aspect, show_labels=False)
                scene.render()
    except Exception as exc:
        tail = "\n".join(stderr_buf.getvalue().splitlines()[-30:])
        raise RuntimeError(f"Manim render failed for '{template}': {exc}\n{tail}") from exc

    if not raw_mp4.exists():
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

    if cached_mp4 is not None:
        cached_mp4.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out_path, cached_mp4)
    return out_path
