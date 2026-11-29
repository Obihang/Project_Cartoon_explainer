"""Unit tests for planner normalization, AST safety checks, lip-sync smoothing, and TTS caching."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import src.lipsync as lipsync
import src.tts_engine as tts_engine
from main import select_scene_clip_sources
from src.animator import _compile_scene_drawer, _load_font, _validate_draw_code_ast
from src.flow_hybrid import build_scene_flow_prompt, format_style_bible_text
from src.lipsync import _smooth_visemes
from src.manim_scenes.schema import TEMPLATE_NAMES, validate_visual_params
from src.planner import _normalize_plan
from src.stt_subtitles import write_animated_ass_subtitles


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


def test_rhubarb_preserves_two_frame_a_run(monkeypatch, tmp_path):
    # At 10 fps, 0.0-0.4s -> 4x D, 0.4-0.6s -> 2x A, 0.6-1.0s -> 4x D
    cues = {
        "mouthCues": [
            {"start": 0.0, "end": 0.4, "value": "D"},
            {"start": 0.4, "end": 0.6, "value": "A"},
            {"start": 0.6, "end": 1.0, "value": "D"},
        ]
    }
    monkeypatch.setattr(lipsync.sf, "info", lambda _: SimpleNamespace(duration=1.0))
    monkeypatch.setattr(lipsync.shutil, "which", lambda _: "/usr/bin/rhubarb")
    monkeypatch.setattr(
        lipsync.subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(stdout=json.dumps(cues)),
    )

    timeline = lipsync.generate_viseme_timeline(tmp_path / "dummy.wav", fps=10)
    assert timeline == ["D", "D", "D", "D", "A", "A", "D", "D", "D", "D"]


def test_tts_fallback_does_not_cache_under_kokoro_key(monkeypatch, tmp_path):
    def fake_kokoro(*args, **kwargs):
        raise RuntimeError("kokoro unavailable")

    def fake_edge(text, output_wav, voice):
        output_wav.write_bytes(b"RIFFdummy")
        return 1.25

    monkeypatch.setattr(tts_engine, "_synthesize_kokoro", fake_kokoro)
    monkeypatch.setattr(tts_engine, "_synthesize_edge", fake_edge)

    cache_dir = tmp_path / "cache"
    out_wav = tmp_path / "scene_1.wav"
    dur = tts_engine.synthesize_scene_audio(
        text="Hello world",
        output_wav=out_wav,
        engine="kokoro",
        cache_dir=cache_dir,
    )
    assert dur == 1.25
    assert out_wav.exists()
    assert list(cache_dir.glob("*.wav")) == []


def test_compile_scene_drawer_allows_set():
    fonts = {
        "title": _load_font(24),
        "body": _load_font(18),
        "small": _load_font(14),
    }
    code = (
        "def draw_scene(draw, t, dur, w, h, fx):\n"
        "    pts = set([(100, 100), (200, 200)])\n"
        "    for x, y in pts:\n"
        "        fx['atom'](x, y, 20, 'C', (56, 189, 248))\n"
    )
    fn = _compile_scene_drawer(code, 540, 960, fonts, scene_dur=4.0)
    assert callable(fn)


def test_style_bible_template_building():
    bible = {
        "look": "Vibrant science vector style",
        "palette": ["#0F172A", "#38BDF8"],
        "objects": {"carbon_atom": "Glowing cyan sphere"},
        "camera": "Steady centered shot",
    }
    sb_2d = format_style_bible_text(bible, flow_style="flat2d")
    sb_3d = format_style_bible_text(bible, flow_style="cinematic3d")
    assert "flat-shaded" in sb_2d
    assert "3D Pixar-like" in sb_3d

    prompt = build_scene_flow_prompt(
        style_bible_text=sb_2d,
        scene_spec={"subject": "Four carbon spheres", "actions": "0-2s: Snap together. 2-4s: Pulse."},
        duration=4.0,
        aspect_ratio="9:16",
    )
    assert sb_2d in prompt
    assert "upper 65% of the frame, centered; bottom 30% empty background" in prompt
    assert "No text, letters, or labels" in prompt
    assert "bottom-right" not in prompt.lower()


def test_subtitle_margin_and_boxed_style(tmp_path):
    words = [
        {"word": "Carbon", "start": 0.0, "end": 0.4},
        {"word": "forms", "start": 0.4, "end": 0.8},
        {"word": "diamond.", "start": 0.8, "end": 1.2},
    ]
    ass_plain = write_animated_ass_subtitles(
        words=words,
        output_ass=tmp_path / "plain.ass",
        video_width=1080,
        video_height=1920,
        margin_v_ratio=0.27,
        boxed=False,
    ).read_text(encoding="utf-8")
    expected_margin = int(1920 * 0.27)
    assert f",1,4,2,2,40,40,{expected_margin},1" in ass_plain

    ass_boxed = write_animated_ass_subtitles(
        words=words,
        output_ass=tmp_path / "boxed.ass",
        video_width=1080,
        video_height=1920,
        margin_v_ratio=0.27,
        boxed=True,
    ).read_text(encoding="utf-8")
    assert f",3,8,0,2,40,40,{expected_margin},1" in ass_boxed


def test_normalize_plan_emphasis_words():
    raw = {
        "title": "Test",
        "scenes": [
            {
                "id": 1,
                "narration": "Diamond is rigid while graphite slides.",
                "emotion": "explaining",
                "emphasis_words": ["Diamond!", "RIGID", "graphite", "extra_fourth"],
            }
        ],
    }
    plan = _normalize_plan(raw, topic="Carbon", max_scenes=4)
    assert plan["scenes"][0]["emphasis_words"] == ["diamond", "rigid", "graphite"]


def test_normalize_plan_visual_field():
    raw = {
        "title": "Test",
        "scenes": [
            {
                "id": 1,
                "narration": "Revenue grew.",
                "renderer": "manim",
                "visual": {"template": "bar_chart", "params": {"labels": ["Q1", "Q2"], "values": [10, 20]}},
            },
            {
                "id": 2,
                "narration": "Bad params.",
                "renderer": "manim",
                "visual": {"template": "bar_chart", "params": {"labels": ["OnlyOne"], "values": [0]}},
            },
            {
                "id": 3,
                "narration": "Bad template.",
                "renderer": "manim",
                "visual": {"template": "unknown_tpl", "params": {}},
            },
            {"id": 4, "narration": "Flow scene.", "renderer": "flow"},
        ],
    }
    plan = _normalize_plan(raw, topic="Finance", max_scenes=4)
    assert plan["scenes"][0]["renderer"] == "manim"
    assert plan["scenes"][0]["visual"]["template"] == "bar_chart"
    assert plan["scenes"][1]["renderer"] == "python"
    assert plan["scenes"][1]["visual"] == {"template": "", "params": {}}
    assert plan["scenes"][2]["renderer"] == "python"
    assert plan["scenes"][2]["visual"] == {"template": "", "params": {}}
    assert plan["scenes"][3]["renderer"] == "flow"


def test_schema_validators_all_templates():
    sample_cases = {
        "flow_diagram": {"nodes": ["A", "B", "C", "D", "E", "F", "G"], "edges": [[0, 1], [9, 9]], "highlight_order": [0, 99]},
        "cycle_diagram": {"steps": ["One", "Two", "Three", "Four"]},
        "comparison": {"left_title": "Left", "right_title": "Right", "left_items": ["L1"], "right_items": ["R1"]},
        "bar_chart": {"labels": ["A", "B"], "values": [float("nan"), 10], "highlight_index": 99},
        "line_chart": {"x_labels": ["2020", "2021"], "series": [{"name": "Rev", "values": [5, 12]}]},
        "timeline": {"events": [{"year": "2020", "label": "Start"}, {"year": "2022", "label": "Mid"}, {"year": "2024", "label": "Now"}]},
        "big_number": {"prefix": "$", "value": -42, "suffix": "M", "caption": "Total Revenue"},
        "network_graph": {"nodes": ["N1", "N2", "N3"], "edges": [[0, 1], [1, 2], [0, 99]], "highlight_path": [0, 2, 55]},
        "wave": {"amplitude": 99.0, "frequency": -5.0, "count": 9, "color": "bad"},
        "orbit": {"central_label": "Sun", "bodies": [{"name": "Earth", "radius": 1.5, "speed": 1.2}]},
        "grid_pattern": {"kind": "hex", "rows": 10, "cols": 10, "highlight_cells": [[0, 0], [99, 99]]},
    }
    assert set(sample_cases.keys()) == set(TEMPLATE_NAMES)

    for tpl, params in sample_cases.items():
        res = validate_visual_params(tpl, params)
        assert res is not None, f"{tpl} failed valid-with-edge-cases test"
        assert validate_visual_params(tpl, {}) is None or tpl in ("wave", "grid_pattern")
        assert validate_visual_params(tpl, "not-a-dict") is None

    assert validate_visual_params("bar_chart", sample_cases["bar_chart"])["highlight_index"] == 1
    assert validate_visual_params("big_number", sample_cases["big_number"])["value"] == 42.0
    assert validate_visual_params("wave", sample_cases["wave"])["color"] == "#38BDF8"


def test_select_scene_clip_sources():
    scenes = [
        {"id": 1, "renderer": "manim"},
        {"id": 2, "renderer": "flow"},
        {"id": 3, "renderer": "python"},
    ]
    m1 = Path("manim_1.mp4")
    f1, f2 = Path("flow_1.mp4"), Path("flow_2.mp4")

    paths, labels = select_scene_clip_sources(
        scenes,
        flow_clips=[f1, f2, None],
        manim_clips=[m1, None, None],
        manim_enabled=True,
    )
    assert labels == ["manim", "flow", "python"]
    assert paths == [m1, f2, None]

    # When Manim is disabled, Flow clip can still be used if present
    paths2, labels2 = select_scene_clip_sources(
        scenes,
        flow_clips=[f1, f2, None],
        manim_clips=[None, None, None],
        manim_enabled=False,
    )
    assert labels2 == ["flow", "flow", "python"]
    assert paths2 == [f1, f2, None]


MANIM_SAMPLE_PARAMS = [
    ("flow_diagram", {"nodes": ["Input", "Process", "Output"], "edges": [[0, 1], [1, 2]]}),
    ("cycle_diagram", {"steps": ["Plan", "Build", "Test"]}),
    ("comparison", {"left_title": "Old", "right_title": "New", "left_items": ["Slow"], "right_items": ["Fast"]}),
    ("bar_chart", {"labels": ["A", "B"], "values": [3, 5], "unit": "x", "highlight_index": 1}),
    ("line_chart", {"x_labels": ["2022", "2023", "2024"], "series": [{"name": "Growth", "values": [10, 20, 35]}]}),
    ("timeline", {"events": [{"year": "2020", "label": "Alpha"}, {"year": "2022", "label": "Beta"}, {"year": "2024", "label": "Launch"}]}),
    ("big_number", {"prefix": "$", "value": 99, "suffix": "M", "caption": "Revenue"}),
    ("network_graph", {"nodes": ["Web", "API", "DB"], "edges": [[0, 1], [1, 2]]}),
    ("wave", {"amplitude": 1.0, "frequency": 2.0, "count": 2, "color": "#38BDF8"}),
    ("orbit", {"central_label": "Sun", "bodies": [{"name": "Earth", "radius": 1.5, "speed": 1.2}]}),
    ("grid_pattern", {"kind": "hex", "rows": 3, "cols": 4, "highlight_cells": [[0, 0], [1, 1]]}),
]


@pytest.mark.skipif(importlib.util.find_spec("manim") is None, reason="manim not installed")
@pytest.mark.parametrize("template,params", MANIM_SAMPLE_PARAMS)
def test_manim_library_render_draft_and_safe_bottom(tmp_path, template, params):
    import subprocess
    import imageio_ffmpeg
    import numpy as np
    from PIL import Image
    from src.manim_scenes.render import render_manim_scene

    out = render_manim_scene(template, duration=2.0, out_path=tmp_path / f"{template}.mp4", aspect="9:16", draft=True, params=params)
    assert out.exists() and out.stat().st_size > 0

    exe = imageio_ffmpeg.get_ffmpeg_exe()
    png = tmp_path / f"{template}_mid.png"
    subprocess.run([exe, "-y", "-loglevel", "error", "-ss", "1.0", "-i", str(out), "-frames:v", "1", str(png)], check=True)
    arr = np.array(Image.open(png).convert("RGB"), dtype=np.int16)
    bottom = arr[int(arr.shape[0] * 0.75) :, :, :]
    bg = np.array([15, 23, 42], dtype=np.int16)
    assert np.max(np.abs(bottom - bg)) < 12
