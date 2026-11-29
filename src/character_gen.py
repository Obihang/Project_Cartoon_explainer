"""Generates clean placeholder 2D cartoon character & mouth-shape PNGs.

All parts are saved as transparent RGBA PNGs in assets/character/ so you can
easily swap in any custom character artwork later.
"""

from pathlib import Path
from PIL import Image, ImageDraw

CANVAS_SIZE = (512, 512)


def _draw_base_character(emotion: str) -> Image.Image:
    """Draw a friendly 2D cartoon explainer character for a given emotion."""
    img = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    outline = (22, 28, 45, 255)
    shirt_color = (56, 189, 248, 255)   # Sky blue hoodie
    skin_color = (255, 214, 178, 255)
    hair_color = (45, 55, 72, 255)

    # Torso / Hoodie
    draw.rounded_rectangle([120, 310, 392, 512], radius=75, fill=shirt_color, outline=outline, width=7)
    # Hoodie collar
    draw.arc([195, 290, 317, 355], start=0, end=180, fill=outline, width=6)

    # Pointing hand if emotion == "pointing"
    if emotion == "pointing":
        draw.rounded_rectangle([55, 290, 145, 360], radius=30, fill=skin_color, outline=outline, width=6)
        draw.rounded_rectangle([35, 275, 85, 325], radius=16, fill=skin_color, outline=outline, width=6)
    elif emotion == "excited":
        draw.rounded_rectangle([65, 270, 130, 355], radius=28, fill=skin_color, outline=outline, width=6)
        draw.rounded_rectangle([382, 270, 447, 355], radius=28, fill=skin_color, outline=outline, width=6)

    # Neck
    draw.rectangle([226, 275, 286, 330], fill=skin_color, outline=outline, width=6)

    # Head
    draw.ellipse([146, 85, 366, 300], fill=skin_color, outline=outline, width=7)

    # Ears
    draw.ellipse([126, 172, 162, 222], fill=skin_color, outline=outline, width=6)
    draw.ellipse([350, 172, 386, 222], fill=skin_color, outline=outline, width=6)

    # Hair cap
    draw.chord([140, 62, 372, 210], start=180, end=360, fill=hair_color, outline=outline, width=7)
    draw.polygon([(155, 130), (205, 92), (240, 128), (295, 88), (355, 132), (345, 152), (165, 152)], fill=hair_color)

    # Eyes
    draw.ellipse([190, 162, 228, 204], fill=(255, 255, 255, 255), outline=outline, width=5)
    draw.ellipse([284, 162, 322, 204], fill=(255, 255, 255, 255), outline=outline, width=5)
    # Pupils
    pupil_offset_y = -4 if emotion == "thinking" else 0
    draw.ellipse([202, 174 + pupil_offset_y, 220, 194 + pupil_offset_y], fill=outline)
    draw.ellipse([296, 174 + pupil_offset_y, 314, 194 + pupil_offset_y], fill=outline)
    # Eye highlights
    draw.ellipse([205, 177 + pupil_offset_y, 211, 183 + pupil_offset_y], fill=(255, 255, 255, 255))
    draw.ellipse([299, 177 + pupil_offset_y, 305, 183 + pupil_offset_y], fill=(255, 255, 255, 255))

    # Eyebrows by emotion
    if emotion == "excited":
        draw.arc([182, 136, 236, 160], start=190, end=350, fill=outline, width=6)
        draw.arc([276, 136, 330, 160], start=190, end=350, fill=outline, width=6)
    elif emotion == "thinking":
        draw.line([186, 150, 232, 146], fill=outline, width=6)
        draw.arc([276, 134, 330, 158], start=190, end=350, fill=outline, width=6)
    else:
        draw.line([186, 150, 232, 148], fill=outline, width=6)
        draw.line([280, 148, 326, 150], fill=outline, width=6)

    # Nose
    draw.arc([246, 186, 266, 212], start=270, end=90, fill=outline, width=5)
    return img


def _draw_blink_overlay() -> Image.Image:
    """Closed eyelids overlay drawn at the exact eye coordinates."""
    img = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    outline = (22, 28, 45, 255)
    skin_color = (255, 214, 178, 255)
    draw.ellipse([188, 160, 230, 206], fill=skin_color)
    draw.ellipse([282, 160, 324, 206], fill=skin_color)
    draw.arc([188, 172, 230, 198], start=10, end=170, fill=outline, width=6)
    draw.arc([282, 172, 324, 198], start=10, end=170, fill=outline, width=6)
    return img


def _draw_mouth_shape(shape: str) -> Image.Image:
    """Draw mouth viseme shape (X, A, B, C, D, E, F) at mouth coordinates."""
    img = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    outline = (22, 28, 45, 255)
    inside = (127, 29, 29, 255)
    tongue = (244, 114, 182, 255)
    teeth = (255, 255, 255, 255)

    cx, cy = 256, 246
    if shape in ("X", "A"):
        draw.arc([cx - 26, cy - 10, cx + 26, cy + 12], start=10, end=170, fill=outline, width=6)
    elif shape == "B":
        draw.rounded_rectangle([cx - 26, cy - 6, cx + 26, cy + 8], radius=6, fill=teeth, outline=outline, width=5)
    elif shape == "C":
        draw.ellipse([cx - 24, cy - 10, cx + 24, cy + 14], fill=inside, outline=outline, width=5)
        draw.arc([cx - 14, cy + 2, cx + 14, cy + 14], start=180, end=360, fill=tongue, width=6)
    elif shape == "D":
        draw.ellipse([cx - 26, cy - 14, cx + 26, cy + 22], fill=inside, outline=outline, width=5)
        draw.ellipse([cx - 14, cy + 6, cx + 14, cy + 20], fill=tongue)
    elif shape == "E":
        draw.ellipse([cx - 16, cy - 12, cx + 16, cy + 16], fill=inside, outline=outline, width=5)
    elif shape == "F":
        draw.rounded_rectangle([cx - 22, cy - 8, cx + 22, cy + 10], radius=6, fill=inside, outline=outline, width=5)
        draw.rectangle([cx - 18, cy - 6, cx + 18, cy + 1], fill=teeth)
    return img


def ensure_default_character_assets(character_dir: Path) -> Path:
    """Create default 2D character & viseme PNGs if the directory is empty."""
    character_dir.mkdir(parents=True, exist_ok=True)

    for emotion in ("explaining", "excited", "thinking", "pointing"):
        p = character_dir / f"body_{emotion}.png"
        if not p.exists():
            _draw_base_character(emotion).save(p)

    blink_path = character_dir / "eyes_blink.png"
    if not blink_path.exists():
        _draw_blink_overlay().save(blink_path)

    for shape in ("X", "A", "B", "C", "D", "E", "F"):
        mp = character_dir / f"mouth_{shape}.png"
        if not mp.exists():
            _draw_mouth_shape(shape).save(mp)

    return character_dir
