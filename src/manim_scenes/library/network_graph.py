"""General Manim template: network graph with animated highlight path."""

import math
from typing import Any

from manim import (
    Circle,
    Create,
    FadeIn,
    Line,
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


class NetworkGraphScene(Scene):
    def __init__(self, params: dict[str, Any], duration: float = 6.0, aspect: str = "9:16", **kwargs):
        self.params = params
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        super().__init__(**kwargs)

    def construct(self) -> None:
        nodes = self.params["nodes"]
        edges = self.params["edges"]
        hl_path = self.params["highlight_path"]
        n = len(nodes)
        fs = scaled_font_size(24, self.aspect)

        radius = 2.6
        positions = [
            [radius * math.cos(2 * math.pi * i / n), radius * math.sin(2 * math.pi * i / n), 0.0]
            for i in range(n)
        ]

        edge_lines = VGroup()
        for u, v in edges:
            edge_lines.add(Line(positions[u], positions[v], color=ACCENT_CYAN, stroke_width=BASE_STROKE_W).set_opacity(0.6))

        node_mobs = VGroup()
        for i, label in enumerate(nodes):
            circ = Circle(radius=0.52, fill_color=NODE_FILL, fill_opacity=1.0, stroke_color=ATOM_OUTLINE, stroke_width=BASE_STROKE_W).move_to(positions[i])
            txt = Text(short_label(label, max_words=2), font_size=fs, color=TEXT_COLOR).move_to(positions[i])
            if txt.width > 0.9:
                txt.scale_to_fit_width(0.9)
            node_mobs.add(VGroup(circ, txt))

        # Edges drawn UNDER nodes
        stage = VGroup(edge_lines, node_mobs)
        fit_safe_stage(stage, aspect=self.aspect)

        elapsed = 0.0
        t_in = min(1.2, self.target_duration * 0.25)
        self.play(Create(edge_lines), FadeIn(node_mobs), run_time=t_in)
        elapsed += t_in

        step_t = min(0.65, max(0.25, (self.target_duration - elapsed - 0.2) / max(1, len(hl_path))))
        for idx in hl_path:
            if elapsed + step_t > self.target_duration - 0.1:
                break
            self.play(node_mobs[idx][0].animate.set_stroke(ACCENT_GOLD, width=BASE_STROKE_W + 2), run_time=step_t)
            elapsed += step_t

        wait_to_duration(self, elapsed, self.target_duration)
