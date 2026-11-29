"""General Manim template: directed flow diagram with sequential node highlights."""

import math
from typing import Any

from manim import (
    Arrow,
    Create,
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


class FlowDiagramScene(Scene):
    def __init__(self, params: dict[str, Any], duration: float = 6.0, aspect: str = "9:16", **kwargs):
        self.params = params
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        super().__init__(**kwargs)

    def construct(self) -> None:
        nodes = self.params["nodes"]
        edges = self.params["edges"]
        hl_order = self.params["highlight_order"]
        n = len(nodes)
        fs = scaled_font_size(26, self.aspect)

        cols = 2 if (self.aspect == "9:16" and n > 3) else min(3, n)
        rows = math.ceil(n / cols)
        dx = 3.6 if self.aspect == "9:16" else 4.2
        dy = 2.2

        positions = []
        for idx in range(n):
            r, c = divmod(idx, cols)
            x = (c - (cols - 1) / 2.0) * dx
            y = ((rows - 1) / 2.0 - r) * dy
            positions.append([x, y, 0.0])

        node_boxes = VGroup()
        for idx, label in enumerate(nodes):
            box = RoundedRectangle(
                width=2.8,
                height=1.15,
                corner_radius=0.22,
                fill_color=NODE_FILL,
                fill_opacity=1.0,
                stroke_color=ATOM_OUTLINE,
                stroke_width=BASE_STROKE_W,
            ).move_to(positions[idx])
            txt = Text(short_label(label), font_size=fs, color=TEXT_COLOR).move_to(box.get_center())
            if txt.width > 2.4:
                txt.scale_to_fit_width(2.4)
            node_boxes.add(VGroup(box, txt))

        edge_arrows = VGroup()
        for u, v in edges:
            arr = Arrow(
                positions[u],
                positions[v],
                buff=0.8,
                color=ACCENT_CYAN,
                stroke_width=BASE_STROKE_W,
                max_tip_length_to_length_ratio=0.18,
            )
            edge_arrows.add(arr)

        stage = VGroup(edge_arrows, node_boxes)
        fit_safe_stage(stage, aspect=self.aspect)

        elapsed = 0.0
        t_in = min(1.2, self.target_duration * 0.25)
        self.play(FadeIn(node_boxes), Create(edge_arrows), run_time=t_in)
        elapsed += t_in

        step_t = min(0.65, max(0.25, (self.target_duration - elapsed - 0.2) / max(1, len(hl_order))))
        for idx in hl_order:
            if elapsed + step_t > self.target_duration - 0.1:
                break
            box = node_boxes[idx][0]
            self.play(box.animate.set_stroke(ACCENT_GOLD, width=BASE_STROKE_W + 2), run_time=step_t)
            elapsed += step_t

        wait_to_duration(self, elapsed, self.target_duration)
