"""General Manim template: concentric orbits around a central body."""

import math
from typing import Any

from manim import (
    Circle,
    Dot,
    FadeIn,
    Scene,
    Text,
    ValueTracker,
    VGroup,
    always_redraw,
)

from src.manim_scenes.common import (
    ACCENT_CYAN,
    ACCENT_GOLD,
    ACCENT_GREEN,
    ACCENT_PURPLE,
    ATOM_OUTLINE,
    BASE_STROKE_W,
    TEXT_COLOR,
    fit_safe_stage,
    scaled_font_size,
    short_label,
    wait_to_duration,
)


class OrbitScene(Scene):
    def __init__(self, params: dict[str, Any], duration: float = 6.0, aspect: str = "9:16", **kwargs):
        self.params = params
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        super().__init__(**kwargs)

    def construct(self) -> None:
        bodies = self.params["bodies"]
        central = short_label(self.params["central_label"], max_words=2)
        fs = scaled_font_size(24, self.aspect)

        max_r = max(b["radius"] for b in bodies)
        scale_r = 3.0 / max(1.0, max_r)
        colors = [ACCENT_CYAN, ACCENT_PURPLE, ACCENT_GREEN, ACCENT_GOLD]

        rings = VGroup()
        for b in bodies:
            rings.add(
                Circle(
                    radius=b["radius"] * scale_r,
                    color=ATOM_OUTLINE,
                    stroke_width=BASE_STROKE_W,
                ).set_opacity(0.4)
            )

        core = Dot([0.0, 0.0, 0.0], radius=0.45, color=ACCENT_GOLD)
        core_lbl = Text(central, font_size=fs, color=TEXT_COLOR).next_to(core, [0.0, -1.0, 0.0], buff=0.15)
        stage = VGroup(rings, core, core_lbl)
        fit_safe_stage(stage, aspect=self.aspect)

        center = core.get_center()
        norm_radii = [r.width / 2.0 for r in rings]

        elapsed = 0.0
        t_in = min(0.9, self.target_duration * 0.2)
        self.play(FadeIn(stage), run_time=t_in)
        elapsed += t_in

        t_tracker = ValueTracker(0.0)
        planets = VGroup()
        for i, b in enumerate(bodies):
            col = colors[i % len(colors)]
            rad = norm_radii[i]
            spd = b["speed"]
            p_dot = always_redraw(
                lambda r=rad, s=spd, c=col, idx=i: Dot(
                    [
                        center[0] + r * math.cos(t_tracker.get_value() * s + idx * 1.2),
                        center[1] + r * math.sin(t_tracker.get_value() * s + idx * 1.2),
                        0.0,
                    ],
                    radius=0.18,
                    color=c,
                )
            )
            planets.add(p_dot)
        self.add(planets)

        rem = max(0.0, self.target_duration - elapsed - 0.1)
        if rem > 0.2:
            self.play(t_tracker.animate.set_value(2 * math.pi), run_time=rem)
            elapsed += rem

        wait_to_duration(self, elapsed, self.target_duration)
