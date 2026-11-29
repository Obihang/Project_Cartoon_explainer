# Project_Cartoon_explainer

A **$0-cost, CPU-friendly** automated 2D cartoon explainer video generator.  
Give it any topic and it produces a complete video with:
- **Structured Scene Planning** (Gemini Free Tier)
- **Local Neural Voiceover** (`Kokoro-ONNX` on CPU, with `Edge-TTS` fallback)
- **Word-Level Subtitles** (`Faster-Whisper` STT → styled `.ass` captions)
- **2D Talking Cartoon Character** (Reusable `scientist_1` & `mascot_1` sprite packs in `assets/character/` + audio-synced lip-sync & blinking)
- **Correlated 2D Animations** (Pure-Python animated diagrams, moving figures, arrows, and live speech bubble synced to each scene)
- **Google Flow Hybrid Mode** (`--export-flow` exports preliminary keyframes + detailed prompts; `--clips <dir>` composites downloaded Flow clips with narration, character, and subtitles)
- **Local Output Only** — saves finished `.mp4` videos to `final_results/` (no auto-posting).

## Quick Start

1. Activate the virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and add your free `GEMINI_API_KEY`.
3. Run the pure-Python pipeline:
   ```bash
   python main.py --topic "How diamond and graphite are both pure carbon" --character scientist_1
   ```
4. Or use **Google Flow Hybrid Mode**:
   ```bash
   python main.py --topic "How diamond and graphite are both pure carbon" --export-flow
   # Generate clips in Google Flow into flow_export/clips/, then composite:
   python main.py --topic "How diamond and graphite are both pure carbon" --plan "<work_dir>/scene_plan.json" --clips "<work_dir>/flow_export/clips"
   ```
5. Find your rendered video inside `final_results/`.

## Draft Mode

Use `--draft` for fast half-resolution (`540x960` or `960x540`) 20 fps preview renders saved with a `_draft` suffix:
```bash
python main.py --topic "How diamond and graphite are both pure carbon" --draft
```

## Manim Templates (Optional)

Install Manim Community Edition (requires system `pkg-config`, `libcairo2-dev`, and `libpango1.0-dev` on Linux; no LaTeX required):
```bash
pip install -r requirements-manim.txt
```

| Template | Key Params | Use Case |
| --- | --- | --- |
| `flow_diagram` | `nodes`, `edges`, `highlight_order` | Pipelines, step-by-step processes |
| `cycle_diagram` | `steps` | Repeating cycles (water, feedback) |
| `comparison` | `left_title`, `right_title`, `left_items`, `right_items` | Side-by-side contrasts |
| `bar_chart` | `labels`, `values`, `unit`, `highlight_index` | Revenue, metrics, rankings |
| `line_chart` | `x_labels`, `series` | Trends over time |
| `timeline` | `events` (`year`, `label`) | Historical or roadmap milestones |
| `big_number` | `prefix`, `value`, `suffix`, `caption` | Single headline stat |
| `network_graph` | `nodes`, `edges`, `highlight_path` | Architectures, connected nodes |
| `wave` | `amplitude`, `frequency`, `count`, `color` | Physics, signals, audio waves |
| `orbit` | `central_label`, `bodies` (`name`, `radius`, `speed`) | Astronomy, atomic shells |
| `grid_pattern` | `kind` (`square`/`hex`), `rows`, `cols`, `highlight_cells` | Lattices, matrices, chip arrays |

Preview any template as a 6-frame contact sheet:
```bash
python -m src.manim_scenes.preview --template bar_chart --params '{"labels":["Q1","Q2"],"values":[3,5]}' --draft
```

Render Manim scenes in a full video or combine with Google Flow `--clips`:
```bash
python main.py --topic "How company revenue grew in 2024" --manim-scenes --draft
python main.py --topic "How diamond and graphite are both pure carbon" --plan "<work_dir>/scene_plan.json" --manim-scenes --clips "<work_dir>/flow_export/clips"
```

## Running Tests

```bash
pytest
```
