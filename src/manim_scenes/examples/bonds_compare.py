"""Manim scene: title-free side-by-side comparison of rigid 3D vs layered bonding."""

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


class BondsCompareScene(Scene):
    """Side-by-side comparison of rigid tetrahedral network vs. stacked hexagonal layers."""

    def __init__(self, duration: float = 6.0, aspect: str = "9:16", show_labels: bool = False, **kwargs):
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        self.show_labels = show_labels
        super().__init__(**kwargs)

    def construct(self) -> None:
        # Left: compact rigid tetrahedral unit
        c0 = np.array([-2.1, 0.0, 0.0])
        offsets = [
            np.array([0.0, 0.95, 0.0]),
            np.array([-0.85, -0.55, 0.0]),
            np.array([0.85, -0.55, 0.0]),
            np.array([0.32, 0.25, 0.0]),
        ]
        left_bonds = VGroup(*(Line(c0, c0 + o, color=BOND_COLOR, stroke_width=5) for o in offsets))
        left_atoms = VGroup(
            Dot(c0, radius=0.18, fill_color=ATOM_FILL, fill_opacity=1.0, stroke_color=ATOM_OUTLINE, stroke_width=3),
            *(
                Dot(c0 + o, radius=0.14, fill_color=ATOM_FILL, fill_opacity=1.0, stroke_color=ATOM_OUTLINE, stroke_width=2.5)
                for o in offsets
            ),
        )
        left_group = VGroup(left_bonds, left_atoms)

        # Right: two stacked hexagonal rings with dashed interlayer links
        right_group = VGroup()
        for y in (0.65, -0.65):
            ring = [
                np.array([2.1 + 0.8 * math.cos(math.radians(60 * k)), y + 0.35 * math.sin(math.radians(60 * k)), 0.0])
                for k in range(6)
            ]
            for k in range(6):
                right_group.add(Line(ring[k], ring[(k + 1) % 6], color=ACCENT_PURPLE, stroke_width=4))
            for p in ring:
                right_group.add(
                    Dot(p, radius=0.11, fill_color=ATOM_FILL, fill_opacity=1.0, stroke_color=ATOM_OUTLINE, stroke_width=2.5)
                )
        for dx in (-0.6, 0.6):
            right_group.add(
                DashedLine(
                    np.array([2.1 + dx, 0.45, 0.0]),
                    np.array([2.1 + dx, -0.45, 0.0]),
                    color=BOND_COLOR,
                    stroke_width=2.5,
                )
            )

        divider = DashedLine([0.0, -1.5, 0.0], [0.0, 1.5, 0.0], color=ATOM_OUTLINE, stroke_width=2).set_opacity(0.35)
        stage = VGroup(left_group, divider, right_group)
        if self.show_labels:
            lbl = Text("3D Network vs Layers", font_size=26, color=TEXT_COLOR)
            lbl.next_to(stage, UP, buff=0.3)
            stage.add(lbl)

        fit_safe_stage(stage, aspect=self.aspect)

        elapsed = 0.0
        t1 = min(1.5, self.target_duration * 0.28)
        self.play(Create(left_group), Create(divider), run_time=t1)
        elapsed += t1

        t2 = min(1.5, self.target_duration * 0.28)
        self.play(FadeIn(right_group), run_time=t2)
        elapsed += t2

        rem = max(0.0, self.target_duration - elapsed)
        if rem > 0.4:
            pulse_t = min(1.5, rem - 0.15)
            self.play(
                left_group.animate.scale(1.06),
                right_group.animate.shift([0.25, 0.0, 0.0]),
                run_time=pulse_t,
            )
            elapsed += pulse_t

        pad = max(0.0, self.target_duration - elapsed)
        if pad > 0:
            self.wait(pad)
