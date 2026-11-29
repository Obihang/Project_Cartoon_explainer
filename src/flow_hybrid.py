"""Google Flow hybrid mode: two-step style-bible prompt builder, keyframe export, and clip resolver."""

import json
import os
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

from src.animator import render_scene_keyframe

STYLE_SENTENCES = {
    "flat2d": (
        "Clean 2D flat-shaded vector cartoon science explainer animation with crisp outlines, "
        "soft rim lighting, and a deep slate-blue studio background."
    ),
    "cinematic3d": (
        "Clean stylized 3D Pixar-like science explainer animation with soft studio volumetric lighting, "
        "smooth subsurface shading, and a deep slate-blue studio background."
    ),
}


def format_style_bible_text(style_bible: dict[str, Any], flow_style: str = "flat2d") -> str:
    """Format the style_bible JSON object into a single verbatim block reused in every scene prompt."""
    style_key = flow_style if flow_style in STYLE_SENTENCES else "flat2d"
    base_style = STYLE_SENTENCES[style_key]
    look = str(style_bible.get("look") or "").strip()
    palette = style_bible.get("palette") or ["#0F172A", "#38BDF8", "#FACC15", "#F8FAFC"]
    palette_str = ", ".join(str(c) for c in palette) if isinstance(palette, list) else str(palette)
    objects = style_bible.get("objects") or {}
    if isinstance(objects, dict):
        obj_str = "; ".join(f"{k}: {v}" for k, v in objects.items())
    else:
        obj_str = str(objects)
    camera = str(style_bible.get("camera") or "smooth, steady studio camera with gentle push-in").strip()

    parts = [f"Style Bible: {base_style}"]
    if look:
        parts.append(f"Look: {look}.")
    parts.append(f"Palette: {palette_str}.")
    if obj_str:
        parts.append(f"Recurring objects: {obj_str}.")
    parts.append(f"Camera: {camera}.")
    return " ".join(parts)


def build_scene_flow_prompt(
    style_bible_text: str,
    scene_spec: dict[str, Any],
    duration: float,
    aspect_ratio: str = "9:16",
) -> str:
    """Build a structured per-scene prompt from the verbatim style bible and scene spec."""
    subject = str(scene_spec.get("subject") or scene_spec.get("narration") or "Clean science diagram").strip()
    actions = str(
        scene_spec.get("actions")
        or f"0-2s: Main subject enters smoothly into center frame. 2-{max(3, int(round(duration)))}s: Key components animate continuously to show the concept."
    ).strip()
    composition = (
        f"all subjects in the upper 65% of the frame, centered; bottom 30% empty background. "
        f"Aspect ratio {aspect_ratio}."
    )
    return "\n".join(
        [
            style_bible_text,
            f"Subject: {subject}",
            f"Actions: {actions}",
            f"Composition: {composition}",
            "No text, letters, or labels.",
        ]
    )


def _generate_style_bible(
    topic: str,
    scenes: list[dict[str, Any]],
    flow_style: str,
) -> dict[str, Any]:
    """Step A: single Gemini call returning a shared style_bible JSON object."""
    fallback = {
        "look": "Consistent cartoon science illustration with glowing energy accents",
        "palette": ["#0F172A", "#38BDF8", "#A855F7", "#22C55E", "#F8FAFC"],
        "objects": {
            "primary_element": "Clean glowing 2D/3D spheres and crisp structural bonds",
        },
        "camera": "Smooth, steady centered framing with gentle slow push-in",
    }
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return fallback

    style_desc = STYLE_SENTENCES.get(flow_style, STYLE_SENTENCES["flat2d"])
    prompt = (
        f"Create a unified visual style_bible JSON object for a multi-scene explainer on: {topic}.\n"
        f"Target visual style: {style_desc}\n"
        f"Scene narrations: {json.dumps([s.get('narration', '') for s in scenes])}\n"
        'Return ONLY valid JSON: {"look": "...", "palette": ["#0F172A", ...], '
        '"objects": {"object_name": "fixed visual description"}, "camera": "..."}'
    )
    client = genai.Client(api_key=key)
    for model in ("gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"):
        try:
            resp = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.3,
                    response_mime_type="application/json",
                ),
            )
            data = json.loads(resp.text)
            if isinstance(data, dict) and data.get("look"):
                return data
        except Exception:
            continue
    return fallback


def _generate_scene_specs(
    topic: str,
    scenes: list[dict[str, Any]],
    scene_timings: list[tuple[float, float]],
    style_bible_text: str,
) -> list[dict[str, Any]]:
    """Step B: generate exact subject counts/geometry and time-coded actions per scene."""
    fallback_specs = [
        {
            "subject": str(s.get("flow_prompt") or s.get("narration") or topic).strip(),
            "actions": (
                f"0-2s: Primary visual elements form cleanly in the upper-center frame. "
                f"2-{max(3, int(round(scene_timings[i][1] - scene_timings[i][0])))}s: "
                "Elements animate smoothly to illustrate the narration."
            ),
        }
        for i, s in enumerate(scenes)
    ]
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return fallback_specs

    scene_inputs = [
        {
            "id": s.get("id", i + 1),
            "duration_sec": round(max(1.0, scene_timings[i][1] - scene_timings[i][0]), 1),
            "narration": s.get("narration", ""),
        }
        for i, s in enumerate(scenes)
    ]
    instruction = (
        "Given the shared Style Bible and scenes, return a JSON array with one object per scene: "
        '[{"subject": "exact object counts, geometry, colors", '
        '"actions": "0-2s: ... 2-4s: ... 4-6s: ..."}]. '
        "Keep every subject centered in the upper 65% of the frame with zero text, letters, or labels."
    )
    client = genai.Client(api_key=key)
    for model in ("gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"):
        try:
            resp = client.models.generate_content(
                model=model,
                contents=f"Topic: {topic}\n{style_bible_text}\nScenes:\n{json.dumps(scene_inputs, indent=2)}",
                config=types.GenerateContentConfig(
                    system_instruction=instruction,
                    temperature=0.4,
                    response_mime_type="application/json",
                ),
            )
            data = json.loads(resp.text)
            if isinstance(data, list) and len(data) == len(scenes):
                return data
        except Exception:
            continue
    return fallback_specs


def export_flow_package(
    topic: str,
    plan: dict[str, Any],
    plan_path: Path,
    scene_timings: list[tuple[float, float]],
    export_dir: Path,
    aspect_ratio: str = "9:16",
    bg_hex: str = "#0F172A",
    flow_style: str = "flat2d",
) -> Path:
    """Export per-scene preliminary keyframes, shared style bible, and structured prompts for Google Flow."""
    export_dir.mkdir(parents=True, exist_ok=True)
    clips_dir = export_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    scenes = plan["scenes"]
    style_bible = _generate_style_bible(topic, scenes, flow_style)
    style_bible_text = format_style_bible_text(style_bible, flow_style=flow_style)
    scene_specs = _generate_scene_specs(topic, scenes, scene_timings, style_bible_text)

    lines = [
        f"# Google Flow Prompts — {plan.get('title', topic)}",
        "",
        f"**Topic:** {topic} | **Aspect Ratio:** `{aspect_ratio}` | **Style:** `{flow_style}`",
        f"**Save downloaded Flow clips into:** `{clips_dir}` as `scene_1.mp4`, `scene_2.mp4`, etc.",
        "",
        "## Style Bible",
        "```json",
        json.dumps(style_bible, indent=2),
        "```",
        "",
        "---",
        "",
    ]

    for idx, scene in enumerate(scenes):
        sid = scene.get("id", idx + 1)
        if str(scene.get("renderer") or "").lower() == "manim":
            vis = scene.get("visual") or {}
            tpl = vis.get("template", "") if isinstance(vis, dict) else ""
            lines.extend(
                [
                    f"## Scene {sid} (Handled by Manim `{tpl}` — skipped for Flow)",
                    "",
                ]
            )
            continue

        s_start, s_end = scene_timings[idx]
        dur = max(0.5, s_end - s_start)
        rec_len = "8s" if dur > 6.0 else ("6s" if dur > 4.0 else "4s")

        keyframe_path = export_dir / f"scene_{sid}_keyframe.png"
        render_scene_keyframe(
            scene=scene,
            dur=dur,
            output_png=keyframe_path,
            aspect_ratio=aspect_ratio,
            bg_hex=bg_hex,
        )

        prompt = build_scene_flow_prompt(
            style_bible_text=style_bible_text,
            scene_spec=scene_specs[idx],
            duration=dur,
            aspect_ratio=aspect_ratio,
        )
        lines.extend(
            [
                f"## Scene {sid} ({dur:.1f}s — pick `{rec_len}` in Flow | keyframe: `{keyframe_path.name}`)",
                f"**Narration:** {scene.get('narration', '')}",
                "",
                "```text",
                prompt,
                "```",
                "",
            ]
        )

    lines.extend(
        [
            "---",
            "",
            "## Re-Composite Command",
            "```bash",
            f'.venv/bin/python main.py --topic "{topic}" --plan "{plan_path}" --clips "{clips_dir}"',
            "```",
            "",
        ]
    )

    guide_path = export_dir / "FLOW_PROMPTS.md"
    guide_path.write_text("\n".join(lines), encoding="utf-8")
    return guide_path


def resolve_flow_clips(clips_dir: Path, num_scenes: int) -> list[Path | None]:
    """Find scene_1.mp4, Clip_1.mp4, Clip1.mp4, or 1.mp4 .. N.mp4 inside clips_dir."""
    all_mp4s = sorted(clips_dir.glob("*.mp4"))
    resolved: list[Path | None] = []
    for idx in range(1, num_scenes + 1):
        exact_names = {
            f"scene_{idx}.mp4",
            f"scene{idx}.mp4",
            f"clip_{idx}.mp4",
            f"clip{idx}.mp4",
            f"{idx}.mp4",
        }
        found = next(
            (p for p in all_mp4s if p.name.lower() in exact_names and p.stat().st_size > 0),
            None,
        )
        resolved.append(found)
    return resolved
