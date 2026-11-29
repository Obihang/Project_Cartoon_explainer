"""Shared style constants, aspect configuration, and safe-stage layout helpers for Manim scenes."""

from typing import Any

BG_HEX = "#0F172A"
NODE_FILL = "#1E293B"
ATOM_FILL = "#1E293B"
ATOM_OUTLINE = "#F8FAFC"
BOND_COLOR = "#38BDF8"
ACCENT_CYAN = "#38BDF8"
ACCENT_PURPLE = "#A855F7"
ACCENT_GOLD = "#FACC15"
ACCENT_GREEN = "#22C55E"
TEXT_COLOR = "#F8FAFC"
MUTED_TEXT = "#94A3B8"
BASE_STROKE_W = 4.5


def configure_manim_aspect(manim_cfg: Any, aspect: str = "9:16", draft: bool = False) -> tuple[int, int]:
    """Configure Manim frame dimensions and pixel resolution for 9:16 or 16:9."""
    manim_cfg.background_color = BG_HEX
    if aspect == "9:16":
        manim_cfg.frame_width = 9.0
        manim_cfg.frame_height = 16.0
        target_w, target_h = (540, 960) if draft else (1080, 1920)
        render_w, render_h = (480, 854) if draft else (1080, 1920)
    else:
        manim_cfg.frame_width = 16.0
        manim_cfg.frame_height = 9.0
        target_w, target_h = (960, 540) if draft else (1920, 1080)
        render_w, render_h = (854, 480) if draft else (1920, 1080)

    manim_cfg.pixel_width = render_w
    manim_cfg.pixel_height = render_h
    manim_cfg.frame_rate = 20 if draft else 30
    return target_w, target_h


def scaled_font_size(base_size: int = 30, aspect: str = "9:16") -> int:
    """Return a Manim Text font_size scaled for the frame and readable at 540x960."""
    factor = 1.0 if aspect == "9:16" else 0.92
    return max(24, int(round(base_size * factor)))


def short_label(text: Any, max_words: int = 3, max_chars: int = 24) -> str:
    """Trim a label to at most max_words words and max_chars characters."""
    words = str(text or "").strip().split()[:max_words]
    joined = " ".join(words)
    return joined[:max_chars].strip()


def fit_safe_stage(mobject: Any, aspect: str = "9:16", pad: float = 0.84) -> Any:
    """Scale and position a Mobject strictly inside the upper 65% of the frame (bottom 30% empty)."""
    frame_w = 9.0 if aspect == "9:16" else 16.0
    frame_h = 16.0 if aspect == "9:16" else 9.0

    safe_w = frame_w * pad
    safe_h = frame_h * 0.56
    # Center of upper 65%: top is +0.5*H, bottom boundary is -0.15*H -> center = +0.175*H
    center_y = frame_h * 0.175

    if mobject.width > 0 and mobject.height > 0:
        scale_factor = min(safe_w / mobject.width, safe_h / mobject.height)
        mobject.scale(scale_factor)
    mobject.move_to([0.0, center_y, 0.0])

    # Assert bounding box is fully inside frame and clear of bottom 30%
    eps = 1e-3
    assert mobject.get_left()[0] >= -frame_w / 2.0 - eps, "Mobject exceeds left frame bound"
    assert mobject.get_right()[0] <= frame_w / 2.0 + eps, "Mobject exceeds right frame bound"
    assert mobject.get_top()[1] <= frame_h / 2.0 + eps, "Mobject exceeds top frame bound"
    assert mobject.get_bottom()[1] >= -frame_h * 0.18 - eps, "Mobject enters bottom 30% reserved area"
    return mobject


def wait_to_duration(scene: Any, elapsed: float, target_duration: float) -> None:
    """Pad scene runtime with self.wait() so total runtime matches target_duration."""
    pad = max(0.0, float(target_duration) - float(elapsed))
    if pad > 1e-3:
        scene.wait(pad)
