"""General Manim template: circular cycle diagram with animated arrows."""

import math
from typing import Any

from manim import (
    CurvedArrow,
    FadeIn,
    RoundedRectangle,
    Scene,
    Text,
    VGroup,
)

from src.manim_scenes.common import (
    ACCENT_CYAN,
    ACCENT_GOLD,
    ATOM_OUTLINE,
    BASE_STROKE_W,
    NODE_FILL,
    TEXT_COLOR,
    fit_safe_stage,
    scaled_font_size,
    short_label,
    wait_to_duration,
)


class CycleDiagramScene(Scene):
    def __init__(self, params: dict[str, Any], duration: float = 6.0, aspect: str = "9:16", **kwargs):
        self.params = params
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        super().__init__(**kwargs)

    def construct(self) -> None:
        steps = self.params["steps"]
        n = len(steps)
        radius = 2.6 if self.aspect == "9:16" else 2.5
        fs = scaled_font_size(25, self.aspect)

        node_groups = VGroup()
        centers = []
        for i, label in enumerate(steps):
            ang = math.pi / 2.0 - (2.0 * math.pi * i / n)
            pos = [radius * math.cos(ang), radius * math.sin(ang), 0.0]
            centers.append(pos)
            box = RoundedRectangle(
                width=2.3,
                height=0.95,
                corner_radius=0.2,
                fill_color=NODE_FILL,
                fill_opacity=1.0,
                stroke_color=ATOM_OUTLINE,
                stroke_width=BASE_STROKE_W,
            ).move_to(pos)
            txt = Text(short_label(label), font_size=fs, color=TEXT_COLOR).move_to(pos)
            if txt.width > 2.0:
                txt.scale_to_fit_width(2.0)
            node_groups.add(VGroup(box, txt))

        arrows = VGroup()
        for i in range(n):
            a = centers[i]
            b = centers[(i + 1) % n]
            arr = CurvedArrow(a, b, angle=-0.45, color=ACCENT_CYAN, stroke_width=BASE_STROKE_W)
            arr.scale(0.82)
            arrows.add(arr)

        stage = VGroup(arrows, node_groups)
        fit_safe_stage(stage, aspect=self.aspect)

        elapsed = 0.0
        t_in = min(1.0, self.target_duration * 0.22)
        self.play(FadeIn(node_groups), run_time=t_in)
        elapsed += t_in

        step_t = min(0.7, max(0.25, (self.target_duration - elapsed - 0.2) / max(1, n)))
        for i in range(n):
            if elapsed + step_t > self.target_duration - 0.1:
                break
            self.play(
                FadeIn(arrows[i]),
                node_groups[i][0].animate.set_stroke(ACCENT_GOLD, width=BASE_STROKE_W + 1.5),
                run_time=step_t,
            )
            elapsed += step_t

        wait_to_duration(self, elapsed, self.target_duration)
