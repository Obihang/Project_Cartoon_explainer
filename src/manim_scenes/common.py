"""Shared style constants, aspect configuration, and safe-stage layout helpers for Manim scenes."""

from typing import Any

BG_HEX = "#0F172A"
ATOM_FILL = "#1E293B"
ATOM_OUTLINE = "#F8FAFC"
BOND_COLOR = "#38BDF8"
ACCENT_PURPLE = "#A855F7"
TEXT_COLOR = "#F8FAFC"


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


def fit_safe_stage(mobject: Any, aspect: str = "9:16", pad: float = 0.84) -> Any:
    """Scale and position a Mobject strictly inside the upper 65% of the frame (bottom 30% empty)."""
    frame_w = 9.0 if aspect == "9:16" else 16.0
    frame_h = 16.0 if aspect == "9:16" else 9.0

    safe_w = frame_w * pad
    safe_h = frame_h * 0.56
    # Center of upper 65% (from +0.5*H down to -0.15*H -> center y = +0.175*H)
    center_y = frame_h * 0.175

    if mobject.width > 0 and mobject.height > 0:
        scale_factor = min(safe_w / mobject.width, safe_h / mobject.height)
        mobject.scale(scale_factor)
    mobject.move_to([0.0, center_y, 0.0])
    return mobject
