"""Unit tests for planner normalization, AST safety checks, and lip-sync smoothing."""

from src.animator import _validate_draw_code_ast
from src.lipsync import _smooth_visemes
from src.planner import _normalize_plan


def test_normalize_plan_defaults_and_filtering():
    raw = {
        "title": "Test Title",
        "scenes": [
            {
                "id": 1,
                "narration": "",  # missing narration should be dropped
                "emotion": "excited",
                "accent_color": "#38BDF8",
            },
            {
                "id": 2,
                "narration": "Carbon forms diamond and graphite.",
                "emotion": "angry_invalid",  # bad emotion -> explaining
                "accent_color": "not-a-hex",  # bad color -> #38BDF8
            },
            {
                "id": 3,
                "narration": "Why does it happen?",
                "emotion": "confused",
                "accent_color": "#A855F7",
            },
        ],
    }
    plan = _normalize_plan(raw, topic="Carbon", max_scenes=4)
    assert plan["title"] == "Test Title"
    assert len(plan["scenes"]) == 2
    assert plan["scenes"][0]["emotion"] == "explaining"
    assert plan["scenes"][0]["accent_color"] == "#38BDF8"
    assert plan["scenes"][1]["emotion"] == "confused"
    assert plan["scenes"][1]["accent_color"] == "#A855F7"


def test_ast_safety_rejects_unsafe_and_accepts_valid():
    assert _validate_draw_code_ast("import os\ndef draw_scene(d,t,dur,w,h,fx): pass") is not None
    assert _validate_draw_code_ast("def draw_scene(d,t,dur,w,h,fx):\n    while True: pass") is not None
    assert _validate_draw_code_ast("def draw_scene(d,t,dur,w,h,fx):\n    return __builtins__") is not None
    assert _validate_draw_code_ast("def draw_scene(d,t,dur,w,h,fx):\n    open('x')") is not None

    valid_code = (
        "def draw_scene(draw, t, dur, w, h, fx):\n"
        "    x = int(w * 0.5 + math.sin(t) * 20)\n"
        "    fx['atom'](x, int(h * 0.3), 24, 'C', (56, 189, 248))\n"
    )
    assert _validate_draw_code_ast(valid_code) is None


def test_viseme_smoothing_no_short_non_x_runs():
    raw = ["X", "X", "A", "C", "C", "C", "B", "D", "D", "D", "D", "A", "X", "X"]
    smoothed = _smooth_visemes(raw, min_hold=3)
    assert len(smoothed) == len(raw)

    # Check every non-X run has length >= 3
    runs = []
    for s in smoothed:
        if runs and runs[-1][0] == s:
            runs[-1][1] += 1
        else:
            runs.append([s, 1])

    for shape, length in runs:
        if shape != "X":
            assert length >= 3, f"Found short run {(shape, length)} in {smoothed}"
