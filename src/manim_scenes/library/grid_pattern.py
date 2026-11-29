"""General Manim template: square or hexagonal grid with wave cell activation."""

import math
from typing import Any

from manim import (
    FadeIn,
    RegularPolygon,
    Scene,
    Square,
    VGroup,
)

from src.manim_scenes.common import (
    ACCENT_CYAN,
    ACCENT_GOLD,
    ATOM_OUTLINE,
    BASE_STROKE_W,
    NODE_FILL,
    fit_safe_stage,
    wait_to_duration,
)


class GridPatternScene(Scene):
    def __init__(self, params: dict[str, Any], duration: float = 6.0, aspect: str = "9:16", **kwargs):
        self.params = params
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        super().__init__(**kwargs)

    def construct(self) -> None:
        kind = self.params["kind"]
        rows = int(self.params["rows"])
        cols = int(self.params["cols"])
        hl_cells = self.params["highlight_cells"]

        grid = VGroup()
        cell_map: dict[tuple[int, int], Any] = {}
        for r in range(rows):
            for c in range(cols):
                if kind == "hex":
                    x = c * 1.15 + (0.575 if r % 2 else 0.0)
                    y = -r * 1.0
                    cell = RegularPolygon(
                        n=6,
                        radius=0.6,
                        fill_color=NODE_FILL,
                        fill_opacity=1.0,
                        stroke_color=ATOM_OUTLINE,
                        stroke_width=BASE_STROKE_W,
                    ).move_to([x, y, 0.0])
                else:
                    cell = Square(
                        side_length=0.95,
                        fill_color=NODE_FILL,
                        fill_opacity=1.0,
                        stroke_color=ATOM_OUTLINE,
                        stroke_width=BASE_STROKE_W,
                    ).move_to([c * 1.1, -r * 1.1, 0.0])
                grid.add(cell)
                cell_map[(r, c)] = cell

        fit_safe_stage(grid, aspect=self.aspect)

        elapsed = 0.0
        t_in = min(0.9, self.target_duration * 0.2)
        self.play(FadeIn(grid), run_time=t_in)
        elapsed += t_in

        step_t = min(0.35, max(0.12, (self.target_duration - elapsed - 0.2) / max(1, len(hl_cells))))
        for idx, (r, c) in enumerate(hl_cells):
            if elapsed + step_t > self.target_duration - 0.1:
                break
            cell = cell_map.get((r, c))
            if cell is not None:
                col = ACCENT_GOLD if idx % 2 == 0 else ACCENT_CYAN
                self.play(cell.animate.set_fill(col, opacity=0.85), run_time=step_t)
                elapsed += step_t

        wait_to_duration(self, elapsed, self.target_duration)
