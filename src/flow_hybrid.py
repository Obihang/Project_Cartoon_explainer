"""Google Flow hybrid mode: export preliminary keyframes + detailed prompts, and resolve downloaded Flow clips."""

import json
import os
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

from src.animator import render_scene_keyframe


def _expand_prompts_with_gemini(
    topic: str,
    scenes: list[dict[str, Any]],
    aspect_ratio: str,
) -> list[str]:
    """Use Gemini to write rich, detailed, scene-by-scene Google Flow visual prompts."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return []

    scene_summaries = [
        {
            "id": s.get("id"),
            "heading": s.get("heading", ""),
            "narration": s.get("narration", ""),
            "items": s.get("items", []),
            "accent_color": s.get("accent_color", "#38BDF8"),
        }
        for s in scenes
    ]
    instruction = (
        "You are an expert AI video prompt engineer for Google Flow (Veo 3.1). "
        "For each scene, write a VERY DETAILED 4-6 sentence visual prompt describing: "
        "1) Art style: clean 2D/2.5D stylized cartoon science explainer animation (crisp vector-like shading, soft rim lighting, deep slate-blue #0F172A studio background). "
        "2) Exact visual subjects, geometry, colors, and spatial layout in the upper/center frame (leaving the bottom-right corner uncluttered for a cartoon narrator overlay). "
        "3) Specific step-by-step motion from start to finish (e.g., atoms snapping into tetrahedral bonds, sheets gliding, camera gently pushing in, glowing energy pulses). "
        "4) Explicit negative constraints at the end: NO text, NO letters, NO numbers, NO watermarks, NO random people/landscapes. "
        f"Aspect ratio is {aspect_ratio}. Return ONLY a JSON array of strings, one prompt per scene in order."
    )
    client = genai.Client(api_key=key)
    for model in ("gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"):
        try:
            resp = client.models.generate_content(
                model=model,
                contents=f"Topic: {topic}\nScenes:\n{json.dumps(scene_summaries, indent=2)}",
                config=types.GenerateContentConfig(
                    system_instruction=instruction,
                    temperature=0.7,
                    response_mime_type="application/json",
                ),
            )
            data = json.loads(resp.text)
            if isinstance(data, list) and len(data) == len(scenes):
                return [str(p).strip() for p in data]
        except Exception:
            continue
    return []


def _build_flow_prompt(scene: dict[str, Any], topic: str, expanded_prompt: str = "") -> str:
    """Build a detailed, informative cartoon explainer prompt for Google Flow / Veo."""
    if expanded_prompt:
        return expanded_prompt
    custom = str(scene.get("flow_prompt") or "").strip()
    if custom and len(custom) > 120:
        return custom
    narration = str(scene.get("narration") or topic).strip()
    heading = str(scene.get("heading") or "").strip()
    accent = str(scene.get("accent_color") or "#38BDF8")
    return (
        f"Clean 2D/2.5D stylized cartoon science explainer animation on a deep slate-blue (#0F172A) studio background "
        f"with subtle volumetric glow and {accent} rim lighting. "
        f"Focus on the upper and center stage (keeping the bottom-right corner calm and uncluttered for an overlaid narrator): "
        f"visually depict '{heading or topic}' — {narration} "
        f"Use crisp, smooth vector-like cartoon shading, glowing molecular/physical elements, and continuous fluid motion "
        f"with a gentle slow camera push-in from start to finish. "
        f"No text, no letters, no numbers, no labels, no watermarks, no realistic humans or outdoor landscapes."
    )


def export_flow_package(
    topic: str,
    plan: dict[str, Any],
    plan_path: Path,
    scene_timings: list[tuple[float, float]],
    export_dir: Path,
    aspect_ratio: str = "9:16",
    bg_hex: str = "#0F172A",
) -> Path:
    """Export per-scene preliminary keyframes and detailed copy-paste prompts for Google Flow."""
    export_dir.mkdir(parents=True, exist_ok=True)
    clips_dir = export_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    scenes = plan["scenes"]
    need_expand = any(len(str(s.get("flow_prompt") or "").strip()) < 120 for s in scenes)
    expanded = _expand_prompts_with_gemini(topic, scenes, aspect_ratio) if need_expand else []

    lines = [
        f"# Google Flow Prompts — {plan.get('title', topic)}",
        "",
        f"**Topic:** {topic} | **Aspect Ratio:** `{aspect_ratio}`",
        f"**Save downloaded Flow clips into:** `{clips_dir}` as `scene_1.mp4`, `scene_2.mp4`, etc.",
        "",
        "---",
        "",
    ]

    for idx, scene in enumerate(scenes):
        sid = scene.get("id", idx + 1)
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

        exp = expanded[idx] if idx < len(expanded) else ""
        prompt = _build_flow_prompt(scene, topic, expanded_prompt=exp)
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
