"""General Manim template: 1-3 overlapping animated sine waves."""

import math
from typing import Any

from manim import (
    Create,
    FunctionGraph,
    Scene,
    ValueTracker,
    VGroup,
    always_redraw,
)

from src.manim_scenes.common import (
    ACCENT_CYAN,
    ACCENT_GOLD,
    ACCENT_PURPLE,
    BASE_STROKE_W,
    fit_safe_stage,
    wait_to_duration,
)


class WaveScene(Scene):
    def __init__(self, params: dict[str, Any], duration: float = 6.0, aspect: str = "9:16", **kwargs):
        self.params = params
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        super().__init__(**kwargs)

    def construct(self) -> None:
        amp = float(self.params["amplitude"])
        freq = float(self.params["frequency"])
        count = int(self.params["count"])
        base_color = str(self.params["color"])
        palette = [base_color, ACCENT_PURPLE, ACCENT_GOLD, ACCENT_CYAN]

        phase = ValueTracker(0.0)
        waves = VGroup()
        for k in range(count):
            col = palette[k % len(palette)]
            w_amp = amp * (1.0 - 0.2 * k)
            w_freq = freq * (1.0 + 0.35 * k)
            graph = FunctionGraph(
                lambda x, a=w_amp, f=w_freq, s=k: a * math.sin(f * x + s * 0.9),
                x_range=[-3.5, 3.5, 0.05],
                color=col,
                stroke_width=BASE_STROKE_W + 1,
            )
            waves.add(graph)

        fit_safe_stage(waves, aspect=self.aspect)
        center = waves.get_center()

        elapsed = 0.0
        t_in = min(1.2, self.target_duration * 0.25)
        self.play(Create(waves), run_time=t_in)
        elapsed += t_in

        self.remove(waves)
        live = always_redraw(
            lambda: fit_safe_stage(
                VGroup(
                    *(
                        FunctionGraph(
                            lambda x, a=amp * (1.0 - 0.2 * k), f=freq * (1.0 + 0.35 * k), s=k: a
                            * math.sin(f * x + phase.get_value() + s * 0.9),
                            x_range=[-3.5, 3.5, 0.08],
                            color=palette[k % len(palette)],
                            stroke_width=BASE_STROKE_W + 1,
                        )
                        for k in range(count)
                    )
                ),
                aspect=self.aspect,
            ).move_to(center)
        )
        self.add(live)

        rem = max(0.0, self.target_duration - elapsed - 0.1)
        if rem > 0.2:
            self.play(phase.animate.set_value(2 * math.pi), run_time=rem)
            elapsed += rem

        wait_to_duration(self, elapsed, self.target_duration)
