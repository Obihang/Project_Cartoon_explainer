"""Main CLI entry point for Project_Cartoon_explainer."""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

import yaml
from dotenv import load_dotenv

from src.animator import render_animated_video
from src.character_gen import ensure_default_character_assets
from src.compositor import compose_final_video
from src.flow_hybrid import export_flow_package, resolve_flow_clips
from src.lipsync import generate_viseme_timeline
from src.planner import generate_scene_plan
from src.stt_subtitles import extract_word_timestamps, write_animated_ass_subtitles
from src.tts_engine import concatenate_wavs, synthesize_scene_audio


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return slug[:40] or "explainer"


def select_scene_clip_sources(
    scenes: list[dict],
    flow_clips: list[Path | None] | None = None,
    manim_clips: list[Path | None] | None = None,
    manim_enabled: bool = False,
) -> tuple[list[Path | None], list[str]]:
    """Select per-scene clip path and source label: manim (valid) > flow > python."""
    selected_paths: list[Path | None] = []
    source_labels: list[str] = []
    for idx, scene in enumerate(scenes):
        m_clip = manim_clips[idx] if manim_clips and idx < len(manim_clips) else None
        f_clip = flow_clips[idx] if flow_clips and idx < len(flow_clips) else None

        if manim_enabled and m_clip is not None:
            selected_paths.append(m_clip)
            source_labels.append("manim")
        elif f_clip is not None:
            selected_paths.append(f_clip)
            source_labels.append("flow")
        else:
            selected_paths.append(None)
            source_labels.append("python")
    return selected_paths, source_labels


def run_pipeline(
    topic: str,
    config_path: Path,
    aspect_override: str | None = None,
    plan_path: Path | None = None,
    export_flow: bool = False,
    clips_dir: Path | None = None,
    character_override: str | None = None,
    draft: bool = False,
    manim_scenes: bool = False,
) -> Path:
    load_dotenv()
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))

    video_cfg = cfg["video"]
    aspect = aspect_override or video_cfg.get("aspect_ratio", "9:16")
    if draft:
        fps = 20
        width, height = (540, 960) if aspect == "9:16" else (960, 540)
    else:
        fps = int(video_cfg.get("fps", 30))
        width, height = (1080, 1920) if aspect == "9:16" else (1920, 1080)

    paths_cfg = cfg["paths"]
    run_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{_slugify(topic)}"
    work_dir = Path(paths_cfg["workspace_dir"]) / run_id
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir = Path(paths_cfg["output_dir"])
    if character_override:
        cand = Path(character_override)
        character_dir = cand if cand.exists() else Path("assets/character") / character_override
    else:
        character_dir = Path(paths_cfg["character_dir"])

    print(f"[1/6] Loading 2D cartoon character assets from {character_dir}...")
    if not (character_dir / "body.png").exists() and not (character_dir / "body_explaining.png").exists():
        ensure_default_character_assets(character_dir)

    if plan_path and plan_path.exists():
        print(f"[2/6] Loading existing scene plan from {plan_path}...")
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    else:
        print(f"[2/6] Generating scene & animation plan for: '{topic}'...")
        llm_cfg = cfg["llm"]
        plan = generate_scene_plan(
            topic=topic,
            model=llm_cfg.get("model", "gemini-3.5-flash-lite"),
            max_scenes=int(llm_cfg.get("max_scenes", 4)),
        )
    (work_dir / "scene_plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    print(f"      Planned {len(plan['scenes'])} scenes: {plan['title']}")

    print("[3/6] Synthesizing scene voiceovers (TTS)...")
    tts_cfg = cfg["tts"]
    tts_cache_dir = Path(paths_cfg["workspace_dir"]) / "cache" / "tts"
    scene_wavs: list[Path] = []
    for scene in plan["scenes"]:
        wav_path = work_dir / f"scene_{scene['id']}.wav"
        dur = synthesize_scene_audio(
            text=scene["narration"],
            output_wav=wav_path,
            engine=tts_cfg.get("engine", "kokoro"),
            kokoro_voice=tts_cfg.get("kokoro_voice", "af_heart"),
            edge_voice=tts_cfg.get("edge_voice", "en-US-GuyNeural"),
            speed=float(tts_cfg.get("speed", 1.05)),
            cache_dir=tts_cache_dir,
        )
        print(f"      Scene {scene['id']} audio: {dur:.2f}s")
        scene_wavs.append(wav_path)

    combined_wav = work_dir / "narration.wav"
    scene_timings = concatenate_wavs(scene_wavs, combined_wav, gap_sec=0.25)

    print("[4/6] Running Faster-Whisper STT & generating lip-sync visemes...")
    stt_cfg = cfg["stt"]
    sub_cfg = cfg["subtitles"]
    subtitle_ass: Path | None = None
    words: list[dict] = []
    if sub_cfg.get("enabled", True):
        words = extract_word_timestamps(
            combined_wav,
            model_size=stt_cfg.get("model_size", "tiny"),
            compute_type=stt_cfg.get("compute_type", "int8"),
        )
        sub_font_size = max(18, int(sub_cfg.get("font_size", 56) * (0.5 if draft else 1.0)))
        subtitle_ass = write_animated_ass_subtitles(
            words=words,
            output_ass=work_dir / "subtitles.ass",
            video_width=width,
            video_height=height,
            words_per_line=int(sub_cfg.get("words_per_line", 3)),
            font_size=sub_font_size,
            primary_color=sub_cfg.get("primary_color", "&H00FFFFFF"),
            highlight_color=sub_cfg.get("highlight_color", "&H0000D4FF"),
            margin_v_ratio=float(sub_cfg.get("margin_v_ratio", 0.27)),
            boxed=bool(sub_cfg.get("boxed", False)),
        )

    visemes = generate_viseme_timeline(combined_wav, fps=fps)

    flow_cfg = cfg.get("flow", {})
    if export_flow:
        print("[5/5] Exporting Google Flow preliminary keyframes & prompts...")
        guide_path = export_flow_package(
            topic=topic,
            plan=plan,
            plan_path=work_dir / "scene_plan.json",
            scene_timings=scene_timings,
            export_dir=work_dir / "flow_export",
            aspect_ratio=aspect,
            bg_hex=video_cfg.get("background_color", "#0F172A"),
            flow_style=str(flow_cfg.get("style", "flat2d")),
        )
        print(f"\nDONE! Google Flow export ready at: {guide_path}")
        return guide_path

    flow_clips: list[Path | None] | None = None
    if clips_dir and clips_dir.exists():
        print(f"[4.5/6] Loading Google Flow / custom scene clips from {clips_dir}...")
        flow_clips = resolve_flow_clips(clips_dir, len(plan["scenes"]))

    manim_cfg = cfg.get("manim", {})
    manim_enabled = bool(manim_scenes or manim_cfg.get("enabled", False))
    manim_clips: list[Path | None] = [None] * len(plan["scenes"])
    if manim_enabled:
        print("[4.6/6] Rendering Manim scenes...")
        manim_dir = work_dir / "manim_clips"
        manim_cache_dir = Path(paths_cfg["workspace_dir"]) / "cache" / "manim"
        for idx, scene in enumerate(plan["scenes"]):
            vis = scene.get("visual") if isinstance(scene.get("visual"), dict) else {}
            tpl = str(vis.get("template") or "").strip().lower()
            if str(scene.get("renderer") or "").lower() == "manim" and tpl:
                sid = scene.get("id", idx + 1)
                s_start, s_end = scene_timings[idx]
                dur = max(1.0, s_end - s_start)
                out_mp4 = manim_dir / f"scene_{sid}.mp4"
                try:
                    from src.manim_scenes.render import render_manim_scene
                    from src.manim_scenes.schema import validate_visual_params

                    valid_params = validate_visual_params(tpl, vis.get("params"))
                    if valid_params is None:
                        print(f"      Warning: invalid Manim params for scene {sid} ('{tpl}'); falling back.")
                        continue
                    render_manim_scene(
                        template=tpl,
                        duration=dur,
                        out_path=out_mp4,
                        aspect=aspect,
                        draft=draft,
                        params=valid_params,
                        cache_dir=manim_cache_dir,
                    )
                    manim_clips[idx] = out_mp4
                except Exception as exc:
                    print(f"      Warning: Manim render failed for scene {sid} ({exc}); falling back.")

    scene_clip_paths, scene_sources = select_scene_clip_sources(
        plan["scenes"],
        flow_clips=flow_clips,
        manim_clips=manim_clips,
        manim_enabled=manim_enabled,
    )
    for idx, src_name in enumerate(scene_sources, start=1):
        cp = scene_clip_paths[idx - 1]
        detail = f" ({cp.name})" if cp else ""
        print(f"      Scene {idx} source: {src_name}{detail}")

    print("[5/6] Rendering 2D animations + talking cartoon character...")
    char_cfg = cfg["character"]
    raw_video = work_dir / "animated_raw.mp4"
    render_animated_video(
        plan=plan,
        scene_timings=scene_timings,
        viseme_timeline=visemes,
        output_video=raw_video,
        character_dir=character_dir,
        aspect_ratio=aspect,
        fps=fps,
        bg_hex=video_cfg.get("background_color", "#0F172A"),
        char_scale_ratio=float(char_cfg.get("scale_height_ratio", 0.22)),
        char_position=char_cfg.get("position", "bottom_right"),
        blink_interval=float(char_cfg.get("blink_interval_sec", 3.5)),
        character_enabled=bool(char_cfg.get("enabled", True)),
        words=words,
        scene_clip_paths=scene_clip_paths,
        speech_bubble_enabled=bool(char_cfg.get("speech_bubble", False)),
        resolution=(width, height),
        flow_trim_start_sec=float(flow_cfg.get("trim_start_sec", 0.0)),
        flow_crossfade_sec=float(flow_cfg.get("crossfade_sec", 0.0)),
        char_pop_in=bool(char_cfg.get("pop_in", True)),
        char_breathing=bool(char_cfg.get("breathing", True)),
        char_random_blink=bool(char_cfg.get("random_blink", True)),
        char_emphasis_bounce=bool(char_cfg.get("emphasis_bounce", True)),
        char_outline=bool(char_cfg.get("outline", True)),
    )

    print("[6/6] Compositing final video with subtitles & audio...")
    bgm_files = list(Path(paths_cfg["bgm_dir"]).glob("*.mp3")) + list(Path(paths_cfg["bgm_dir"]).glob("*.wav"))
    bgm_file = bgm_files[0] if bgm_files else None
    suffix = "_draft" if draft else ""
    final_mp4 = output_dir / f"{run_id}{suffix}.mp4"
    compose_final_video(
        video_path=raw_video,
        narration_wav=combined_wav,
        output_mp4=final_mp4,
        subtitle_ass=subtitle_ass,
        bgm_file=bgm_file,
        bgm_volume=float(cfg["audio"].get("bgm_volume", 0.12)),
    )

    print(f"\nDONE! Saved final video to: {final_mp4}")
    return final_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="Project_Cartoon_explainer: automated 2D cartoon explainer generator.")
    parser.add_argument("--topic", required=True, help="Topic to explain")
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml")
    parser.add_argument("--aspect", choices=["9:16", "16:9"], default=None, help="Override video aspect ratio")
    parser.add_argument("--plan", default=None, help="Optional path to an existing scene_plan.json")
    parser.add_argument("--export-flow", action="store_true", help="Export preliminary keyframes + prompts for Google Flow")
    parser.add_argument("--clips", default=None, help="Directory of Google Flow scene_1.mp4..scene_N.mp4 clips to composite")
    parser.add_argument("--character", default=None, help="Character pack name (e.g. scientist_1, mascot_1) or directory path")
    parser.add_argument("--draft", action="store_true", help="Fast half-res 20fps draft render with _draft output suffix")
    parser.add_argument("--manim-scenes", action="store_true", help="Render Manim scenes for scenes with renderer='manim'")
    args = parser.parse_args()
    run_pipeline(
        topic=args.topic,
        config_path=Path(args.config),
        aspect_override=args.aspect,
        plan_path=Path(args.plan) if args.plan else None,
        export_flow=bool(args.export_flow),
        clips_dir=Path(args.clips) if args.clips else None,
        character_override=args.character,
        draft=bool(args.draft),
        manim_scenes=bool(args.manim_scenes),
    )


if __name__ == "__main__":
    main()
