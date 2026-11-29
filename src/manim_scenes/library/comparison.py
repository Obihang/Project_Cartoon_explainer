"""General Manim template: two-column comparison with progressive item reveal."""

from typing import Any

from manim import (
    Create,
    DashedLine,
    FadeIn,
    RoundedRectangle,
    Scene,
    Text,
    VGroup,
)

from src.manim_scenes.common import (
    ACCENT_CYAN,
    ACCENT_PURPLE,
    ATOM_OUTLINE,
    BASE_STROKE_W,
    NODE_FILL,
    TEXT_COLOR,
    fit_safe_stage,
    scaled_font_size,
    short_label,
    wait_to_duration,
)


class ComparisonScene(Scene):
    def __init__(self, params: dict[str, Any], duration: float = 6.0, aspect: str = "9:16", **kwargs):
        self.params = params
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        super().__init__(**kwargs)

    def construct(self) -> None:
        left_title = short_label(self.params["left_title"])
        right_title = short_label(self.params["right_title"])
        left_items = self.params["left_items"]
        right_items = self.params["right_items"]

        fs_title = scaled_font_size(30, self.aspect)
        fs_item = scaled_font_size(25, self.aspect)
        col_x = 2.05

        lh = Text(left_title, font_size=fs_title, color=ACCENT_CYAN).move_to([-col_x, 2.2, 0.0])
        rh = Text(right_title, font_size=fs_title, color=ACCENT_PURPLE).move_to([col_x, 2.2, 0.0])
        divider = DashedLine([0.0, 2.5, 0.0], [0.0, -2.5, 0.0], color=ATOM_OUTLINE, stroke_width=BASE_STROKE_W).set_opacity(0.4)

        left_cards = VGroup()
        for i, item in enumerate(left_items):
            y = 1.1 - i * 1.15
            box = RoundedRectangle(width=3.5, height=0.88, corner_radius=0.18, fill_color=NODE_FILL, fill_opacity=1.0, stroke_color=ACCENT_CYAN, stroke_width=BASE_STROKE_W).move_to([-col_x, y, 0.0])
            txt = Text(short_label(item), font_size=fs_item, color=TEXT_COLOR).move_to(box.get_center())
            if txt.width > 3.1:
                txt.scale_to_fit_width(3.1)
            left_cards.add(VGroup(box, txt))

        right_cards = VGroup()
        for i, item in enumerate(right_items):
            y = 1.1 - i * 1.15
            box = RoundedRectangle(width=3.5, height=0.88, corner_radius=0.18, fill_color=NODE_FILL, fill_opacity=1.0, stroke_color=ACCENT_PURPLE, stroke_width=BASE_STROKE_W).move_to([col_x, y, 0.0])
            txt = Text(short_label(item), font_size=fs_item, color=TEXT_COLOR).move_to(box.get_center())
            if txt.width > 3.1:
                txt.scale_to_fit_width(3.1)
            right_cards.add(VGroup(box, txt))

        stage = VGroup(divider, lh, rh, left_cards, right_cards)
        fit_safe_stage(stage, aspect=self.aspect)

        elapsed = 0.0
        t_head = min(0.8, self.target_duration * 0.2)
        self.play(Create(divider), FadeIn(lh), FadeIn(rh), run_time=t_head)
        elapsed += t_head

        rows = max(len(left_cards), len(right_cards))
        row_t = min(0.75, max(0.25, (self.target_duration - elapsed - 0.2) / max(1, rows)))
        for i in range(rows):
            if elapsed + row_t > self.target_duration - 0.1:
                break
            anims = []
            if i < len(left_cards):
                anims.append(FadeIn(left_cards[i]))
            if i < len(right_cards):
                anims.append(FadeIn(right_cards[i]))
            self.play(*anims, run_time=row_t)
            elapsed += row_t

        wait_to_duration(self, elapsed, self.target_duration)
