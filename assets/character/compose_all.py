"""Regenerate composed/{emotion}_{viseme}.png and {emotion}_blink.png for character packs."""

from pathlib import Path
from PIL import Image


EMOTIONS = ("neutral", "happy", "thinking", "surprised", "sad")
VISEMES = ("X", "A", "B", "C", "D", "E", "F")


def compose_character_pack(pack_dir: Path) -> int:
    body_path = pack_dir / "body.png"
    if not body_path.exists():
        return 0

    body = Image.open(body_path).convert("RGBA")
    out_dir = pack_dir / "composed"
    out_dir.mkdir(parents=True, exist_ok=True)
    count = 0

    for emotion in EMOTIONS:
        eyes_open_p = pack_dir / f"eyes_{emotion}_open.png"
        eyes_blink_p = pack_dir / f"eyes_{emotion}_blink.png"
        if eyes_open_p.exists():
            eyes_open = Image.open(eyes_open_p).convert("RGBA")
            for v in VISEMES:
                mouth_p = pack_dir / f"mouth_{v}.png"
                if not mouth_p.exists():
                    continue
                mouth = Image.open(mouth_p).convert("RGBA")
                frame = body.copy()
                frame.alpha_composite(eyes_open)
                frame.alpha_composite(mouth)
                frame.save(out_dir / f"{emotion}_{v}.png")
                count += 1

        if eyes_blink_p.exists():
            eyes_blink = Image.open(eyes_blink_p).convert("RGBA")
            mouth_x_p = pack_dir / "mouth_X.png"
            frame = body.copy()
            frame.alpha_composite(eyes_blink)
            if mouth_x_p.exists():
                frame.alpha_composite(Image.open(mouth_x_p).convert("RGBA"))
            frame.save(out_dir / f"{emotion}_blink.png")
            count += 1

    return count


def main() -> None:
    root = Path(__file__).resolve().parent
    total = 0
    for child in sorted(root.iterdir()):
        if child.is_dir() and (child / "body.png").exists():
            n = compose_character_pack(child)
            print(f"{child.name}: composed {n} frames")
            total += n
    print(f"Total composed frames: {total}")


if __name__ == "__main__":
    main()
