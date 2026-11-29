"""Preview CLI: render a 5s Manim template and save a 6-frame contact sheet PNG."""

import argparse
import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

from src.manim_scenes.render import render_manim_scene
from src.manim_scenes.schema import validate_visual_params


def build_contact_sheet(mp4_path: Path, out_png: Path, duration: float = 5.0) -> Path:
    """Extract 6 evenly-spaced frames from mp4_path and tile them into a 3x2 contact sheet."""
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    frames: list[Image.Image] = []
    for i in range(6):
        ts = min(max(0.0, duration - 0.1), (duration * i) / 5.0)
        tmp_frame = out_png.with_name(f"_tmp_preview_{i}.png")
        subprocess.run(
            [exe, "-y", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", str(tmp_frame)],
            check=True,
        )
        frames.append(Image.open(tmp_frame).convert("RGB"))
        tmp_frame.unlink(missing_ok=True)

    fw, fh = frames[0].size
    sheet = Image.new("RGB", (fw * 3, fh * 2), (15, 23, 42))
    for idx, img in enumerate(frames):
        r, c = divmod(idx, 3)
        sheet.paste(img, (c * fw, r * fh))
    sheet.save(out_png)
    return out_png


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview a general Manim template as a 6-frame contact sheet.")
    parser.add_argument("--template", required=True, help="Template name (e.g. bar_chart)")
    parser.add_argument("--params", required=True, help="JSON string of template params")
    parser.add_argument("--aspect", choices=["9:16", "16:9"], default="9:16")
    parser.add_argument("--draft", action="store_true", help="Render in fast 480p draft mode")
    parser.add_argument("--out", default=None, help="Output contact sheet PNG path")
    args = parser.parse_args()

    raw_params = json.loads(args.params)
    validated = validate_visual_params(args.template, raw_params)
    if validated is None:
        raise SystemExit(f"Invalid params for template '{args.template}': {raw_params}")

    out_png = Path(args.out) if args.out else Path("workspace") / f"preview_{args.template}.png"
    mp4_path = out_png.with_suffix(".mp4")
    render_manim_scene(
        template=args.template,
        duration=5.0,
        out_path=mp4_path,
        aspect=args.aspect,
        draft=bool(args.draft),
        params=validated,
    )
    build_contact_sheet(mp4_path, out_png, duration=5.0)
    print(f"Saved preview contact sheet to: {out_png}")


if __name__ == "__main__":
    main()
