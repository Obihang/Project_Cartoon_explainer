"""Scene & custom 2D animation code generator using Gemini Free Tier."""

import json
import os
import re
from typing import Any

from google import genai
from google.genai import types

from src.manim_scenes.schema import TEMPLATE_NAMES, validate_visual_params

DEFAULT_MODEL = "gemini-3.5-flash-lite"

SYSTEM_PROMPT = """You are an expert 2D animated science & explainer video director.
Given a topic, create a {max_scenes}-scene animated video plan where EVERY scene has custom Python Pillow drawing code that visually animates the actual subject (e.g., atoms bonding, crystal lattices forming, sliding layers, moving particles, waves, gears, orbits)—NEVER boxes, bullet lists, or PowerPoint-style cards.

Return ONLY valid JSON matching this schema:
{
  "title": "Short catchy video title",
  "scenes": [
    {
      "id": 1,
      "narration": "1 to 2 crisp, conversational spoken sentences explaining this part.",
      "emotion": "explaining",
      "heading": "Internal label only",
      "flow_prompt": "Detailed 4-5 sentence visual prompt for Google Flow / Veo describing exact objects, shapes, colors, lighting, camera movement, and continuous animation in a clean 2D cartoon science explainer style (zero text/letters).",
      "accent_color": "#38BDF8",
      "emphasis_words": ["key1", "key2"],
      "renderer": "python",
      "visual": {"template": "", "params": {}},
      "visual_type": "concept_flow",
      "items": ["Fallback 1", "Fallback 2"],
      "draw_code": "def draw_scene(draw, t, dur, w, h, fx):\n    # Custom Pillow + math animation code here\n    pass"
    }
  ]
}

CRITICAL RULES for `draw_code`:
1. `draw_code` MUST define `def draw_scene(draw, t, dur, w, h, fx):` using only `draw` (PIL ImageDraw.Draw), `math`, `t` (elapsed seconds in this scene, 0..dur), `dur` (scene duration in seconds), `w` (width, e.g. 1080), `h` (height, e.g. 1920), and `fx` (helper dict).
2. Safe animation stage: x from `int(w*0.08)` to `int(w*0.92)`, y from `int(h*0.08)` to `int(h*0.58)` (no scene title is drawn, so you have the full upper stage!).
3. NEVER draw generic text boxes or `glow_rect` cards! Draw actual physical figures, atoms, bonds, rings, waves, and moving parts.
4. CONTINUOUS MOTION IS MANDATORY: Nothing should stay frozen!
   - Use `t / dur` (0..1) and `math.sin(t * 3.0)` / `math.cos(t * 2.5)` so atoms, particles, and layers **keep moving, vibrating, orbiting, or sliding throughout the entire scene**.
   - Example: atoms oscillate gently around their lattice positions, bonds sequentially grow (`progress=fx["clamp"]((t-0.3*i)/0.6)`), layers glide apart, or camera/scale gently zooms.
5. Available `fx` helpers:
   - `fx["ease"](x)` -> smooth 0..1 ease-out cubic
   - `fx["clamp"](x)` -> clamps to 0..1
   - `fx["atom"](cx, cy, r, label, color_rgb)` -> 3D-shaded glowing atom/sphere with label
   - `fx["bond"](x1, y1, x2, y2, color_rgb, width=6, dashed=False, progress=1.0)` -> animated chemical/structural bond
   - `fx["ring"](cx, cy, r, sides=6, rotation=0.0, color_rgb=(56,189,248), width=5)` -> animated polygon/hexagon/crystal ring
   - `fx["wave"](x0, y0, x1, amp, freq, phase, color_rgb=(56,189,248), width=5)` -> animated sine wave / energy pulse
   - `fx["label"](cx, cy, text, color_rgb=(248,250,252), size="body")` -> crisp centered text ("title", "body", or "small")
   - `fx["arrow"](x1, y1, x2, y2, color_rgb, progress=1.0)` -> animated force/motion arrow
6. All coordinates passed to `draw.*` or `fx[...]` MUST be `int(...)` or `float(...)`—never `None` or out-of-order `(x1 < x0)`.
7. "emotion" MUST be one of: "explaining", "excited", "thinking", "pointing", "confused".
8. "emphasis_words" MUST be a list of up to 3 key words from that scene's narration.
9. "renderer" MUST be "manim", "flow", or "python". Choose "manim" with a "visual" template ONLY when it genuinely shows the narration's content; otherwise use "flow" for atmospheric visuals or "python" for custom 2D diagrams.
10. General Manim "visual" templates and params schema (keep all labels <= 3 words):
    - flow_diagram: {"nodes":["Step A","Step B","Step C"],"edges":[[0,1],[1,2]],"highlight_order":[0,1,2]} (e.g. tech: CI/CD pipeline)
    - cycle_diagram: {"steps":["Evaporate","Condense","Precipitate"]} (e.g. science: water cycle)
    - comparison: {"left_title":"Fission","right_title":"Fusion","left_items":["Splits nuclei"],"right_items":["Joins nuclei"]} (e.g. science)
    - bar_chart: {"labels":["Q1","Q2","Q3"],"values":[12,18,27],"unit":"M","highlight_index":2} (e.g. finance: revenue)
    - line_chart: {"x_labels":["2022","2023","2024"],"series":[{"name":"Users","values":[10,25,60]}]} (e.g. tech growth)
    - timeline: {"events":[{"year":"1969","label":"Moon Landing"},{"year":"1990","label":"Web Born"},{"year":"2023","label":"AI Boom"}]} (e.g. history)
    - big_number: {"prefix":"$","value":4.2,"suffix":"B","caption":"Market Size"} (e.g. finance)
    - network_graph: {"nodes":["Client","API","DB"],"edges":[[0,1],[1,2]],"highlight_path":[0,1,2]} (e.g. tech architecture)
    - wave: {"amplitude":1.0,"frequency":2.0,"count":2,"color":"#38BDF8"} (e.g. physics sound/light waves)
    - orbit: {"central_label":"Sun","bodies":[{"name":"Earth","radius":1.5,"speed":1.4},{"name":"Mars","radius":2.3,"speed":0.9}]} (e.g. astronomy)
    - grid_pattern: {"kind":"hex","rows":3,"cols":4,"highlight_cells":[[0,1],[1,2]]} (e.g. materials/chip cells)
"""


def _extract_json(text: str) -> dict[str, Any]:
    """Extract JSON object from model response, stripping markdown fences if present."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    return json.loads(cleaned)


def _normalize_plan(raw: dict[str, Any], topic: str, max_scenes: int) -> dict[str, Any]:
    """Validate and normalize scene plan fields with safe defaults."""
    valid_emotions = {"explaining", "excited", "thinking", "pointing", "confused"}
    valid_visuals = {"concept_flow", "comparison", "diagram_nodes", "highlight_text"}
    valid_renderers = {"flow", "manim", "python"}

    scenes = []
    for idx, scene in enumerate((raw.get("scenes") or [])[:max_scenes], start=1):
        narration = str(scene.get("narration") or "").strip()
        if not narration:
            continue
        emotion = str(scene.get("emotion") or "explaining").lower()
        if emotion not in valid_emotions:
            emotion = "explaining"
        visual_type = str(scene.get("visual_type") or "concept_flow").lower()
        if visual_type not in valid_visuals:
            visual_type = "concept_flow"
        items = [str(item).strip() for item in (scene.get("items") or []) if str(item).strip()]
        if not items:
            items = [topic[:28], "Key Idea"]
        accent = str(scene.get("accent_color") or "#38BDF8")
        if not re.match(r"^#[0-9A-Fa-f]{6}$", accent):
            accent = "#38BDF8"
        raw_emphasis = scene.get("emphasis_words") or []
        emphasis_words = [
            w for w in (re.sub(r"[^a-zA-Z0-9'-]+", "", str(x)).lower() for x in raw_emphasis) if w
        ][:3]
        renderer = str(scene.get("renderer") or "python").strip().lower()
        if renderer not in valid_renderers:
            renderer = "python"

        raw_visual = scene.get("visual") if isinstance(scene.get("visual"), dict) else {}
        v_template = str(raw_visual.get("template") or "").strip().lower()
        if v_template in TEMPLATE_NAMES:
            v_params = validate_visual_params(v_template, raw_visual.get("params"))
        else:
            v_params = None

        if v_params is None:
            v_template = ""
            v_params = {}
            if renderer == "manim":
                renderer = "python"

        scenes.append(
            {
                "id": idx,
                "narration": narration,
                "emotion": emotion,
                "visual_type": visual_type,
                "heading": str(scene.get("heading") or f"Part {idx}").strip()[:40],
                "flow_prompt": str(scene.get("flow_prompt") or "").strip(),
                "items": items[:4],
                "accent_color": accent,
                "emphasis_words": emphasis_words,
                "renderer": renderer,
                "visual": {"template": v_template, "params": v_params},
                "draw_code": str(scene.get("draw_code") or "").strip(),
            }
        )

    if not scenes:
        raise ValueError("LLM returned no usable scenes.")

    return {
        "title": str(raw.get("title") or topic).strip(),
        "scenes": scenes,
    }


def generate_scene_plan(
    topic: str,
    model: str = DEFAULT_MODEL,
    max_scenes: int = 4,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Generate a structured scene-by-scene custom animation and narration plan."""
    key = api_key or os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to .env or environment variables.")

    client = genai.Client(api_key=key)
    prompt = (
        f"Create a {max_scenes}-scene animated explainer plan for: {topic}. "
        "Write rich, concrete `draw_code` animations that visually show the real objects, "
        "structures, and motion described in each scene's narration."
    )

    system_instruction = SYSTEM_PROMPT.replace("{max_scenes}", str(max_scenes))
    candidate_models = list(
        dict.fromkeys([model, "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"])
    )
    last_err: Exception | None = None
    for candidate in candidate_models:
        for attempt in range(1, 4):  # initial call + up to 2 retries on JSON/validation errors
            try:
                response = client.models.generate_content(
                    model=candidate,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=0.4,
                        response_mime_type="application/json",
                    ),
                )
                raw_plan = _extract_json(response.text)
                return _normalize_plan(raw_plan, topic=topic, max_scenes=max_scenes)
            except (json.JSONDecodeError, ValueError, TypeError) as exc:
                last_err = exc
                print(f"Model '{candidate}' attempt {attempt}/3 returned invalid plan ({exc}); retrying...")
            except Exception as exc:
                last_err = exc
                print(f"Model '{candidate}' unavailable ({exc}); trying next free-tier model...")
                break
    raise RuntimeError(f"All Gemini free-tier models failed: {last_err}")
