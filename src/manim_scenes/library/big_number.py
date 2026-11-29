"""General Manim template: animated count-up big metric callout."""

from typing import Any

from manim import (
    FadeIn,
    Scene,
    Text,
    VGroup,
    ValueTracker,
    always_redraw,
)

from src.manim_scenes.common import (
    ACCENT_CYAN,
    ACCENT_GOLD,
    TEXT_COLOR,
    fit_safe_stage,
    scaled_font_size,
    short_label,
    wait_to_duration,
)


class BigNumberScene(Scene):
    def __init__(self, params: dict[str, Any], duration: float = 6.0, aspect: str = "9:16", **kwargs):
        self.params = params
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        super().__init__(**kwargs)

    def construct(self) -> None:
        prefix = self.params["prefix"]
        target_val = float(self.params["value"])
        suffix = self.params["suffix"]
        caption = short_label(self.params["caption"])
        is_int = target_val == int(target_val)

        fs_num = scaled_font_size(72, self.aspect)
        fs_cap = scaled_font_size(32, self.aspect)

        tracker = ValueTracker(0.0)

        def make_num() -> Text:
            v = tracker.get_value()
            num_str = f"{int(round(v)):,}" if is_int else f"{v:,.1f}"
            return Text(f"{prefix}{num_str}{suffix}", font_size=fs_num, color=ACCENT_GOLD)

        num_mob = always_redraw(make_num)
        cap_mob = Text(caption, font_size=fs_cap, color=ACCENT_CYAN)

        # Position using final-sized dummy to guarantee safe-stage fit
        final_num = Text(
            f"{prefix}{int(round(target_val)):,}{suffix}" if is_int else f"{prefix}{target_val:,.1f}{suffix}",
            font_size=fs_num,
            color=TEXT_COLOR,
        )
        dummy = VGroup(final_num, cap_mob.copy().next_to(final_num, [0.0, -1.0, 0.0], buff=0.5))
        fit_safe_stage(dummy, aspect=self.aspect)
        target_center = dummy[0].get_center()
        cap_mob.move_to(dummy[1].get_center())

        self.add(num_mob)
        num_mob.add_updater(lambda m: m.move_to(target_center))

        elapsed = 0.0
        t_cap = min(0.6, self.target_duration * 0.15)
        self.play(FadeIn(cap_mob), run_time=t_cap)
        elapsed += t_cap

        t_count = min(2.2, max(0.5, self.target_duration - elapsed - 0.3))
        self.play(tracker.animate.set_value(target_val), run_time=t_count)
        elapsed += t_count

        wait_to_duration(self, elapsed, self.target_duration)
