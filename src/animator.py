"""Pure-Python 2D animated explainer renderer with custom per-scene animation support."""

import ast
import math
import random
import re
import subprocess
import textwrap
import time
from pathlib import Path
from typing import Any, Callable

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(x)))


def _ease_out_cubic(t: float) -> float:
    t = _clamp(t)
    return 1.0 - (1.0 - t) ** 3


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _load_character_sprites(character_dir: Path, target_size: int) -> dict[str, Image.Image]:
    sprites: dict[str, Image.Image] = {}
    for p in character_dir.glob("*.png"):
        img = Image.open(p).convert("RGBA").resize((target_size, target_size), Image.Resampling.LANCZOS)
        sprites[p.stem] = img
    return sprites


def _draw_background(draw: ImageDraw.ImageDraw, width: int, height: int, t_global: float, accent: tuple[int, int, int]) -> None:
    """Draw subtle animated grid & floating accent circles."""
    grid_step = 80
    grid_color = (24, 34, 52)
    offset = int((t_global * 16) % grid_step)
    for x in range(0, width, grid_step):
        draw.line([(x, 0), (x, height)], fill=grid_color, width=1)
    for y in range(offset, height, grid_step):
        draw.line([(0, y), (width, y)], fill=grid_color, width=1)

    for i in range(3):
        cx = int(width * (0.2 + 0.3 * i) + math.sin(t_global * 0.8 + i) * 35)
        cy = int(height * (0.18 + 0.22 * i) + math.cos(t_global * 0.6 + i * 2) * 30)
        r = 65 + i * 18
        orb_color = (max(15, accent[0] // 5), max(23, accent[1] // 5), max(42, accent[2] // 5))
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=orb_color, width=3)


def _draw_arrow(draw: ImageDraw.ImageDraw, p0: tuple[int, int], p1: tuple[int, int], progress: float, color: tuple[int, int, int]) -> None:
    if progress <= 0.05:
        return
    p = _ease_out_cubic(progress)
    ex = int(p0[0] + (p1[0] - p0[0]) * p)
    ey = int(p0[1] + (p1[1] - p0[1]) * p)
    draw.line([p0, (ex, ey)], fill=color, width=6)
    if p > 0.85:
        angle = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        head = 16
        left = (int(ex - head * math.cos(angle - 0.5)), int(ey - head * math.sin(angle - 0.5)))
        right = (int(ex - head * math.cos(angle + 0.5)), int(ey - head * math.sin(angle + 0.5)))
        draw.polygon([(ex, ey), left, right], fill=color)


def _make_fx(draw: ImageDraw.ImageDraw, fonts: dict[str, Any]) -> dict[str, Any]:
    """Build rich visual drawing helpers exposed to LLM-generated scene animations."""

    def atom(cx: float, cy: float, r: float, label: str = "", color: tuple[int, int, int] = (56, 189, 248), color_rgb: tuple[int, int, int] | None = None) -> None:
        if color_rgb is not None:
            color = color_rgb
        ix, iy, ir = int(cx), int(cy), max(4, int(r))
        glow = (min(255, color[0] // 2 + 40), min(255, color[1] // 2 + 40), min(255, color[2] // 2 + 40))
        draw.ellipse([ix - ir - 5, iy - ir - 5, ix + ir + 5, iy + ir + 5], outline=glow, width=3)
        draw.ellipse([ix - ir, iy - ir, ix + ir, iy + ir], fill=color, outline=(248, 250, 252), width=3)
        hr = max(2, ir // 3)
        hx, hy = ix - ir // 3, iy - ir // 3
        draw.ellipse([hx - hr // 2, hy - hr // 2, hx + hr // 2, hy + hr // 2], fill=(255, 255, 255))
        if label:
            font = fonts["small"]
            bbox = draw.textbbox((0, 0), str(label), font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw.text((ix - tw // 2, iy - th // 2 - 2), str(label), font=font, fill=(15, 23, 42))

    def bond(
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: tuple[int, int, int] = (203, 213, 225),
        width: int = 6,
        dashed: bool = False,
        progress: float = 1.0,
        color_rgb: tuple[int, int, int] | None = None,
    ) -> None:
        if color_rgb is not None:
            color = color_rgb
        p = _ease_out_cubic(progress)
        if p <= 0.02:
            return
        ex = x1 + (x2 - x1) * p
        ey = y1 + (y2 - y1) * p
        if not dashed:
            draw.line([(int(x1), int(y1)), (int(ex), int(ey))], fill=color, width=int(width))
            return
        dist = math.hypot(ex - x1, ey - y1)
        steps = max(1, int(dist // 18))
        for i in range(0, steps, 2):
            t0 = i / steps
            t1 = min(1.0, (i + 1) / steps)
            sx0, sy0 = int(x1 + (ex - x1) * t0), int(y1 + (ey - y1) * t0)
            sx1, sy1 = int(x1 + (ex - x1) * t1), int(y1 + (ey - y1) * t1)
            draw.line([(sx0, sy0), (sx1, sy1)], fill=color, width=max(2, int(width) - 2))

    def label(cx: float, cy: float, text: str, color: tuple[int, int, int] = (248, 250, 252), size: str = "body", color_rgb: tuple[int, int, int] | None = None) -> None:
        if color_rgb is not None:
            color = color_rgb
        font = fonts.get(size, fonts["body"])
        bbox = draw.textbbox((0, 0), str(text), font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((int(cx - tw // 2), int(cy - th // 2)), str(text), font=font, fill=color)

    def arrow(x1: float, y1: float, x2: float, y2: float, color: tuple[int, int, int] = (56, 189, 248), progress: float = 1.0, color_rgb: tuple[int, int, int] | None = None) -> None:
        if color_rgb is not None:
            color = color_rgb
        _draw_arrow(draw, (int(x1), int(y1)), (int(x2), int(y2)), progress, color)

    def glow_rect(x0: float, y0: float, x1: float, y1: float, color: tuple[int, int, int] = (56, 189, 248), fill_rgb: tuple[int, int, int] = (30, 41, 59), color_rgb: tuple[int, int, int] | None = None) -> None:
        if color_rgb is not None:
            color = color_rgb
        ix0, ix1 = min(int(x0), int(x1)), max(int(x0), int(x1))
        iy0, iy1 = min(int(y0), int(y1)), max(int(y0), int(y1))
        draw.rounded_rectangle([ix0, iy0, ix1, iy1], radius=20, fill=fill_rgb, outline=color, width=4)

    def ring(cx: float, cy: float, r: float, sides: int = 6, rotation: float = 0.0, color: tuple[int, int, int] = (56, 189, 248), width: int = 5, color_rgb: tuple[int, int, int] | None = None) -> None:
        if color_rgb is not None:
            color = color_rgb
        pts = []
        for i in range(max(3, int(sides))):
            ang = rotation + (2.0 * math.pi * i) / max(3, int(sides))
            pts.append((int(cx + r * math.cos(ang)), int(cy + r * math.sin(ang))))
        draw.polygon(pts, outline=color, width=int(width))

    def wave(x0: float, y0: float, x1: float, amp: float = 20.0, freq: float = 0.03, phase: float = 0.0, color: tuple[int, int, int] = (56, 189, 248), width: int = 5, color_rgb: tuple[int, int, int] | None = None) -> None:
        if color_rgb is not None:
            color = color_rgb
        pts = []
        steps = 40
        for i in range(steps + 1):
            px = x0 + (x1 - x0) * (i / steps)
            py = y0 + amp * math.sin(px * freq + phase)
            pts.append((int(px), int(py)))
        draw.line(pts, fill=color, width=int(width))

    return {
        "ease": _ease_out_cubic,
        "clamp": _clamp,
        "atom": atom,
        "bond": bond,
        "ring": ring,
        "wave": wave,
        "label": label,
        "arrow": arrow,
        "glow_rect": glow_rect,
    }


SAFE_BUILTINS = {
    "range": range,
    "len": len,
    "min": min,
    "max": max,
    "abs": abs,
    "int": int,
    "float": float,
    "round": round,
    "sum": sum,
    "enumerate": enumerate,
    "zip": zip,
    "list": list,
    "tuple": tuple,
    "dict": dict,
    "sorted": sorted,
    "pow": pow,
    "divmod": divmod,
    "bool": bool,
    "str": str,
    "reversed": reversed,
    "any": any,
    "all": all,
    "isinstance": isinstance,
    "set": set,
    "map": map,
    "filter": filter,
}

FORBIDDEN_CALLS = {
    "open",
    "exec",
    "eval",
    "compile",
    "getattr",
    "setattr",
    "globals",
    "locals",
    "input",
    "__import__",
}


def _validate_draw_code_ast(draw_code: str) -> str | None:
    """Validate LLM-generated draw_code with AST; return rejection reason or None if safe."""
    try:
        tree = ast.parse(draw_code, mode="exec")
    except SyntaxError as exc:
        return f"syntax error: {exc}"

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return "imports are not allowed in draw_code"
        if isinstance(node, ast.While):
            return "while loops are not allowed in draw_code"
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            return f"dunder name '{node.id}' is not allowed"
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return f"dunder attribute '{node.attr}' is not allowed"
        if isinstance(node, ast.FunctionDef) and node.name.startswith("__"):
            return f"dunder function '{node.name}' is not allowed"
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                return f"call to '{node.func.id}' is not allowed"
            if isinstance(node.func, ast.Attribute) and node.func.attr in FORBIDDEN_CALLS:
                return f"call to '{node.func.attr}' is not allowed"
    return None


def _compile_scene_drawer(
    draw_code: str,
    width: int,
    height: int,
    fonts: dict[str, Any],
    scene_dur: float = 5.0,
) -> Callable | None:
    """Compile and smoke-test LLM-generated draw_scene() code; return None on any error."""
    if not draw_code or "def draw_scene" not in draw_code:
        return None
    reason = _validate_draw_code_ast(draw_code)
    if reason is not None:
        print(f"Custom draw_code rejected ({reason}); using fallback diagram.")
        return None
    try:
        ns: dict[str, Any] = {"math": math, "__builtins__": SAFE_BUILTINS}
        exec(compile(draw_code, "<scene_draw>", "exec"), ns)
        fn = ns.get("draw_scene")
        if not callable(fn):
            return None
        test_img = Image.new("RGB", (width, height), (15, 23, 42))
        test_draw = ImageDraw.Draw(test_img)
        fx = _make_fx(test_draw, fonts)
        dur = max(0.5, float(scene_dur))
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            t0 = time.perf_counter()
            fn(test_draw, dur * frac, dur, width, height, fx)
            elapsed = time.perf_counter() - t0
            if elapsed > 0.75:
                print(f"Custom draw_code rejected (frame at t={dur * frac:.2f}s took {elapsed:.2f}s > 0.75s); using fallback diagram.")
                return None
        return fn
    except Exception as exc:
        print(f"Custom draw_code failed smoke-test ({exc}); using fallback diagram.")
        return None


def _draw_wrapped_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    box: tuple[int, int, int, int],
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int],
    max_chars: int = 20,
) -> None:
    lines = textwrap.wrap(text, width=max_chars)[:3]
    x0, y0, x1, y1 = box
    cx = (x0 + x1) // 2
    cy = (y0 + y1) // 2
    line_h = int(getattr(font, "size", 28) * 1.25)
    start_y = cy - (len(lines) * line_h) // 2
    for idx, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        draw.text((cx - tw // 2, start_y + idx * line_h), line, font=font, fill=fill)


def _render_fallback_visuals(
    draw: ImageDraw.ImageDraw,
    scene: dict[str, Any],
    t_scene: float,
    scene_dur: float,
    width: int,
    height: int,
    fonts: dict[str, Any],
) -> None:
    """Fallback diagram renderer if custom draw_code is absent or errors."""
    accent = _hex_to_rgb(scene["accent_color"])
    card_bg = (30, 41, 59)
    text_white = (248, 250, 252)
    is_vertical = height > width

    area_top = int(height * 0.16)
    area_bottom = int(height * (0.56 if is_vertical else 0.72))
    area_left = int(width * 0.08)
    area_right = int(width * (0.92 if is_vertical else 0.68))

    items = scene["items"]
    n = len(items)
    box_h = min(105, (area_bottom - area_top - (n - 1) * 38) // max(1, n))
    total_h = n * box_h + (n - 1) * 38
    start_y = (area_top + area_bottom - total_h) // 2
    for idx, item in enumerate(items):
        p = _ease_out_cubic((t_scene - idx * (scene_dur / max(n + 1, 2))) / 0.55)
        y0 = start_y + idx * (box_h + 38)
        if p > 0.02:
            x0 = int(area_left + (1 - p) * 60)
            box = (x0, y0, area_right, y0 + box_h)
            draw.rounded_rectangle(box, radius=20, fill=card_bg, outline=accent, width=4)
            _draw_wrapped_text(draw, item, box, fonts["body"], text_white, 22)
        if idx < n - 1:
            cx = (area_left + area_right) // 2
            arrow_p = (t_scene - (idx + 0.5) * (scene_dur / max(n + 1, 2))) / 0.4
            _draw_arrow(draw, (cx, y0 + box_h + 4), (cx, y0 + box_h + 34), arrow_p, accent)


def _draw_speech_bubble(
    draw: ImageDraw.ImageDraw,
    text: str,
    char_x: int,
    char_y: int,
    char_size: int,
    char_position: str,
    width: int,
    font: ImageFont.ImageFont,
    accent: tuple[int, int, int],
) -> None:
    """Draw a clean cartoon speech bubble pointing toward the character's mouth."""
    if not text.strip():
        return
    lines = textwrap.wrap(text.strip(), width=20)[:2]
    if char_position == "bottom_right":
        bx1 = max(260, char_x - 16)
        bx0 = max(40, bx1 - 470)
        tail_tip = (char_x + int(char_size * 0.25), char_y + int(char_size * 0.44))
        tail_a = (bx1 - 12, char_y + int(char_size * 0.24))
        tail_b = (bx1 - 12, char_y + int(char_size * 0.34))
    else:
        bx0 = min(width - 260, char_x + char_size + 16)
        bx1 = min(width - 40, bx0 + 470)
        tail_tip = (char_x + int(char_size * 0.75), char_y + int(char_size * 0.44))
        tail_a = (bx0 + 12, char_y + int(char_size * 0.24))
        tail_b = (bx0 + 12, char_y + int(char_size * 0.34))

    by0 = char_y + int(char_size * 0.08)
    by1 = by0 + 150
    bubble_fill = (248, 250, 252)
    outline = (22, 28, 45)

    draw.polygon([tail_a, tail_b, tail_tip], fill=bubble_fill, outline=outline)
    draw.rounded_rectangle([bx0, by0, bx1, by1], radius=28, fill=bubble_fill, outline=accent, width=5)

    cx = (bx0 + bx1) // 2
    cy = (by0 + by1) // 2
    line_h = int(getattr(font, "size", 28) * 1.25)
    start_y = cy - (len(lines) * line_h) // 2
    for idx, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        draw.text((cx - tw // 2, start_y + idx * line_h), line, font=font, fill=outline)


def _active_speech_chunk(words: list[dict] | None, t: float, fallback_text: str) -> str:
    """Return the active 4-word spoken phrase at timestamp t for the speech bubble."""
    if not words:
        return " ".join(fallback_text.split()[:5])
    for i in range(0, len(words), 4):
        chunk = words[i : i + 4]
        if chunk[0]["start"] - 0.1 <= t <= chunk[-1]["end"] + 0.25:
            return " ".join(w["word"] for w in chunk)
    return ""


def render_scene_keyframe(
    scene: dict[str, Any],
    dur: float,
    output_png: Path,
    aspect_ratio: str = "9:16",
    bg_hex: str = "#0F172A",
) -> Path:
    """Render a clean preliminary keyframe PNG for a single scene (for Google Flow reference)."""
    width, height = (1080, 1920) if aspect_ratio == "9:16" else (1920, 1080)
    bg_rgb = _hex_to_rgb(bg_hex)
    fonts = {
        "title": _load_font(48 if width == 1080 else 56, bold=True),
        "body": _load_font(34 if width == 1080 else 38, bold=True),
        "small": _load_font(24 if width == 1080 else 28, bold=True),
    }
    frame = Image.new("RGB", (width, height), bg_rgb)
    draw = ImageDraw.Draw(frame)
    accent = _hex_to_rgb(scene.get("accent_color", "#38BDF8"))
    t_mid = dur * 0.85
    _draw_background(draw, width, height, t_mid, accent)

    custom_fn = _compile_scene_drawer(scene.get("draw_code", ""), width, height, fonts, scene_dur=dur)
    if custom_fn is not None:
        try:
            fx = _make_fx(draw, fonts)
            fx["label"] = lambda *args, **kwargs: None
            custom_fn(draw, t_mid, dur, width, height, fx)
        except Exception:
            _render_fallback_visuals(draw, scene, t_mid, dur, width, height, fonts)
    else:
        _render_fallback_visuals(draw, scene, t_mid, dur, width, height, fonts)

    output_png.parent.mkdir(parents=True, exist_ok=True)
    frame.save(output_png)
    return output_png


def _open_clip_stream(
    ffmpeg_exe: str,
    clip_path: Path,
    width: int,
    height: int,
    fps: int,
    duration: float,
    trim_start_sec: float = 0.0,
) -> subprocess.Popen:
    """Stream looped, crop-to-fill RGB24 frames from a Google Flow / custom video clip."""
    vf = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps}"
    cmd = [
        ffmpeg_exe,
        "-stream_loop",
        "-1",
        "-i",
        str(clip_path),
    ]
    if trim_start_sec > 0.0:
        cmd.extend(["-ss", f"{trim_start_sec:.3f}"])
    cmd.extend([
        "-t",
        f"{duration + 0.5:.2f}",
        "-vf",
        vf,
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ])
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def _close_clip_stream(proc: subprocess.Popen | None) -> None:
    """Safely close a video clip FFmpeg stream without deadlocking on its stdout pipe."""
    if proc is None:
        return
    try:
        if proc.stdout is not None:
            proc.stdout.close()
    except Exception:
        pass
    try:
        proc.terminate()
        proc.wait(timeout=2)
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=2)
        except Exception:
            pass


def _add_sprite_outline(sprite: Image.Image, radius: int = 3) -> Image.Image:
    """Add a thin white outline around an RGBA character sprite."""
    alpha = sprite.getchannel("A")
    dilated = alpha.filter(ImageFilter.MaxFilter(radius * 2 + 1))
    outline_img = Image.new("RGBA", sprite.size, (255, 255, 255, 0))
    outline_img.putalpha(dilated)
    outline_img.alpha_composite(sprite)
    return outline_img


def _build_blink_times(scene_idx: int, scene_dur: float, blink_interval: float, randomized: bool) -> list[float]:
    """Build blink start times (in scene-relative seconds) for a scene."""
    rng = random.Random(scene_idx + 1)
    times: list[float] = []
    t_cur = 0.8 if randomized else blink_interval
    while t_cur < scene_dur:
        times.append(t_cur)
        jitter = rng.uniform(-1.0, 1.0) if randomized else 0.0
        t_cur += max(1.2, blink_interval + jitter)
    return times


def _active_word_clean(words: list[dict] | None, t: float) -> str:
    """Return the normalized active spoken word at timestamp t, or empty string."""
    if not words:
        return ""
    for w in words:
        if w["start"] - 0.05 <= t <= w["end"] + 0.05:
            return re.sub(r"[^a-zA-Z0-9'-]+", "", w["word"]).lower()
    return ""


def render_animated_video(
    plan: dict[str, Any],
    scene_timings: list[tuple[float, float]],
    viseme_timeline: list[str],
    output_video: Path,
    character_dir: Path,
    aspect_ratio: str = "9:16",
    fps: int = 30,
    bg_hex: str = "#0F172A",
    char_scale_ratio: float = 0.36,
    char_position: str = "bottom_right",
    blink_interval: float = 3.5,
    character_enabled: bool = True,
    words: list[dict] | None = None,
    scene_clip_paths: list[Path | None] | None = None,
    speech_bubble_enabled: bool = False,
    resolution: tuple[int, int] | None = None,
    flow_trim_start_sec: float = 0.0,
    flow_crossfade_sec: float = 0.0,
    char_pop_in: bool = True,
    char_breathing: bool = True,
    char_random_blink: bool = True,
    char_emphasis_bounce: bool = True,
    char_outline: bool = True,
) -> Path:
    """Render all scenes + lip-synced cartoon character directly into an MP4 via FFmpeg."""
    width, height = resolution if resolution else ((1080, 1920) if aspect_ratio == "9:16" else (1920, 1080))
    total_duration = scene_timings[-1][1] if scene_timings else 5.0
    total_frames = max(1, int(round(total_duration * fps)))

    bg_rgb = _hex_to_rgb(bg_hex)
    scale = width / (1080.0 if aspect_ratio == "9:16" else 1920.0)
    fonts = {
        "title": _load_font(max(14, int((48 if aspect_ratio == "9:16" else 56) * scale)), bold=True),
        "body": _load_font(max(12, int((34 if aspect_ratio == "9:16" else 38) * scale)), bold=True),
        "small": _load_font(max(10, int((24 if aspect_ratio == "9:16" else 28) * scale)), bold=True),
    }

    scenes = plan["scenes"]
    compiled_drawers = [
        _compile_scene_drawer(
            s.get("draw_code", ""),
            width,
            height,
            fonts,
            scene_dur=max(0.5, scene_timings[i][1] - scene_timings[i][0]) if i < len(scene_timings) else 5.0,
        )
        for i, s in enumerate(scenes)
    ]
    scene_failed = [fn is None for fn in compiled_drawers]

    char_size = int(height * char_scale_ratio)
    sprites = _load_character_sprites(character_dir, char_size) if character_enabled else {}

    output_video.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_exe,
        "-y",
        "-loglevel",
        "error",
        "-nostats",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{width}x{height}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(fps),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        str(output_video),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    solid_bg = Image.new("RGB", (width, height), bg_rgb)
    frame_byte_size = width * height * 3
    clip_proc: subprocess.Popen | None = None
    current_clip_idx = -1
    prev_scene_last_frame: Image.Image | None = None
    last_stage_frame: Image.Image | None = None
    scene_blink_times = [
        _build_blink_times(
            i,
            max(0.5, scene_timings[i][1] - scene_timings[i][0]) if i < len(scene_timings) else 5.0,
            blink_interval,
            char_random_blink,
        )
        for i in range(len(scenes))
    ]

    try:
        for f_idx in range(total_frames):
            t = f_idx / float(fps)

            active_idx = len(scenes) - 1
            for i, (s_start, s_end) in enumerate(scene_timings):
                if t <= s_end or i == len(scene_timings) - 1:
                    active_idx = i
                    break
            scene = scenes[active_idx]
            s_start, s_end = scene_timings[active_idx]
            t_scene = max(0.0, t - s_start)
            scene_dur = max(0.5, s_end - s_start)

            if active_idx != current_clip_idx:
                _close_clip_stream(clip_proc)
                clip_proc = None
                if current_clip_idx >= 0 and last_stage_frame is not None:
                    prev_scene_last_frame = last_stage_frame.copy()
                current_clip_idx = active_idx
                print(f"      Rendering scene {active_idx + 1}/{len(scenes)}...")
                clip_path = (
                    scene_clip_paths[active_idx]
                    if scene_clip_paths and active_idx < len(scene_clip_paths)
                    else None
                )
                if clip_path and clip_path.exists():
                    clip_proc = _open_clip_stream(
                        ffmpeg_exe,
                        clip_path,
                        width,
                        height,
                        fps,
                        scene_dur,
                        trim_start_sec=flow_trim_start_sec,
                    )

            accent = _hex_to_rgb(scene["accent_color"])
            used_clip = False
            if clip_proc is not None and clip_proc.stdout is not None:
                raw_bg = clip_proc.stdout.read(frame_byte_size)
                if len(raw_bg) == frame_byte_size:
                    frame = Image.frombytes("RGB", (width, height), raw_bg)
                    draw = ImageDraw.Draw(frame)
                    used_clip = True
                else:
                    _close_clip_stream(clip_proc)
                    clip_proc = None

            if not used_clip:
                frame = solid_bg.copy()
                draw = ImageDraw.Draw(frame)
                _draw_background(draw, width, height, t, accent)

                custom_fn = compiled_drawers[active_idx]
                if not scene_failed[active_idx] and custom_fn is not None:
                    try:
                        fx = _make_fx(draw, fonts)
                        custom_fn(draw, t_scene, scene_dur, width, height, fx)
                    except Exception as exc:
                        print(f"      Scene {active_idx + 1} draw_scene failed at t={t_scene:.2f}s ({exc}); using fallback diagram.")
                        print(f"      Note: scene {active_idx + 1} switched to fallback mid-scene.")
                        scene_failed[active_idx] = True
                        _render_fallback_visuals(draw, scene, t_scene, scene_dur, width, height, fonts)
                else:
                    _render_fallback_visuals(draw, scene, t_scene, scene_dur, width, height, fonts)

            if (
                flow_crossfade_sec > 0.0
                and active_idx > 0
                and t_scene < flow_crossfade_sec
                and prev_scene_last_frame is not None
            ):
                frame = Image.blend(prev_scene_last_frame, frame, _clamp(t_scene / flow_crossfade_sec))
                draw = ImageDraw.Draw(frame)

            last_stage_frame = frame

            if character_enabled and sprites:
                emotion = scene.get("emotion", "explaining")
                mouth_code = viseme_timeline[min(f_idx, len(viseme_timeline) - 1)]
                mouth = sprites.get(f"mouth_{mouth_code}") or sprites.get("mouth_X")
                is_blinking = any(bt <= t_scene < bt + 0.14 for bt in scene_blink_times[active_idx])

                if "body" in sprites:
                    emotion_map = {
                        "explaining": "neutral",
                        "excited": "happy",
                        "thinking": "thinking",
                        "pointing": "surprised",
                        "confused": "sad",
                    }
                    pack_emotion = emotion_map.get(emotion, "neutral")
                    eye_state = "blink" if is_blinking else "open"
                    eyes = (
                        sprites.get(f"eyes_{pack_emotion}_{eye_state}")
                        or sprites.get(f"eyes_neutral_{eye_state}")
                    )
                    body = sprites["body"]
                else:
                    body = sprites.get(f"body_{emotion}") or sprites.get("body_explaining")
                    eyes = sprites.get("eyes_blink") if is_blinking else None

                if body is not None:
                    bob_y = int(math.sin(t * 3.2) * 6)
                    cx = width - char_size - 24 if char_position == "bottom_right" else 24
                    cy = height - char_size + bob_y

                    if speech_bubble_enabled:
                        speech_text = _active_speech_chunk(words, t, scene.get("narration", ""))
                        _draw_speech_bubble(draw, speech_text, cx, cy, char_size, char_position, width, fonts["small"], accent)

                    char_canvas = Image.new("RGBA", (char_size, char_size), (0, 0, 0, 0))
                    char_canvas.alpha_composite(body, (0, 0))
                    if eyes is not None:
                        char_canvas.alpha_composite(eyes, (0, 0))
                    if mouth is not None:
                        char_canvas.alpha_composite(mouth, (0, 0))

                    if char_outline:
                        char_canvas = _add_sprite_outline(char_canvas, radius=max(2, int(3 * scale)))

                    sx, sy, angle = 1.0, 1.0, 0.0
                    if char_pop_in and t_scene < 0.35:
                        if t_scene < 0.22:
                            pop = 0.85 + (1.06 - 0.85) * _ease_out_cubic(t_scene / 0.22)
                        else:
                            pop = 1.06 - (1.06 - 1.0) * _ease_out_cubic((t_scene - 0.22) / 0.13)
                        sx *= pop
                        sy *= pop

                    if char_breathing:
                        breath = 1.0 + 0.015 * math.sin(t * 2.4)
                        sx *= breath
                        sy *= breath
                        angle = 1.5 * math.sin(t * 1.6)

                    if char_emphasis_bounce:
                        emphasis_set = {str(w).lower() for w in (scene.get("emphasis_words") or [])}
                        active_w = _active_word_clean(words, t)
                        if active_w and active_w in emphasis_set:
                            squash = 0.07 * math.sin(t * 18.0)
                            sy *= 1.0 + squash
                            sx *= 1.0 - squash * 0.6

                    if abs(sx - 1.0) > 1e-3 or abs(sy - 1.0) > 1e-3:
                        nw = max(1, int(round(char_size * sx)))
                        nh = max(1, int(round(char_size * sy)))
                        char_canvas = char_canvas.resize((nw, nh), Image.Resampling.BILINEAR)
                    if abs(angle) > 1e-2:
                        char_canvas = char_canvas.rotate(angle, resample=Image.Resampling.BILINEAR, expand=True)

                    paste_x = cx + (char_size - char_canvas.width) // 2
                    paste_y = cy + (char_size - char_canvas.height) // 2

                    frame_rgba = frame.convert("RGBA")
                    frame_rgba.alpha_composite(char_canvas, (paste_x, paste_y))
                    frame = frame_rgba.convert("RGB")

            proc.stdin.write(frame.tobytes())
    finally:
        _close_clip_stream(clip_proc)
        if proc.stdin is not None:
            proc.stdin.close()
        stderr_text = ""
        if proc.stderr is not None:
            stderr_text = proc.stderr.read().decode("utf-8", errors="replace")
        ret = proc.wait()
        if ret != 0:
            tail = "\n".join(stderr_text.splitlines()[-30:])
            raise RuntimeError(f"FFmpeg video encoding failed with exit code {ret}:\n{tail}")
    return output_video
