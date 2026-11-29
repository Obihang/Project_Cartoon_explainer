"""Manim scene: growing 3D-projected diamond tetrahedral lattice with slow rotation."""

import numpy as np
from manim import (
    Create,
    Dot,
    GrowFromCenter,
    Line,
    Rotate,
    Scene,
    Text,
    UP,
    VGroup,
)

from src.manim_scenes.common import (
    ATOM_FILL,
    ATOM_OUTLINE,
    BOND_COLOR,
    TEXT_COLOR,
    fit_safe_stage,
)


class DiamondLatticeScene(Scene):
    """Builds a tetrahedral diamond network outward from one atom, then rotates."""

    def __init__(self, duration: float = 6.0, aspect: str = "9:16", show_labels: bool = False, **kwargs):
        self.target_duration = max(1.0, float(duration))
        self.aspect = aspect
        self.show_labels = show_labels
        super().__init__(**kwargs)

    def construct(self) -> None:
        # Modest tetrahedral cluster: 1 core atom -> 4 first-shell -> 12 second-shell (17 atoms)
        t1 = [
            np.array([1.0, 1.0, 1.0]),
            np.array([1.0, -1.0, -1.0]),
            np.array([-1.0, 1.0, -1.0]),
            np.array([-1.0, -1.0, 1.0]),
        ]
        core = np.array([0.0, 0.0, 0.0])
        shell1 = [v * 1.15 for v in t1]
        shell2: list[tuple[int, np.ndarray]] = []
        for idx, parent in enumerate(shell1):
            for offset in t1:
                cand = parent + offset * 0.95
                if np.linalg.norm(cand - core) > 0.6:
                    shell2.append((idx, cand))

        def proj(p: np.ndarray) -> np.ndarray:
            return np.array([p[0] + 0.35 * p[2], p[1] + 0.22 * p[2], 0.0])

        def make_atom(pt: np.ndarray, radius: float = 0.17) -> Dot:
            return Dot(
                point=proj(pt),
                radius=radius,
                fill_color=ATOM_FILL,
                fill_opacity=1.0,
                stroke_color=ATOM_OUTLINE,
                stroke_width=3,
            )

        core_dot = make_atom(core, radius=0.21)
        s1_dots = [make_atom(p, radius=0.18) for p in shell1]
        s1_bonds = [Line(proj(core), proj(p), color=BOND_COLOR, stroke_width=5) for p in shell1]
        s2_dots = [make_atom(p, radius=0.13) for _, p in shell2]
        s2_bonds = [
            Line(proj(shell1[p_idx]), proj(p), color=BOND_COLOR, stroke_width=3.5)
            for p_idx, p in shell2
        ]

        full_group = VGroup(core_dot, *s1_bonds, *s1_dots, *s2_bonds, *s2_dots)
        if self.show_labels:
            lbl = Text("Diamond: 4 bonds/atom", font_size=28, color=TEXT_COLOR)
            lbl.next_to(full_group, UP, buff=0.35)
            full_group.add(lbl)

        fit_safe_stage(full_group, aspect=self.aspect)

        elapsed = 0.0
        t_step1 = min(0.6, self.target_duration * 0.12)
        self.play(GrowFromCenter(core_dot), run_time=t_step1)
        elapsed += t_step1

        t_step2 = min(1.3, self.target_duration * 0.24)
        self.play(*(Create(b) for b in s1_bonds), *(GrowFromCenter(d) for d in s1_dots), run_time=t_step2)
        elapsed += t_step2

        t_step3 = min(1.4, self.target_duration * 0.24)
        self.play(*(Create(b) for b in s2_bonds), *(GrowFromCenter(d) for d in s2_dots), run_time=t_step3)
        elapsed += t_step3

        rem = max(0.0, self.target_duration - elapsed)
        if rem > 0.35:
            rot_time = rem - 0.15
            self.play(Rotate(full_group, angle=0.65, axis=UP), run_time=rot_time)
            elapsed += rot_time

        pad = max(0.0, self.target_duration - elapsed)
        if pad > 0:
            self.wait(pad)
