"""General Manim template: animated multi-series line chart."""

from typing import Any

from manim import (
    Create,
    Dot,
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
    TEXT_COLOR,
    fit_safe_stage,
    scaled_font_size,
    short_label,
    wait_to_duration,
)


class LineChartScene(Scene):
    def __init__(self, params: dict[str, Any], duration: float = 6.0, aspect: str = "9:16", **kwargs):
        self.params = params
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        super().__init__(**kwargs)

    def construct(self) -> None:
        x_labels = self.params["x_labels"]
        series = self.params["series"]
        n = len(x_labels)
        all_vals = [v for s in series for v in s["values"]]
        max_v = max(all_vals) if max(all_vals) > 0 else 1.0

        fs = scaled_font_size(24, self.aspect)
        x_axis = Line([-3.4, -1.6, 0.0], [3.4, -1.6, 0.0], color=ATOM_OUTLINE, stroke_width=BASE_STROKE_W)
        y_axis = Line([-3.4, -1.6, 0.0], [-3.4, 2.2, 0.0], color=ATOM_OUTLINE, stroke_width=BASE_STROKE_W)

        x_txts = VGroup()
        xs = [-3.0 + (6.0 * i / max(1, n - 1)) for i in range(n)]
        for i, xl in enumerate(x_labels):
            t = Text(short_label(xl, max_words=1), font_size=fs, color=TEXT_COLOR).move_to([xs[i], -2.15, 0.0])
            x_txts.add(t)

        colors = [ACCENT_CYAN, ACCENT_GOLD]
        line_groups = VGroup()
        dot_groups = VGroup()
        legend = VGroup()

        for s_idx, s in enumerate(series):
            col = colors[s_idx % len(colors)]
            pts = [[xs[i], -1.6 + (v / max_v) * 3.4, 0.0] for i, v in enumerate(s["values"])]
            segs = VGroup(*(Line(pts[i], pts[i + 1], color=col, stroke_width=BASE_STROKE_W + 1) for i in range(len(pts) - 1)))
            dots = VGroup(*(Dot(p, radius=0.1, color=col) for p in pts))
            line_groups.add(segs)
            dot_groups.add(dots)
            leg = Text(short_label(s["name"], max_words=2), font_size=fs, color=col).move_to([-1.8 + s_idx * 3.4, 2.6, 0.0])
            legend.add(leg)

        stage = VGroup(x_axis, y_axis, x_txts, legend, line_groups, dot_groups)
        fit_safe_stage(stage, aspect=self.aspect)

        elapsed = 0.0
        t_ax = min(0.7, self.target_duration * 0.18)
        self.play(Create(x_axis), Create(y_axis), FadeIn(x_txts), FadeIn(legend), run_time=t_ax)
        elapsed += t_ax

        draw_t = min(1.5, max(0.4, (self.target_duration - elapsed - 0.2) / max(1, len(series))))
        for segs, dots in zip(line_groups, dot_groups):
            if elapsed + draw_t > self.target_duration - 0.1:
                break
            self.play(Create(segs), FadeIn(dots), run_time=draw_t)
            elapsed += draw_t

        wait_to_duration(self, elapsed, self.target_duration)
