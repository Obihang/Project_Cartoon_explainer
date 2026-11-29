"""Manim scene: 3 stacked hexagonal graphite sheets sliding past each other."""

import math
import numpy as np
from manim import (
    Create,
    DashedLine,
    Dot,
    FadeIn,
    Line,
    Scene,
    Text,
    UP,
    VGroup,
)

from src.manim_scenes.common import (
    ACCENT_PURPLE,
    ATOM_FILL,
    ATOM_OUTLINE,
    BOND_COLOR,
    TEXT_COLOR,
    fit_safe_stage,
)


def _hex_sheet(y_offset: float, x_shift: float = 0.0) -> tuple[VGroup, list[np.ndarray]]:
    """Build a 2x2 hexagonal graphene sheet projected in perspective."""
    pts: list[np.ndarray] = []
    bonds = VGroup()
    r = 0.65
    centers = [(-0.95, 0.0), (0.95, 0.0), (0.0, 0.95)]
    seen: list[np.ndarray] = []

    def add_pt(p: np.ndarray) -> np.ndarray:
        for q in seen:
            if np.linalg.norm(p - q) < 0.08:
                return q
        seen.append(p)
        return p

    for cx, cz in centers:
        ring = []
        for k in range(6):
            ang = math.radians(60 * k)
            px = cx + r * math.cos(ang) + x_shift
            pz = cz + r * math.sin(ang)
            py = y_offset + 0.25 * pz
            ring.append(add_pt(np.array([px + 0.25 * pz, py, 0.0])))
        for k in range(6):
            bonds.add(Line(ring[k], ring[(k + 1) % 6], color=BOND_COLOR, stroke_width=4))

    dots = VGroup(
        *(
            Dot(p, radius=0.11, fill_color=ATOM_FILL, fill_opacity=1.0, stroke_color=ATOM_OUTLINE, stroke_width=2.5)
            for p in seen
        )
    )
    pts.extend(seen)
    return VGroup(bonds, dots), pts


class GraphiteLayersScene(Scene):
    """3 stacked hexagonal sheets with solid in-plane bonds and dashed interlayer links."""

    def __init__(self, duration: float = 6.0, aspect: str = "9:16", show_labels: bool = False, **kwargs):
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        self.show_labels = show_labels
        super().__init__(**kwargs)

    def construct(self) -> None:
        sheet_top, pts_top = _hex_sheet(y_offset=1.6)
        sheet_mid, pts_mid = _hex_sheet(y_offset=0.0)
        sheet_bot, pts_bot = _hex_sheet(y_offset=-1.6)

        weak_links = VGroup()
        for a, b in zip(pts_top[::3], pts_mid[::3]):
            weak_links.add(DashedLine(a, b, color=ACCENT_PURPLE, stroke_width=2.5, dash_length=0.14))
        for a, b in zip(pts_mid[::3], pts_bot[::3]):
            weak_links.add(DashedLine(a, b, color=ACCENT_PURPLE, stroke_width=2.5, dash_length=0.14))

        all_group = VGroup(sheet_bot, sheet_mid, sheet_top, weak_links)
        if self.show_labels:
            lbl = Text("Graphite: sliding layers", font_size=28, color=TEXT_COLOR)
            lbl.next_to(all_group, UP, buff=0.3)
            all_group.add(lbl)

        fit_safe_stage(all_group, aspect=self.aspect)

        elapsed = 0.0
        t1 = min(1.5, self.target_duration * 0.28)
        self.play(FadeIn(sheet_bot), FadeIn(sheet_mid), FadeIn(sheet_top), run_time=t1)
        elapsed += t1

        t2 = min(1.0, self.target_duration * 0.18)
        self.play(Create(weak_links), run_time=t2)
        elapsed += t2

        rem = max(0.0, self.target_duration - elapsed)
        if rem > 0.6:
            slide_t = min(1.8, (rem - 0.15) * 0.5)
            self.play(
                sheet_top.animate.shift([0.65, 0.0, 0.0]),
                sheet_bot.animate.shift([-0.65, 0.0, 0.0]),
                weak_links.animate.set_opacity(0.3),
                run_time=slide_t,
            )
            elapsed += slide_t

        pad = max(0.0, self.target_duration - elapsed)
        if pad > 0:
            self.wait(pad)
