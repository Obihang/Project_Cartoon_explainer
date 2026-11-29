"""General Manim template: animated vertical bar chart with highlight."""

from typing import Any

from manim import (
    Create,
    FadeIn,
    GrowFromEdge,
    Line,
    Rectangle,
    Scene,
    Text,
    DOWN,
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


class BarChartScene(Scene):
    def __init__(self, params: dict[str, Any], duration: float = 6.0, aspect: str = "9:16", **kwargs):
        self.params = params
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        super().__init__(**kwargs)

    def construct(self) -> None:
        labels = self.params["labels"]
        values = self.params["values"]
        unit = self.params["unit"]
        hl_idx = self.params["highlight_index"]
        n = len(labels)
        max_v = max(values)

        fs = scaled_font_size(24, self.aspect)
        max_h = 3.6
        spacing = 6.8 / max(1, n)
        bar_w = min(1.15, spacing * 0.62)

        baseline = Line([-3.6, -1.8, 0.0], [3.6, -1.8, 0.0], color=ATOM_OUTLINE, stroke_width=BASE_STROKE_W)
        bars = VGroup()
        lbl_group = VGroup()
        val_group = VGroup()

        for i, (lbl, val) in enumerate(zip(labels, values)):
            x = (i - (n - 1) / 2.0) * spacing
            h = max(0.25, (val / max_v) * max_h)
            col = ACCENT_GOLD if i == hl_idx else ACCENT_CYAN
            rect = Rectangle(
                width=bar_w,
                height=h,
                fill_color=col,
                fill_opacity=0.9,
                stroke_color=ATOM_OUTLINE,
                stroke_width=BASE_STROKE_W,
            ).move_to([x, -1.8 + h / 2.0, 0.0])
            bars.add(rect)

            l_txt = Text(short_label(lbl, max_words=2), font_size=fs, color=TEXT_COLOR).move_to([x, -2.35, 0.0])
            if l_txt.width > spacing * 0.9:
                l_txt.scale_to_fit_width(spacing * 0.9)
            lbl_group.add(l_txt)

            v_str = f"{int(val) if val == int(val) else round(val, 1)}{unit}"
            v_txt = Text(v_str, font_size=fs, color=col).move_to([x, -1.8 + h + 0.35, 0.0])
            val_group.add(v_txt)

        stage = VGroup(baseline, bars, lbl_group, val_group)
        fit_safe_stage(stage, aspect=self.aspect)

        elapsed = 0.0
        t_axis = min(0.7, self.target_duration * 0.15)
        self.play(Create(baseline), FadeIn(lbl_group), run_time=t_axis)
        elapsed += t_axis

        t_bars = min(1.8, max(0.5, self.target_duration * 0.45))
        self.play(*(GrowFromEdge(b, DOWN) for b in bars), run_time=t_bars)
        elapsed += t_bars

        t_vals = min(0.7, max(0.25, self.target_duration - elapsed - 0.1))
        if t_vals > 0.2:
            self.play(FadeIn(val_group), run_time=t_vals)
            elapsed += t_vals

        wait_to_duration(self, elapsed, self.target_duration)
