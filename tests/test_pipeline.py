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


def test_normalize_plan_renderer_and_manim_template():
    raw = {
        "title": "Test",
        "scenes": [
            {"id": 1, "narration": "Diamond lattice.", "renderer": "manim", "manim_template": "diamond_lattice"},
            {"id": 2, "narration": "Bad template.", "renderer": "manim", "manim_template": "invalid_tpl"},
            {"id": 3, "narration": "Bad renderer.", "renderer": "unreal", "manim_template": "graphite_layers"},
            {"id": 4, "narration": "Flow scene.", "renderer": "flow"},
        ],
    }
    plan = _normalize_plan(raw, topic="Carbon", max_scenes=4)
    assert plan["scenes"][0]["renderer"] == "manim"
    assert plan["scenes"][0]["manim_template"] == "diamond_lattice"
    assert plan["scenes"][1]["renderer"] == "python"
    assert plan["scenes"][1]["manim_template"] == ""
    assert plan["scenes"][2]["renderer"] == "python"
    assert plan["scenes"][2]["manim_template"] == "graphite_layers"
    assert plan["scenes"][3]["renderer"] == "flow"


def test_select_scene_clip_sources():
    scenes = [
        {"id": 1, "renderer": "manim", "manim_template": "diamond_lattice"},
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

    # When Manim is disabled, a Flow clip still does NOT override a renderer="manim" scene
    paths2, labels2 = select_scene_clip_sources(
        scenes,
        flow_clips=[f1, f2, None],
        manim_clips=[None, None, None],
        manim_enabled=False,
    )
    assert labels2 == ["python", "flow", "python"]
    assert paths2 == [None, f2, None]


@pytest.mark.skipif(importlib.util.find_spec("manim") is None, reason="manim not installed")
def test_manim_render_if_installed(tmp_path):
    from src.manim_scenes.render import render_manim_scene

    out = render_manim_scene("diamond_lattice", duration=2.0, out_path=tmp_path / "d.mp4", aspect="9:16", draft=True)
    assert out.exists() and out.stat().st_size > 0
