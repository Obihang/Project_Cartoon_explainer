"""Unit tests for planner normalization, AST safety checks, lip-sync smoothing, and TTS caching."""

import json
from types import SimpleNamespace

import src.lipsync as lipsync
import src.tts_engine as tts_engine
from src.animator import _compile_scene_drawer, _load_font, _validate_draw_code_ast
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
