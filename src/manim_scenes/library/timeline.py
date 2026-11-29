"""General Manim template: horizontal timeline with moving highlight marker."""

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


class TimelineScene(Scene):
    def __init__(self, params: dict[str, Any], duration: float = 6.0, aspect: str = "9:16", **kwargs):
        self.params = params
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        super().__init__(**kwargs)

    def construct(self) -> None:
        events = self.params["events"]
        n = len(events)
        fs = scaled_font_size(24, self.aspect)

        xs = [-3.2 + (6.4 * i / max(1, n - 1)) for i in range(n)]
        track = Line([-3.6, 0.0, 0.0], [3.6, 0.0, 0.0], color=ACCENT_CYAN, stroke_width=BASE_STROKE_W)
        nodes = VGroup()
        labels = VGroup()

        for i, ev in enumerate(events):
            p = [xs[i], 0.0, 0.0]
            nodes.add(Dot(p, radius=0.14, color=ATOM_OUTLINE))
            dy = 0.85 if i % 2 == 0 else -0.85
            yr = Text(short_label(ev["year"], max_words=2), font_size=fs, color=ACCENT_GOLD).move_to([xs[i], dy, 0.0])
            lbl = Text(short_label(ev["label"], max_words=3), font_size=fs, color=TEXT_COLOR).move_to([xs[i], dy + (0.48 if dy > 0 else -0.48), 0.0])
            if lbl.width > 2.2:
                lbl.scale_to_fit_width(2.2)
            labels.add(VGroup(yr, lbl))

        marker = Dot([xs[0], 0.0, 0.0], radius=0.22, color=ACCENT_GOLD)
        stage = VGroup(track, nodes, labels, marker)
        fit_safe_stage(stage, aspect=self.aspect)

        elapsed = 0.0
        t_in = min(0.9, self.target_duration * 0.2)
        self.play(Create(track), FadeIn(nodes), FadeIn(marker), run_time=t_in)
        elapsed += t_in

        step_t = min(0.85, max(0.25, (self.target_duration - elapsed - 0.2) / max(1, n)))
        for i in range(n):
            if elapsed + step_t > self.target_duration - 0.1:
                break
            self.play(marker.animate.move_to(nodes[i].get_center()), FadeIn(labels[i]), run_time=step_t)
            elapsed += step_t

        wait_to_duration(self, elapsed, self.target_duration)
